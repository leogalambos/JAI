# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Check local prerequisites before qualification, without installing dependencies.

Run under offline_guard with a trusted PATH and an empty, private, external
TMPDIR. Supply the absolute path of the separately verified Inspector via
--inspector. Exit 0 means prerequisites were observed. Exit 1 blocks the run.
The operator must separately verify executable and build provenance. Version
probes and nonempty files provide no evidence of integrity or interoperability.
"""
import argparse
from importlib import metadata
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

if __package__:
    from . import check_ci_environment, run_tests
else:
    import check_ci_environment
    import run_tests


ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "apps/fabric-explorer/desktop"


def _fixture_root(path):
    """Reject unsafe storage before writing a probe or invoking renderers."""
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("Set TMPDIR to an absolute, normalized directory")
    for entry in (*reversed(path.parents), path):
        info = entry.lstat()
        sticky = entry == Path("/tmp") and info.st_mode & stat.S_ISVTX
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid not in {0, os.geteuid()}
                or (info.st_mode & 0o022 and not sticky)):
            raise ValueError("TMPDIR requires trusted, non-writable ancestors and no links")
        if entry == ROOT or (entry / ".git").exists():
            raise ValueError("Move TMPDIR outside the checkout and all Git worktrees")
    if info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ValueError("Create an owner-only TMPDIR with mode 0700")
    if any(path.iterdir()):
        raise ValueError("Use a fresh empty TMPDIR for qualification")
    with tempfile.TemporaryDirectory(dir=path) as directory:
        probe = Path(directory) / "probe"
        probe.write_bytes(b"fixture")
        if probe.read_bytes() != b"fixture":
            raise ValueError("TMPDIR failed the storage probe")
    if any(path.iterdir()):
        raise ValueError("TMPDIR cleanup failed")


def _requirements(root):
    """Evaluate the direct requirements and the CI site's inherited ranges."""
    try:
        from packaging.requirements import InvalidRequirement, Requirement
    except ImportError:
        yield "Install the maintained CI environment including packaging"
        return
    for name in ("requirements-ci.txt", "requirements.txt", ".ai/setup/web/requirements-read-only.txt"):
        for raw in (root / name).read_text(encoding="utf-8").splitlines():
            line = raw.partition("#")[0].strip()
            if not line or line == "-r requirements.txt":
                continue
            try:
                requirement = Requirement(line)
            except InvalidRequirement:
                yield f"Unsupported dependency declaration in {name}. Review the preflight contract"
                continue
            try:
                actual = metadata.version(requirement.name)
            except metadata.PackageNotFoundError:
                actual = "missing"
            if actual == "missing" or actual not in requirement.specifier:
                yield f"{line} required, found {actual}. Provision from {name}"


def _desktop_inputs(desktop):
    """Require the worker and the SDK package entry points, not just directories."""
    for relative in ("node_modules/vitest/vitest.mjs", "dist/import-worker.cjs",
                     "vendor/sigma/.cache/upstream/.jai-prepared.json",
                     "vendor/sigma/.cache/dist/index.js", "vendor/sigma/.cache/dist/index.cjs",
                     "vendor/sigma/.cache/dist/types/index.d.ts"):
        path = desktop / relative
        if not path.is_file() or path.stat().st_size == 0:
            yield f"Desktop missing or empty {relative}. Prepare the pinned SDK and build the worker"


def _version(command, expected):
    """Report version drift or execution failure without printing child diagnostics."""
    try:
        actual = check_ci_environment.run(command, timeout=15).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return f"Cannot execute {command[0]}. Provision the verified tool at {expected}"
    if actual != expected:
        return f"{command[0]} requires {expected}. Select the pinned executable"
    return None


def main(argv=None):
    """Check readiness for local qualification.

    Args:
        argv: CLI arguments, or None to use the process arguments.
    Returns:
        Zero for readiness, one for missing prerequisites.
    Raises:
        SystemExit: Invalid CLI arguments.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inspector", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        _fixture_root(Path(os.environ.get("TMPDIR", "")))
    except (ValueError, OSError) as exc:
        print(f"BLOCKED storage: {exc}", file=sys.stderr)
        return 1
    errors = list(_requirements(ROOT))
    try:
        run_tests._check_full_python_environment(ROOT)
    except ValueError as exc:
        errors.append(str(exc))
    report = check_ci_environment.verify()
    errors.extend(report["errors"])
    print(f"Python {report['python']} (CI requires 3.12)")
    for command, version in ((["node", "--version"], "v24.22.2"),
                             (["npm", "--version"], "11.21.2")):
        problem = _version(command, version)
        if problem:
            errors.append(problem)
    if not args.inspector.is_absolute():
        errors.append("Supply the absolute path of the verified Inspector")
    else:
        problem = _version([str(args.inspector), "--cli", "--version"], "2.17.0")
        if problem:
            errors.append(problem)
    errors.extend(_desktop_inputs(DESKTOP))
    for error in errors:
        print(f"BLOCKED {error}", file=sys.stderr)
    if errors:
        return 1
    print("Local prerequisites observed. Run the separate qualification suites.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
