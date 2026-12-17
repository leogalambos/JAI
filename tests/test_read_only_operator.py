# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the shipped local read-only commands without contacting a provider."""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import select
import shutil
import signal
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _utc(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


def _digest(path):
    return sha256(path.read_bytes()).hexdigest()


def _private(path, content):
    path.write_text(content, encoding="utf-8")
    path.chmod(0o600)
    return path


def test_read_only_requirements_match_package_runtime_pins():
    import ast

    web = ROOT / ".ai/setup/web"
    module = ast.parse((web / "mcp_package.py").read_text())
    pins = next(ast.literal_eval(node.value) for node in module.body
                if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == "_RUNTIME_DEPENDENCIES"
                        for target in node.targets))
    requirements = (web / "requirements-read-only.txt").read_text().splitlines()
    assert {line for line in requirements if "==" in line and not line.startswith("#")} == {
        f"{name}=={version}" for name, version in pins.items()
    }


def test_supervisor_does_not_launch_at_approved_deadline(tmp_path):
    if sys.platform != "linux" or not shutil.which("bash"):
        pytest.skip("requires the Linux operator shell")
    config = _private(tmp_path / "daemon.json", '{"probe_until":200}')
    date = _private(tmp_path / "date", "#!/bin/sh\nprintf '200\\n'\n")
    timeout = _private(tmp_path / "timeout", "#!/bin/sh\ntouch \"$JAI_RUN/launched\"\n")
    for command in (date, timeout):
        command.chmod(0o700)
    env = os.environ | {
        "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
        "JAI_RUN": str(tmp_path), "JAI_CONFIG": str(config), "JAI_PYTHON": sys.executable,
    }
    result = subprocess.run(["bash", str(ROOT / ".ai/setup/web/read-only-supervisor.sh")],
                            env=env, capture_output=True, timeout=5)
    assert result.returncode == 1
    assert not (tmp_path / "launched").exists()


def test_shipped_commands_prepare_bind_and_stop_on_loss_of_local_tunnel(tmp_path):
    required = ("openssl", "bash", "timeout", "curl")
    if sys.platform != "linux" or os.getuid() == 0 or any(not shutil.which(name) for name in required):
        pytest.skip("requires a non-root Linux operator and the documented local tools")
    pytest.importorskip("mcp")
    pytest.importorskip("uvicorn")
    from importlib.metadata import version
    if version("cryptography") != "51.0.1" or version("uvicorn") != "0.57.0":
        pytest.skip("requires the distributed dependency pins")

    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    command = ["sh", str(ROOT / "read-only-chatgpt.sh")]
    env = os.environ | {"JAI_PYTHON": sys.executable}

    def invoke(*args, expected=0, prefix=command):
        result = subprocess.run([*prefix, *map(str, args)], cwd=ROOT, env=env,
                                text=True, capture_output=True, timeout=60)
        assert result.returncode == expected, result.stdout + result.stderr
        return result

    # AF_UNIX uses a kernel path length limit, so keep the test deployment directory short.
    with TemporaryDirectory(prefix="jai-ro-") as directory:
        run = Path(directory) / "service"
        dist = tmp_path / "distribution"
        credential = _private(tmp_path / "fixture-credential", "dummy-local-test")
        review = _private(tmp_path / "access-record", "single operator, local test only")
        owner = _private(tmp_path / "owner-record", "synthetic owner")
        workspace = _private(tmp_path / "workspace-record", "synthetic workspace")
        now = int(time.time())
        invoke("--export-chatgpt-mcp-read-only", dist, prefix=["sh", str(ROOT / "install.sh")])
        prepare = (
            "prepare", "--run", run, "--distribution", dist, "--organization", "org_example",
            "--tunnel", "tunnel-example", "--credential-file", credential, "--access-record", review,
            "--from", _utc(now - 1), "--until", _utc(now + 3600), "--port", port,
        )
        invoke(*prepare)
        invoke(*prepare, expected=2)
        assert run.stat().st_mode & 0o777 == 0o700
        assert not (run / "tls" / "ca.key").exists()
        boundary = json.loads(invoke("doctor", "--run", run).stdout)["boundary_sha256"]

        invoke("binding-records", "--run", run, "--connection", "plugin_asdk_app_" + "a" * 32,
               "--workspace-record", workspace, "--owner-record", owner)
        records = run / "records"
        binding = ("--run", run, "--scope-sha256", _digest(records / "deployment-scope.json"))
        invoke("bind", *binding, "--registration-sha256", "0" * 64, expected=2)
        registration = ("--registration-sha256", _digest(records / "registration.json"))
        invoke("bind", *binding, *registration)
        invoke("verify-binding", *binding, *registration)
        assert (run / "private-binding" / "plugin" / ".app.json").is_file()

        # Mirror only the local provider-client health interface. Real curl still
        # performs TLS discovery against the live JAI listener.
        real_curl = shutil.which("curl")
        shim = tmp_path / "curl"
        shim.write_text(f"#!{sys.executable}\n" + f'''import json
from datetime import datetime, timezone
from pathlib import Path
import os
import sys

args = sys.argv[1:]
if "--unix-socket" not in args:
    os.execv({real_curl!r}, [{real_curl!r}, *args])
socket = Path(args[args.index("--unix-socket") + 1])
assert socket == Path({str(run / "health.sock")!r})
if not socket.exists() or socket.with_suffix(".sock.failed").exists():
    sys.exit(22)
path = args[-1]
answers = {{
    "http://localhost/readyz": {{}},
    "http://localhost/health/control-plane": {{
        "details": {{"last_success": datetime.now(timezone.utc).isoformat(), "consecutive_failures": 0}}
    }},
    "http://localhost/health/mcp": {{
        "details": {{"channel": "main", "transport": "http-streamable",
                     "startup_probe": {{"state": "succeeded"}}}}
    }},
    "http://localhost/health/oauth": {{"state": "disabled", "reason_code": "disabled_by_configuration"}},
}}
print(json.dumps(answers[path]))
''', encoding="utf-8")
        shim.chmod(0o700)
        env["PATH"] = str(tmp_path) + os.pathsep + env["PATH"]
        client = tmp_path / "local-tunnel-stand-in"
        client.write_text(f"#!{sys.executable}\n" + '''import json
from pathlib import Path
import signal
import sys

config = json.loads(Path(sys.argv[-1]).read_bytes())
assert sys.argv[1:3] == ["run", "--config"]
Path(config["health"]["unix_socket"]).touch(exist_ok=False)
while True:
    signal.pause()
''', encoding="utf-8")
        client.chmod(0o700)
        start = ["start", "--run", str(run), "--tunnel-client", str(client),
                 "--client-sha256", _digest(client), "--boundary-sha256", boundary]
        invoke(*start[:-1], "0" * 64, expected=2)
        with subprocess.Popen(command + start, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, start_new_session=True) as process:
            try:
                output = b""
                end = time.monotonic() + 25
                while b"JAI read-only tunnel is ready" not in output and time.monotonic() < end:
                    if select.select([process.stdout], [], [], 1)[0]:
                        data = os.read(process.stdout.fileno(), 4096)
                        if not data:
                            break
                        output += data
                logs = [file.read_text() for file in run.glob("logs.*/*.log")]
                if b"JAI read-only tunnel is ready" not in output:
                    pytest.fail(output.decode() + "\n".join(logs))
                invoke(*start, expected=2)
                (run / "health.sock.failed").touch()
                assert process.wait(timeout=12) != 0
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    process.wait(timeout=25)
        with socket.socket() as probe:
            assert probe.connect_ex(("127.0.0.1", port)) != 0
