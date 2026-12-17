# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Map JAI Lite files to one standalone Agent Skills folder-root archive."""

from dataclasses import dataclass
from pathlib import PurePosixPath

from adapters.chatgpt import _json, _name, _skill_body
from adapters.work_references import validate_references
from packaging_archive import AdapterSpec


@dataclass(frozen=True)
class StandaloneSkillAdapter:
    """Validate an Agent Skills folder and its portable JAI references.

    The name is both the single archive root and the SKILL.md name.
    Invalid names or archives raise ValueError. There is no plugin manifest.
    """

    name: str

    def __post_init__(self):
        if not _name(self.name):
            raise ValueError("invalid standalone skill identity")

    @property
    def spec(self):
        """Return the standalone Agent Skills target, roots and manifest policy."""
        return AdapterSpec("agent-skills", "agent-skills/1", None, (self.name,), (("standalone", "A"),))

    def manifest(self):
        """Return None because SKILL.md is an ordinary planned file in this format."""
        return None

    def map_path(self, logical_path):
        """Map logical_path from the common skill layout into the folder root."""
        if logical_path == "LICENSE":
            return f"{self.name}/LICENSE"
        prefix = f"skills/{self.name}/"
        if not logical_path.startswith(prefix):
            raise ValueError("standalone export requires files from the same skill")
        return f"{self.name}/{logical_path.removeprefix(prefix)}"

    def validate(self, members):
        """Check members for the exact UTF-8 skill layout and resolvable local links."""
        root = self.name + "/"
        entry = root + "SKILL.md"
        license_path = root + "LICENSE"
        if entry not in members or not members.get(license_path, b"").strip():
            raise ValueError("standalone skill requires SKILL.md and its licence")
        documents = {entry: _skill_body(members[entry], self.name)}
        for path, data in members.items():
            if path in {entry, license_path}:
                continue
            suffix = PurePosixPath(path).suffix
            if path.startswith(root + "references/") and suffix in {".json", ".md"}:
                if suffix == ".json":
                    _json(data)
                else:
                    documents[path] = data.decode("utf-8")
            elif not (path.startswith(root + "scripts/") and suffix == ".py"):
                raise ValueError(f"unexpected standalone skill resource: {path}")
        validate_references(documents, members, root_depth=1)
