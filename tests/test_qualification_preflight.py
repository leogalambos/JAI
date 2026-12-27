# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Exercise preflight rejection and probe cleanup without downloading tools."""
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import qualification_preflight as preflight


@pytest.fixture
def trusted_tmp(monkeypatch, tmp_path):
    """Model an external sticky /tmp under a sandbox that remaps its UID and mounts Git metadata."""
    original = Path.lstat
    exists = Path.exists

    def lstat(path):
        info = original(path)
        if path != Path("/tmp"):
            return info
        fields = list(info)
        fields[4] = 0
        return os.stat_result(fields)

    monkeypatch.setattr(Path, "lstat", lstat)
    monkeypatch.setattr(Path, "exists", lambda path: path != Path("/tmp/.git") and exists(path))
    return tmp_path


def test_fixture_probe_cleans_up(trusted_tmp):
    """Keep the caller's directory and remove the temporary probe."""
    trusted_tmp.chmod(0o700)
    preflight._fixture_root(trusted_tmp)
    assert trusted_tmp.is_dir()
    assert list(trusted_tmp.iterdir()) == []


@pytest.mark.parametrize("defect", ["relative", "link", "ancestor", "worktree", "mode", "occupied"])
def test_reject_unsafe_storage(trusted_tmp, defect):
    """Refuse unsafe storage before touching any existing files."""
    directory = trusted_tmp / "fixtures"
    directory.mkdir(mode=0o700)
    if defect == "relative":
        directory = Path("fixtures")
    elif defect == "link":
        link = trusted_tmp / "link"
        link.symlink_to(directory)
        directory = link
    elif defect == "ancestor":
        trusted_tmp.chmod(0o772)
    elif defect == "worktree":
        (trusted_tmp / ".git").write_text("gitdir: elsewhere")
    elif defect == "mode":
        directory.chmod(0o750)
    else:
        (directory / "existing").write_text("retain")
    with pytest.raises(ValueError):
        preflight._fixture_root(directory)
    if defect == "occupied":
        assert (directory / "existing").read_text() == "retain"


def test_reject_foreign_owner(trusted_tmp, monkeypatch):
    """Reject an untrusted parent even when its permissions are restrictive."""
    original = Path.lstat

    def lstat(path):
        info = original(path)
        if path != trusted_tmp:
            return info
        fields = list(info)
        fields[4] = os.geteuid() + 1
        return os.stat_result(fields)

    monkeypatch.setattr(Path, "lstat", lstat)
    with pytest.raises(ValueError, match="trusted"):
        preflight._fixture_root(trusted_tmp)


def test_pin_drift_and_missing_package(tmp_path):
    """Check inherited ranges, direct pins and absent packages."""
    (tmp_path / "requirements-ci.txt").write_text("-r requirements.txt\npytest==0.0\n")
    (tmp_path / "requirements.txt").write_text("pytest>=0,<999\npytest>=999,<1000\n")
    web = tmp_path / ".ai/setup/web"
    web.mkdir(parents=True)
    (web / "requirements-read-only.txt").write_text("nonexistent-fixture-package==1\n")
    problems = list(preflight._requirements(tmp_path))
    assert len(problems) == 3
    assert "pytest==0.0" in problems[0]
    assert "pytest>=999,<1000" in problems[1]
    assert "missing" in problems[2]


def test_desktop_requires_nonempty_inputs(tmp_path):
    """An empty SDK cache or worker cannot satisfy the build prerequisites."""
    inputs = ("node_modules/vitest/vitest.mjs", "dist/import-worker.cjs",
              "vendor/sigma/.cache/upstream/.jai-prepared.json",
              "vendor/sigma/.cache/dist/index.js", "vendor/sigma/.cache/dist/index.cjs",
              "vendor/sigma/.cache/dist/types/index.d.ts")
    for name in inputs:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    errors = list(preflight._desktop_inputs(tmp_path))
    assert len(errors) == len(inputs)
    for name in inputs:
        assert any(name in error for error in errors)
        (tmp_path / name).write_bytes(b"fixture")
    assert list(preflight._desktop_inputs(tmp_path)) == []


