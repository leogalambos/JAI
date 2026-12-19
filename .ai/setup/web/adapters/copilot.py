# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Plan a depth-bounded root-layout skill for Microsoft Copilot uploads."""

from collections import Counter
from dataclasses import dataclass
from pathlib import PurePosixPath

import ir
from adapters.chatgpt import _json, _name, _skill_body
from adapters.work_references import validate_references
from packaging_archive import AdapterSpec, _path, _paths
from routing import route

MAX_MEMBERS = 90
WARN_MEMBERS = 80
MAX_DIRECTORY_DEPTH = 2
MAX_ARCHIVE_BYTES = 50_000_000
MAX_FILE_BYTES = 25_000_000
MAX_INSTRUCTION_CHARACTERS = 20_000
_CATALOGUE = "references/catalogue/"


def catalogue_paths(paths):
    """Return collision-free catalogue-relative filenames for logical paths.

    Args:
        paths: Iterable of distinct regular member paths in the merged catalogue.
    Returns:
        A stable original-path to flat-filename mapping. A colliding flattened
        basename receives a deterministic full-path SHA-256 suffix.
    Raises:
        ValueError: A logical path is unsafe or no portable mapping exists.
    """
    paths = sorted(paths)
    _paths(paths, emitted=True)
    candidates = {path: path.replace("/", "--") for path in paths}
    counts = Counter(_path(name, emitted=True) for name in candidates.values())
    result = {path: name for path, name in candidates.items() if counts[_path(name, emitted=True)] == 1}
    used = {_path(name, emitted=True) for name in result.values()}
    for path in sorted(candidates.keys() - result.keys()):
        suffix = PurePosixPath(path).suffix
        stem = "resource-" + ir._sha(path.encode("utf-8"))
        name = stem + suffix
        counter = 0
        while _path(name, emitted=True) in used:
            counter += 1
            name = f"{stem}-{counter}{suffix}"
        result[path] = name
        used.add(_path(name, emitted=True))
    _paths((_CATALOGUE + name for name in result.values()), emitted=True)
    return result


@dataclass(frozen=True)
class CopilotSkillAdapter:
    """Validate and map an advisory skill to the Copilot root import layout.

    name is the unchanged skill identity. catalogue contains the complete
    catalogue relocation plan, before any Markdown or JSON is rendered.
    ValueError is raised for unsafe paths, metadata or unsupported resources.
    """

    name: str
    catalogue: dict

    def __post_init__(self):
        if not _name(self.name):
            raise ValueError("invalid Copilot skill identity")
        _paths(self.catalogue, emitted=True)
        _paths((_CATALOGUE + path for path in self.catalogue.values()), emitted=True)

    @property
    def spec(self):
        """Return the offline advisory target and allowed archive roots."""
        return AdapterSpec("copilot", "copilot-skills/1", None,
                           ("SKILL.md", "LICENSE.txt", "references", "scripts"), (("skill", "A"),))

    def manifest(self):
        """Return None because Copilot imports SKILL.md at the archive root."""
        return None

    def map_path(self, logical_path):
        """Project a common skill path, or raise ValueError for an unplanned path."""
        if logical_path == "LICENSE":
            return "LICENSE.txt"
        prefix = f"skills/{self.name}/"
        if not logical_path.startswith(prefix):
            raise ValueError("Copilot export requires files from the same skill")
        path = logical_path.removeprefix(prefix)
        if path.startswith(_CATALOGUE):
            original = path.removeprefix(_CATALOGUE)
            if original not in self.catalogue:
                raise ValueError(f"unplanned Copilot catalogue member: {original}")
            return _CATALOGUE + self.catalogue[original]
        return path

    def validate(self, members):
        """Validate root layout, resource closure and conservative JAI capacity.

        Args:
            members: Exact archive-relative paths and uncompressed bytes.
        Raises:
            ValueError: Unsafe layout, unresolvable links/indexes or exceeded limits.
        """
        _paths(members, emitted=True)
        if len(members) > MAX_MEMBERS:
            raise ValueError("Copilot member count exceeds 90")
        if sum(map(len, members.values())) > MAX_ARCHIVE_BYTES:
            raise ValueError("Copilot uncompressed content exceeds 50 MB")
        if "SKILL.md" not in members or not members.get("LICENSE.txt", b"").strip():
            raise ValueError("Copilot requires root SKILL.md and LICENSE.txt")
        body = _skill_body(members["SKILL.md"], self.name)
        if len(members["SKILL.md"].decode("utf-8")) > MAX_INSTRUCTION_CHARACTERS:
            raise ValueError("Copilot skill instructions exceed 20,000 characters")
        documents = {"SKILL.md": body}
        for path, data in members.items():
            # Directory depth excludes the filename: references/roles/example.md has depth two.
            if path.count("/") > MAX_DIRECTORY_DEPTH:
                raise ValueError(f"Copilot resource exceeds directory depth two: {path}")
            if len(data) > MAX_FILE_BYTES:
                raise ValueError(f"Copilot resource exceeds 25 MB: {path}")
            if path in {"SKILL.md", "LICENSE.txt"}:
                continue
            suffix = PurePosixPath(path).suffix
            if path.startswith("references/") and suffix in {".md", ".json", ".txt"}:
                if suffix == ".md":
                    documents[path] = data.decode("utf-8")
                elif suffix == ".json":
                    _json(data)
            elif not (path.startswith("scripts/") and suffix == ".py"):
                raise ValueError(f"unexpected Copilot skill resource: {path}")
        validate_references(documents, members, root_depth=0)
        catalogue = {path.removeprefix(_CATALOGUE): data for path, data in members.items()
                     if path.startswith(_CATALOGUE)}
        if set(catalogue) != set(self.catalogue.values()) or not {"index.json", "manifest.json"} <= catalogue.keys():
            raise ValueError("Copilot catalogue differs from its relocation plan")
        manifest = _json(catalogue.pop("manifest.json"))
        route._validate_manifest(manifest)
        if manifest["files"] != {name: {"bytes": len(raw), "sha256": ir._sha(raw)}
                                 for name, raw in catalogue.items()}:
            raise ValueError("Copilot catalogue member digest mismatch")
        route._validate_metadata(manifest, _json(catalogue["index.json"]))
