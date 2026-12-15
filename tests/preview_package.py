# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Generate the minimal local ChatGPT Work preview from an explicit source tree."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))

from adapters.chatgpt import ChatGPTAdapter
from packaging_archive import FilePlan, LogicalFile, publish


_SETUP_ROOT = Path(__file__).resolve().parents[1]
_FIXTURE_ROOT = "tests/fixtures/work-preview"
_FIXTURE_FILES = ("SKILL.md", "references/greeting.md", "references/index.json", "scripts/greet.py")


def _make_plan(root):
    # Reuse the release reader's openat/no-follow containment and identity checks.
    runtime_tools = str(_SETUP_ROOT / ".ai/runtime/tools")
    if runtime_tools not in sys.path:
        sys.path.append(runtime_tools)
    from release_bundle import _read_resource

    sources = {"LICENSE": "LICENSE"}
    sources.update({f"skills/jai-preview/{path}": f"{_FIXTURE_ROOT}/{path}" for path in _FIXTURE_FILES})
    files = []
    for path, source in sources.items():
        raw, _ = _read_resource(root, source)
        digest = sha256(raw).hexdigest()
        files.append(LogicalFile(path, raw, digest, source, digest, "BSD-4-Clause"))
    return FilePlan(tuple(files), ("canonical-catalog", "chat", "claude", "live-script-execution", "mcp"))


def main(argv=None):
    """Write one new preview ZIP and report its assurance metadata to stdout.

    Args:
        argv: Optional CLI arguments with an explicit source root and output ZIP.
    Returns:
        Zero on success, one on a rejected plan, source or output.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="reviewed source tree")
    parser.add_argument("--output", type=Path, required=True, help="new ZIP path under an existing directory")
    args = parser.parse_args(argv)
    try:
        plan = _make_plan(args.root)
        adapter = ChatGPTAdapter("jai-work-preview", "0.1.0", "JAI offline packaging preview.")
        result = publish(plan, adapter, args.output, surface="work", profile="A")
    except (ValueError, OSError) as error:
        print(f"Preview build failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps({"manifest": json.loads(result.manifest), "envelope": json.loads(result.envelope)},
                     ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