def test_version_probe(tmp_path):
    """Run a local executable and reject version mismatch and missing tools."""
    command = [sys.executable, "-c", "print('2.17.0')"]
    assert preflight._version(command, "2.17.0") is None
    assert "requires" in preflight._version(command, "2.16.0")
    assert "Cannot execute" in preflight._version([str(tmp_path / "absent")], "2.17.0")


def test_blocks_before_renderer(monkeypatch, capsys):
    """Do not start a renderer when no protected temporary root is supplied."""
    monkeypatch.delenv("TMPDIR", raising=False)
    monkeypatch.setattr(preflight.check_ci_environment, "verify", lambda: pytest.fail("renderer started"))
    assert preflight.main(["--inspector", "/missing"]) == 1
    assert "BLOCKED storage" in capsys.readouterr().err


def test_ci_probe_preserves_diagnostics_and_rejects_failed_process():
    """Probe a real local child and preserve failure diagnostics and exit code."""
    import subprocess
    import check_ci_environment

    command = [sys.executable, '-c', 'import sys; print("version"); print("diagnostic", file=sys.stderr)']
    result = check_ci_environment.run(command, timeout=15)
    assert result.stdout == 'version\n' and result.stderr == 'diagnostic\n'
    failed = [sys.executable, '-c', 'import sys; print("refused", file=sys.stderr); sys.exit(7)']
    with pytest.raises(subprocess.CalledProcessError) as rejected:
        check_ci_environment.run(failed, timeout=15)
    assert rejected.value.returncode == 7
    assert rejected.value.stderr == 'refused\n'


def test_environment_refuses_missing_renderer_before_conversion(monkeypatch):
    """A missing renderer blocks the CI check before any executable is launched."""
    import check_ci_environment

    monkeypatch.setattr(check_ci_environment, 'PYTHON_DEPENDENCIES', {})
    monkeypatch.setattr(check_ci_environment.sys, 'version_info', (3, 12, 0))
    monkeypatch.setattr(check_ci_environment.shutil, 'which', lambda name: None)
    monkeypatch.setattr(check_ci_environment, 'run', lambda *args, **kwargs: pytest.fail('unexpected execution'))
    report = check_ci_environment.verify()
    assert report['errors'] == ['System executable missing: libreoffice', 'System executable missing: pdftoppm']
    assert report['smoke_tests'] == {}


def test_preflight_reports_drift_without_running_relative_inspector(trusted_tmp, monkeypatch, capsys):
    """Exercise exact preflight diagnostics with synthetic local inputs and no renderer access."""
    trusted_tmp.chmod(0o700)
    monkeypatch.setenv('TMPDIR', str(trusted_tmp))
    monkeypatch.setattr(preflight, '_requirements', lambda root: ['fixture requirement mismatch'])
    monkeypatch.setattr(preflight.run_tests, '_check_full_python_environment', lambda root: None)
    monkeypatch.setattr(preflight.check_ci_environment, 'verify',
                        lambda: {'python': '3.12', 'errors': ['fixture renderer unavailable']})
    monkeypatch.setattr(preflight, '_desktop_inputs', lambda desktop: ['fixture worker missing'])
    calls = []

    def version(command, expected):
        calls.append((command, expected))
        return 'fixture Node drift' if command[0] == 'node' else None

    monkeypatch.setattr(preflight, '_version', version)
    assert preflight.main(['--inspector', 'relative-inspector']) == 1
    assert calls == [(['node', '--version'], 'v24.22.2'), (['npm', '--version'], '11.21.2')]
    report = capsys.readouterr()
    assert 'Local prerequisites observed' not in report.out
    assert 'Supply the absolute path' in report.err
    for reason in ('requirement mismatch', 'renderer unavailable', 'Node drift', 'worker missing'):
        assert reason in report.err
    assert not list(trusted_tmp.iterdir())
