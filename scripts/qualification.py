# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Plan or run JAI qualification with exact pytest partitioning.

Run from the checkout with a trusted Python environment. Use --phase offline
--dry-run to collect only, under the offline guard. For execution supply an
approved environment manifest, a verified Inspector, a fresh external TMPDIR
and a private evidence directory. Execute loopback in an isolated Linux VM
with no external interfaces or routes. Use the same evidence directory for
all phases. Exit 0 means the requested action succeeded, and 2 means invalid
arguments, a failed gate or blocked prerequisites. A Linux result records
the outstanding native Windows case separately from executed test calls.
"""
import argparse
import ast
from hashlib import sha256
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time

import pytest

if __package__:
    from . import qualification_preflight, run_tests, test_selection
else:
    import qualification_preflight
    import run_tests
    import test_selection


ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / ".ai/runtime/tools/offline_guard.py"
SOCKET_CASES = {
    "tests/test_governed_dispatch.py::test_native_boundary_denies_each_host_operation_and_inherited_capability",
    "tests/test_read_only_operator.py::test_shipped_commands_prepare_bind_and_stop_on_loss_of_local_tunnel",
}
NETWORK_FIXTURES = {
    "tests/test_web_authentication.py": {"idp"},
    "tests/test_web_mcp_b0.py": {"idp"},
    "tests/test_web_mcp_http.py": {"idp", "inspector"},
    "tests/test_web_mcp_receipt.py": {"idp", "inspector"},
    "tests/test_read_probe.py": {"idp", "probe", "tunnel_probe"},
    "tests/test_workflow_listener.py": {"idp", "probe", "tunnel_probe"},
}
_NETWORK_NAMES = set().union(*NETWORK_FIXTURES.values())
# These declarations create disposable certificate files, without opening a listener.
_CERTIFICATE_MODULES = {"tests/test_read_probe.py", "tests/test_workflow_listener.py",
                        "tests/test_listener_storage.py"}
_TRANSPORT_WORDS = {"socket", "network", "http", "https", "loopback", "tls", "listener", "server", "tunnel"}
WINDOWS_CASE = "tests/test_fabric_explorer_helper.py::test_smoke_report_rejects_case_aliased_fixture_path"
_WINDOWS_REASON = "Windows case-insensitive path behavior requires native Windows"
SIX_LAYER = {
    "tests/test_framework_native.py::test_six_layer_native_store_reconciles_the_shared_risk_report"
    + f"[{carrier}]" for carrier in ("codex", "claude")
}


def partition(nodes, catalog):
    """Classify the full pytest collection by actual local-network dependencies.

    Args:
        nodes: Iterable of (node ID, fixture names) pairs from the unfiltered
            pytest collection. Parametrized identities must be preserved.
        catalog: Maintained test catalogue with module ownership and tags.
    Returns:
        Ordered node lists for the offline and loopback environments.
    Raises:
        ValueError: A node is malformed, duplicated or outside the catalogue,
            a required case is missing, or the execution scope is ambiguous.
    """
    groups = {"offline": [], "loopback": []}
    seen = set()
    for node, fixtures in nodes:
        module, separator, name = node.partition("::")
        if not separator or not name or node in seen:
            raise ValueError(f"Invalid or duplicate pytest identity: {node}")
        test_selection.tags_for_node(catalog, node)
        seen.add(node)
        case = node.split("[", 1)[0]
        network = _NETWORK_NAMES.intersection(fixtures)
        if not network <= NETWORK_FIXTURES.get(module, set()):
            raise ValueError(f"Unclassified network fixture: {node}")
        reviewed = network | ({"tunnel_certificates"} if module in _CERTIFICATE_MODULES else set())
        if any(set(name.lower().split("_")) & _TRANSPORT_WORDS for name in fixtures if name not in reviewed):
            raise ValueError(f"Unclassified transport fixture: {node}")
        if case in SOCKET_CASES or network:
            groups["loopback"].append(node)
        else:
            groups["offline"].append(node)
    if {node.split("::", 1)[0] for node in seen} != set(catalog["modules"]):
        raise ValueError("Full collection differs from maintained module catalogue")
    if not SOCKET_CASES <= seen or not SIX_LAYER <= set(groups["offline"]):
        raise ValueError("Required socket or six-layer cases are missing")
    return groups


def _transport_calls(tree):
    """Conservatively recognise direct network operations and imported HTTP client aliases."""
    libraries = {"httpx", "httpx2", "requests"}
    operations = {"Client", "AsyncClient", "Session", "get", "post", "put", "patch", "delete",
                  "head", "options", "request", "stream", "send"}
    aliases = {}
    for item in ast.walk(tree):
        if isinstance(item, ast.Import):
            for name in item.names:
                if name.name in libraries:
                    aliases[name.asname or name.name] = name.name
        elif isinstance(item, ast.ImportFrom) and item.module in libraries:
            for name in item.names:
                aliases[name.asname or name.name] = item.module + "." + name.name
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call):
            continue
        target = ast.unparse(call.func)
        prefix, separator, suffix = target.partition(".")
        target = aliases.get(prefix, prefix) + separator + suffix
        name = target.split(".")[-1]
        if name in {"socket", "create_connection", "ThreadingHTTPServer", "HTTPServer",
                    "HTTPSConnection", "HTTPConnection", "urlopen"}:
            yield call
        if target.split(".")[0] in libraries and name in operations:
            if name in {"Client", "AsyncClient"} and any(
                    keyword.arg == "transport" and isinstance(keyword.value, ast.Call)
                    and ast.unparse(keyword.value.func) in {"httpx.MockTransport", "httpx2.MockTransport"}
                    for keyword in call.keywords):
                continue
            yield call


def _check_transport_sources(plan):
    """Reject direct network calls outside reviewed test cases and fixture modules."""
    loopback = {node.split("[", 1)[0] for node in plan["loopback"]}
    modules = {node.split("::", 1)[0] for group in plan.values() for node in group}
    for module in modules:
        source = (ROOT / module).read_bytes()
        if not any(token in source for token in (b"socket", b"HTTP", b"create_connection", b"urlopen",
                                                b"httpx", b"requests")):
            continue
        tree = ast.parse(source)
        calls = set(_transport_calls(tree))
        declarations = [(module, item) for item in tree.body]
        declarations.extend((module + "::" + item.name, method)
                            for item in tree.body if isinstance(item, ast.ClassDef)
                            for method in item.body)
        for owner, function in declarations:
            if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not calls.intersection(ast.walk(function)):
                continue
            case = owner + "::" + function.name
            if case not in loopback and (owner != module or function.name.startswith("test_")
                                        or module not in NETWORK_FIXTURES):
                raise ValueError(f"Unclassified transport call: {case}")


def reconcile(plan, offline, loopback):
    """Validate exact, disjoint execution against an independently collected plan.

    Args:
        plan: Full node partition, keyed by offline and loopback.
        offline: Accounted offline node IDs, including declared platform prerequisites.
        loopback: Accounted local-network node IDs.
    Returns:
        Total number of distinct accounted nodes.
    Raises:
        ValueError: A group is missing, duplicated, overlapping or mismatched.
    """
    if set(plan) != {"offline", "loopback"}:
        raise ValueError("Unknown partition")
    for group, actual in (("offline", offline), ("loopback", loopback)):
        if not actual or len(actual) != len(set(actual)) or set(actual) != set(plan[group]):
            raise ValueError(f"Incomplete, duplicate or unexpected {group} execution")
        if len(plan[group]) != len(actual):
            raise ValueError(f"Duplicate {group} plan entries")
    if set(offline).intersection(loopback):
        raise ValueError("Execution groups overlap")
    return len(offline) + len(loopback)


def _write(path, data):
    with path.open("x", encoding="utf-8") as output:
        json.dump(data, output, indent=2, sort_keys=True)
        output.write("\n")


def pytest_addoption(parser):
    """Register private selection arguments when invoked as a pytest plugin.

    Args:
        parser: Pytest argument parser.
    Returns:
        None.
    Raises:
        ValueError: Pytest reports a conflicting option.
    """
    parser.addoption("--qualification-plan", type=Path, required=True)
    parser.addoption("--qualification-phase", choices=("collect", "offline", "loopback"), required=True)


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config, items):
    """Check all collected identities before selecting the requested partition.

    Args:
        config: Pytest configuration including the immutable collection plan.
        items: Complete collected item list, filtered in place for execution.
    Returns:
        None.
    Raises:
        pytest.UsageError: Collection changed or classification failed.
        OSError: Plan storage is unavailable.
    """
    phase = config.getoption("qualification_phase")
    path = config.getoption("qualification_plan")
    try:
        catalog = test_selection.load_catalog(ROOT)
        plan = partition(((item.nodeid, item.fixturenames) for item in items), catalog)
        _check_transport_sources(plan)
        if phase == "collect":
            _write(path, plan)
            return
        if plan != json.loads(path.read_text(encoding="utf-8")):
            raise ValueError("Full collection or partition changed since planning")
        if phase == "offline" and os.environ.get("JAI_OFFLINE_GUARD_ACTIVE") != "1":
            raise ValueError("Offline execution requires the maintained guard")
        if phase == "loopback":
            _loopback()
        chosen = set(plan[phase])
        deselected = [item for item in items if item.nodeid not in chosen]
        config.hook.pytest_deselected(items=deselected)
        items[:] = [item for item in items if item.nodeid in chosen]
        _results.clear()
    except ValueError as exc:
        raise pytest.UsageError(str(exc)) from exc


def pytest_runtest_logreport(report):
    """Record phase outcomes without replacing pytest's own test semantics.

    Args:
        report: Pytest setup, call or teardown report.
    Returns:
        None.
    Raises:
        None. Duplicate and missing results are rejected at session finish.
    """
    if report.when == "call" or not report.passed:
        outcome = report.outcome
        if (report.nodeid == WINDOWS_CASE and report.when == "setup" and outcome == "skipped"
                and sys.platform == "linux" and isinstance(report.longrepr, tuple)
                and report.longrepr[2] == "Skipped: " + _WINDOWS_REASON):
            outcome = "requires-windows"
        _results.append([report.nodeid, report.when, outcome])


_results = []


def _accounted(rows, phase):
    """Validate recorded calls and distinguish the exact native Windows prerequisite."""
    accounted = []
    for node, when, status in rows:
        if (when, status) != ("call", "passed"):
            if not (phase == "offline" and sys.platform == "linux" and node == WINDOWS_CASE
                    and (when, status) == ("setup", "requires-windows")):
                raise ValueError(f"Unsuccessful or incomplete test: {node}")
        accounted.append(node)
    return accounted


def pytest_sessionfinish(session, exitstatus):
    """Persist actual outcomes and reject incomplete or unexpected skips.

    Args:
        session: Finished pytest session.
        exitstatus: Pytest outcome before qualification checks.
    Returns:
        None.
    Raises:
        OSError: Evidence cannot be persisted.
    """
    config = session.config
    phase = config.getoption("qualification_phase")
    if phase == "collect":
        return
    path = config.getoption("qualification_plan")
    _write(path.parent / f"{phase}-results.json", _results)
    if exitstatus == 0:
        try:
            if _accounted(_results, phase) != [item.nodeid for item in session.items]:
                raise ValueError("Incomplete test evidence")
        except ValueError:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED


def _loopback():
    """Require an already isolated host with no non-loopback network devices."""
    if sys.platform != "linux" or os.environ.get("JAI_OFFLINE_GUARD_ACTIVE"):
        raise ValueError("Loopback requires a separate isolated Linux environment")
    if {name for _, name in socket.if_nameindex()} != {"lo"}:
        raise ValueError("External interface present. Use a disposable VM without network adapters")
    routes = Path("/proc/net/route").read_text().splitlines()[1:]
    if any(row.split()[0] != "lo" or row.split()[1] == "00000000" for row in routes):
        raise ValueError("Unexpected IPv4 route")
    for row in Path("/proc/net/ipv6_route").read_text().splitlines():
        fields = row.split()
        if fields[-1] != "lo" or (fields[1] == "00" and not int(fields[-2], 16) & 0x200):
            raise ValueError("Unexpected IPv6 route")


def _commands(plan, phase):
    catalog = test_selection.load_catalog(ROOT)
    modules, _ = run_tests.python_selection(ROOT, catalog, "full", [])
    if set(modules) != set(test_selection.maintained_modules(ROOT)):
        raise ValueError("Maintain exact catalogue coverage before qualification")
    if phase == "native":
        return [sys.executable, "scripts/run_tests.py", "--profile", "full", "--scope", "native"]
    command = [sys.executable, "-u", "-m", "pytest", "-q", "--strict-markers", "--durations=10",
               "-p", "scripts.qualification", "--qualification-plan", str(plan),
               "--qualification-phase", phase]
    if phase == "collect":
        command.append("--collect-only")
    return command + modules


def _environment(inspector):
    """Bind the exact reviewed source, installed versions and selected executable bytes."""
    if __package__:
        from .prepare_release import reviewed_source_digest
    else:
        from prepare_release import reviewed_source_digest

    files = [ROOT / name for name in ("requirements.txt", "requirements-ci.txt",
             ".ai/setup/web/requirements-read-only.txt", "ci/test-catalog.json",
             "apps/fabric-explorer/desktop/package-lock.json",
             "apps/fabric-explorer/packages/contracts/package-lock.json",
             "apps/fabric-explorer/desktop/dist/import-worker.cjs",
             "apps/fabric-explorer/desktop/vendor/sigma/.cache/upstream/.jai-prepared.json")]
    files += [Path(sys.executable), inspector]
    for name in ("node", "npm", "libreoffice", "pdftoppm"):
        tool = shutil.which(name)
        if not tool:
            raise ValueError(f"Missing executable: {name}")
        files.append(Path(tool))
    return {"source": reviewed_source_digest(ROOT), "platform": platform.platform(),
            "python": platform.python_version(),
            "packages": sorted([dist.metadata["Name"], dist.version] for dist in metadata.distributions()),
            "files": {str(path): sha256(path.read_bytes()).hexdigest() for path in files}}


def _gate(directory, name, command, *, env=None):
    """Retain the real exit status, duration, invocation and private diagnostics."""
    if env is None:
        command = [sys.executable, str(GUARD), "run", "--stream", "--root", str(ROOT),
                   "--timeout", "7200", "--", *command]
    start = time.monotonic()
    with (directory / f"{name}.log").open("xb") as log:
        process = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL)
    _write(directory / f"{name}.json", {"command": command, "exit": process.returncode,
                                         "seconds": time.monotonic() - start})
    if process.returncode:
        raise ValueError(f"{name} exited {process.returncode}. Inspect the private log")


def _collection_diagnostic(log):
    """Return only recognised failure classes and maintained module names from private output."""
    catalog = test_selection.load_catalog(ROOT)
    with log.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            match = re.match(r"^ERROR: (Unclassified network fixture|Unclassified transport fixture|"
                             r"Unclassified transport call|Invalid or duplicate pytest identity): "
                             r"((?:tests|apps)/[\w/.-]+\.py)::", line)
            if match and match[2] in catalog["modules"]:
                return f"{match[1]} in {match[2]}"
            if line.startswith("ERROR: Full collection differs from maintained module catalogue"):
                return "Full collection differs from maintained module catalogue"
            if line.startswith("ERROR: Required socket or six-layer cases are missing"):
                return "Required socket or six-layer cases are missing"
    return "Check the offline guard, pytest imports and maintained module catalogue"


def _execute(args):
    if not args.inspector or not args.inspector.is_absolute() or not args.evidence:
        raise ValueError("Supply the absolute verified Inspector and private evidence directory")
    qualification_preflight._fixture_root(Path(os.environ.get("TMPDIR", "")))
    root = args.evidence
    if not root.is_absolute() or root.resolve() != root or root.is_relative_to(ROOT):
        raise ValueError("Evidence must be an absolute external path without symlinks")
    if root == Path(os.environ["TMPDIR"]):
        raise ValueError("Evidence and fixtures require separate directories")
    if args.phase == "offline":
        qualification_preflight._fixture_root(root)
    elif root.stat().st_uid != os.geteuid() or root.stat().st_mode & 0o077:
        raise ValueError("Evidence directory must be owner-only")
    if args.phase == "loopback":
        _loopback()
    directory = root / args.phase
    directory.mkdir(mode=0o700)
    common = root / "offline"
    plan = common / "plan.json"
    manifest = _environment(args.inspector)
    _write(directory / "environment.json", manifest)
    if not args.manifest or json.loads(args.manifest.read_text()) != manifest:
        raise ValueError("Supply the independently verified exact environment manifest")
    if args.phase != "offline" and json.loads((common / "environment.json").read_text()) != manifest:
        raise ValueError("Environment changed since offline planning")
    _gate(directory, "preflight", [sys.executable, "scripts/qualification_preflight.py",
                                    "--inspector", str(args.inspector)])
    if args.phase == "offline":
        _gate(directory, "collection", _commands(plan, "collect"))
    if args.phase == "loopback":
        if json.loads((common / "offline.json").read_text())["exit"] != 0:
            raise ValueError("Offline gate failed")
        env = {key: os.environ[key] for key in ("PATH", "HOME", "TMPDIR", "LANG") if key in os.environ}
        env.update(JAI_MCP_INSPECTOR=str(args.inspector), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
                   PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
        _gate(directory, "loopback", _commands(plan, "loopback"), env=env)
        rows = [json.loads((common / f"{phase}-results.json").read_text()) for phase in ("offline", "loopback")]
        total = reconcile(json.loads(plan.read_text()), _accounted(rows[0], "offline"),
                          _accounted(rows[1], "loopback"))
        pending = [node for node, _, outcome in rows[0] if outcome == "requires-windows"]
        _write(directory / "reconciliation.json", {
            "accounted": total, "executed": total - len(pending), "platform_prerequisites": pending,
            "status": "BLOCKED" if pending else "COMPLETE",
            "plan_sha256": sha256(plan.read_bytes()).hexdigest()})
        if pending:
            raise ValueError("Native Windows evidence remains outstanding")
    else:
        _gate(directory, args.phase, _commands(plan, args.phase))


def main(argv=None):
    """Plan a guarded collection or execute one qualification phase.

    Args:
        argv: Optional list of CLI arguments. None uses the process arguments.
    Returns:
        Zero for a successful requested action, two for a blocked or failed gate.
    Raises:
        SystemExit: Invalid CLI syntax.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("offline", "loopback", "native"), required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--inspector", type=Path)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.dry_run:
            with tempfile.TemporaryDirectory() as tmp:
                directory = Path(tmp)
                plan = directory / "plan.json"
                try:
                    _gate(directory, "collection", _commands(plan, "collect"))
                except ValueError:
                    log = directory / "collection.log"
                    if not log.is_file():
                        raise
                    status = json.loads((directory / "collection.json").read_text())["exit"]
                    raise ValueError(f"Collection exited {status}. {_collection_diagnostic(log)}") from None
                groups = json.loads(plan.read_text())
                result = {"status": "PLANNED", "groups": groups,
                          "commands": {phase: _commands(Path("plan.json"), phase)
                                       for phase in ("offline", "loopback", "native")}}
                if args.inspector:
                    if not args.inspector.is_absolute():
                        raise ValueError("Supply the absolute verified Inspector")
                    result["environment"] = _environment(args.inspector)
                print(json.dumps(result))
        else:
            _execute(args)
        return 0
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
