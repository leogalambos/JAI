# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the actual Work Markdown parser and reference boundaries."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))

from adapters.work_references import validate_references


ROOT = "skills/jai-lite"
ENTRY = f"{ROOT}/SKILL.md"
SOURCE = f"{ROOT}/references/nested/source.md"
TARGET = f"{ROOT}/references/target.md"
OTHER_SKILL = "skills/elsewhere/SKILL.md"


def test_resolves_relative_references_definitions_fragments_and_inert_examples():
    documents = {
        ENTRY: "[start](references/nested/source.md) and `references/target.md`",
        SOURCE: "[target][ref]\n\n[ref]: <../target.md#section>\n\n"
                "![diagram](../diagram.md)\n\n"
                "See [website](https://example.org)\n\n"
                "```markdown\n[example](/absolute.txt)\n```\n",
        TARGET: "# Section\n",
    }
    assert validate_references(documents, dict.fromkeys([*documents, f"{ROOT}/references/diagram.md"])) is None


@pytest.mark.parametrize("target", [
    "../../../../outside.md", "../../../elsewhere/SKILL.md", "/tmp/file.md", "C:/file.md",
    "//example.org/file", "file:///tmp/file.md", "%2e%2e/target.md", "../target.md?x=y",
    "../missing.md", "../Target.md", "../target.md#missing", "no-directory/../../target.md",
    "../target.md%00", "https://name@example.org/file", "../.hidden.md",
])
def test_rejects_prohibited_or_unresolved_destinations(target):
    documents = {SOURCE: f"[source]({target})", TARGET: "# Section"}
    members = dict.fromkeys([*documents, OTHER_SKILL, "outside.md", f"{ROOT}/references/.hidden.md"])
    with pytest.raises(ValueError):
        validate_references(documents, members)


@pytest.mark.parametrize("text,reason", [
    ("[see][missing]", "unresolved"),
    ("[see][ref]\n\n[ref]: ../target.md\n[Ref]: ../target.md", "ambiguous"),
    ("[Ref X]: ../target.md\n[Ref  X]: ../target.md", "ambiguous"),
    ("[unused]: ../missing.md", "missing"),
    ("<a href='../target.md'>raw</a>", "raw HTML"),
    ("<!-- comment --> <img src='/outside.md'>", "raw HTML"),
])
def test_rejects_invalid_alternate_link_forms(text, reason):
    documents = {SOURCE: text, TARGET: "# Section"}
    with pytest.raises(ValueError, match=reason):
        validate_references(documents, dict.fromkeys(documents))
