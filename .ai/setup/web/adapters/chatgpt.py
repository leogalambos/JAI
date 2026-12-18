# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Emit and validate portable Agent Plugins layouts for ChatGPT Work."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
import json
from pathlib import PurePosixPath
import re
from typing import ClassVar
from urllib.parse import urlsplit

import yaml

from packaging_archive import AdapterSpec


_PLUGIN_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
LITE_ICON_PATH = "assets/logo-mark.svg"
_LITE_DEVELOPER = "Leo Galambos"
_LITE_HOMEPAGE = "https://leogalambos.github.io/JAI/getting-started/chatgpt-lite/"
_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")
_TEXT_REFERENCES = {".json", ".md", ".txt"}
_MARKDOWN_LINK = re.compile(r"\[[^\]\n]+\]\([ \t]*(?:<([^>\n]+)>|([^\s)]+))")
_MARKDOWN_DEFINITION = re.compile(r"^ {0,3}\[[^\]\n]+\]:[ \t]*(?:<([^>\n]+)>|([^\s]+))", re.MULTILINE)
_RESOURCE_CODE = re.compile(r"`((?:references|scripts)/[^\s`]+)(?:[^\n`]*)`")


def _name(value):
    return isinstance(value, str) and len(value) <= 64 and _NAME.fullmatch(value) is not None


def _description(value, limit):
    return (
        isinstance(value, str)
        and 0 < len(value) <= limit
        and value == value.strip()
        and value.isprintable()
    )


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _json(raw):
    # UTF-8 is explicit because json.loads accepts other encodings for bytes.
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except RecursionError as exc:
        raise ValueError("JSON metadata exceeds parser nesting limit") from exc


def _skill_body(raw, name):
    marker, _, content = raw.decode("utf-8").partition("\n")
    frontmatter, separator, body = content.partition("\n---\n")
    if marker != "---" or not separator or not body.strip() or len(frontmatter) > 4096:
        raise ValueError(f"invalid SKILL.md front matter or empty body: {name}")
    try:
        document = yaml.compose(frontmatter, Loader=yaml.SafeLoader)
    except (yaml.YAMLError, RecursionError) as exc:
        raise ValueError(f"invalid SKILL.md front matter: {name}") from exc
    if not isinstance(document, yaml.MappingNode) or document.tag != "tag:yaml.org,2002:map":
        raise ValueError(f"invalid SKILL.md front matter: {name}")
    fields = {}
    for key, value in document.value:
        if (any(not isinstance(node, yaml.ScalarNode) or node.tag != "tag:yaml.org,2002:str"
                for node in (key, value)) or key.value in fields):
            raise ValueError(f"invalid or duplicate SKILL.md field: {name}")
        fields[key.value] = value.value
    if (set(fields) != {"name", "description"} or fields["name"] != name
            or not _description(fields["description"], 200)):
        raise ValueError(f"invalid SKILL.md name or description: {name}")
    return body


def _resolve_reference(parent, target, members):
    path = target.split("#", 1)[0]
    if path and f"{parent}/{path}" not in members:
        raise ValueError(f"missing or unsafe skill reference: {target}")


def _validate_markdown(text, parent, members):
    for form in (_MARKDOWN_LINK, _MARKDOWN_DEFINITION):
        for match in form.finditer(text):
            target = match[1] or match[2]
            parsed = urlsplit(target)
            if parsed.scheme in {"https", "http"} and parsed.hostname and parsed.username is None:
                continue
            _resolve_reference(parent, target, members)
    for match in _RESOURCE_CODE.finditer(text):
        _resolve_reference(parent, match[1], members)


def _validate_index(path, raw, members):
    index = _json(raw)
    if not isinstance(index, dict) or not index:
        raise ValueError(f"invalid reference index: {path}")
    parent = path.rsplit("/", 1)[0]
    for identifier, target in index.items():
        if (not _name(identifier) or not isinstance(target, str)
                or not target or f"{parent}/{target}" == path or f"{parent}/{target}" not in members):
            raise ValueError(f"invalid or missing indexed reference: {identifier}")


@dataclass(frozen=True)
class ChatGPTAdapter:
    """Map a ChatGPT Work plan to an Agent Plugins 1.0.0 ZIP.

    Args:
        name: Stable lowercase hyphenated plugin identifier, up to 64 characters.
        version: Three-component numeric release version.
        description: Printable plugin description, up to 1024 characters.
        lite: Use the production Lite reference layout with optional scripts.
    Raises:
        ValueError: Invalid provider metadata.
    """

    name: str
    version: str
    description: str
    lite: bool = False
    spec: ClassVar[AdapterSpec] = AdapterSpec(
        host="chatgpt",
        format="agent-plugins/1.0.0",
        manifest_path="plugin.json",
        roots=("skills", "LICENSE", "assets"),
        targets=(("work", "A"),),
        deferred_surfaces=("chat",),
    )

    def __post_init__(self):
        if (not _name(self.name) or not isinstance(self.version, str)
                or not _VERSION.fullmatch(self.version) or not _description(self.description, 1024)
                or type(self.lite) is not bool):
            raise ValueError("invalid Agent Plugins identity metadata")

    def map_path(self, logical_path: str) -> str:
        """Return the relative archive path for a logical Work layout path.

        Args:
            logical_path: Canonical relative path checked by the common builder.
        Returns:
            The identical path in the skills-only layout.
        """
        return logical_path

    def manifest(self) -> bytes:
        """Return stable UTF-8 bytes for the portable provider manifest."""
        value = {
            "$schema": _PLUGIN_SCHEMA,
            "name": self.name,
            "version": self.version,
            "description": self.description,
        }
        if self.lite:
            value.update({
                "author": {"name": _LITE_DEVELOPER},
                "homepage": _LITE_HOMEPAGE,
                "extensions": {"com.openai": {"interface": {
                    "developerName": _LITE_DEVELOPER,
                    "websiteURL": _LITE_HOMEPAGE,
                    "category": "Productivity",
                    "composerIcon": "./" + LITE_ICON_PATH,
                    "logo": "./" + LITE_ICON_PATH,
                }}},
            })
        return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")

    def validate(self, members: Mapping[str, bytes]) -> None:
        """Require the planned skills-only provider layout and resolve its references.

        References use Markdown links/link definitions, inline code starting
        with a reference or script path, or the optional reference index.

        Args:
            members: Canonical archive paths and their exact uncompressed bytes.
        Raises:
            ValueError: Invalid manifest, metadata, layout, UTF-8 or references.
        """
        if "plugin.json" not in members or _json(members["plugin.json"]) != _json(self.manifest()):
            raise ValueError("invalid Agent Plugins manifest")
        if "LICENSE" not in members or not members["LICENSE"].decode("utf-8").strip():
            raise ValueError("missing Agent Plugins license notice")
        branding = {LITE_ICON_PATH} if self.lite else set()
        if not branding <= members.keys():
            raise ValueError("missing JAI Lite logo referenced by the plugin manifest")

        skills, documents = {}, {}
        for path, data in members.items():
            if path in {"plugin.json", "LICENSE"} or path in branding:
                continue
            parts = path.split("/")
            if len(parts) < 3 or parts[0] != "skills" or not _name(parts[1]):
                raise ValueError(f"unexpected Agent Plugins member: {path}")
            skills.setdefault(parts[1], set()).add(self._validate_member(path, parts, data, members, documents))
        required = {"skill", "references"} if self.lite else {"skill", "references", "scripts"}
        if not skills or any(not required <= kinds for kinds in skills.values()):
            raise ValueError("each Work skill must include its required member types")
        if self.lite:
            from adapters.work_references import validate_references

            validate_references(documents, members)

    def _validate_member(self, path, parts, data, members, documents):
        name, kind = parts[1:3]
        if parts[2:] == ["SKILL.md"]:
            body = _skill_body(data, name)
            if self.lite:
                documents[path] = body
            else:
                _validate_markdown(body, f"skills/{name}", members)
            return "skill"
        suffix = PurePosixPath(path).suffix
        if len(parts) < 4 or (
            (kind != "references" or suffix not in _TEXT_REFERENCES)
            and (kind != "scripts" or suffix != ".py")
        ):
            raise ValueError(f"unexpected Work skill resource: {path}")
        text = data.decode("utf-8")
        if parts[2:] == ["references", "index.json"]:
            _validate_index(path, data, members)
        elif self.lite and suffix == ".json":
            _json(data)
        elif suffix == ".md":
            if self.lite:
                documents[path] = text
            else:
                _validate_markdown(text, path.rsplit("/", 1)[0], members)
        return kind


@dataclass(frozen=True)
class ChatGPTMCPAdapter(ChatGPTAdapter):
    """Emit the portable, unbound B-read plugin for one product version.

    The base constructor validates identity. The capabilities keyword argument
    supplies the exact canonical capability projection bytes for this build.
    """

    spec: ClassVar[AdapterSpec] = AdapterSpec(
        host="chatgpt",
        format="agent-plugins/1.0.0",
        manifest_path="plugin.json",
        roots=("skills", "LICENSE"),
        targets=(("work", "B-read"),),
        deferred_surfaces=("chat",),
    )
    skill_path: ClassVar[str] = "skills/jai-b-read"
    capability_path: ClassVar[str] = skill_path + "/references/capabilities.json"
    product_label: ClassVar[str] = "B-read"
    display_name: ClassVar[str] = "JAI with read-only access"
    interface_capabilities: ClassVar[tuple[str, ...]] = ("Read",)
    capabilities: bytes = field(kw_only=True)
    required_tools: tuple[str, ...] = field(init=False)

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, "required_tools", tuple(sorted(_json(self.capabilities)["operations"])))

    def manifest(self) -> bytes:
        """Return a portable provider manifest with the product's interface capabilities."""
        value = _json(super().manifest())
        value["extensions"] = {"com.openai": {"interface": {
            "displayName": self.display_name, "capabilities": list(self.interface_capabilities),
        }}}
        return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")

    def validate(self, members: Mapping[str, bytes]) -> None:
        """Validate the portable layout, capability reference and provider metadata.

        Args:
            members: Relative archive paths and exact UTF-8 bytes.
        Raises:
            ValueError: Unexpected files, invalid metadata or broken references.
        """
        skill = self.skill_path + "/SKILL.md"
        references = self._references()
        if members.keys() != {"plugin.json", "LICENSE", skill} | references.keys():
            raise ValueError(f"unexpected portable {self.product_label} package members")
        if members["plugin.json"] != self.manifest() or not members["LICENSE"].strip():
            raise ValueError(f"invalid portable {self.product_label} provider manifest or license")
        if any(members[path] != expected for path, expected in references.items()):
            raise ValueError(f"invalid {self.product_label} capability reference")
        _validate_markdown(_skill_body(members[skill], self.skill_path.rsplit("/", 1)[-1]), self.skill_path, members)

    def _references(self):
        return {self.capability_path: self.capabilities}


@dataclass(frozen=True)
class ChatGPTWorkflowAdapter(ChatGPTMCPAdapter):
    """Emit the unbound workflow plugin with its exact tools and operator binding template."""

    spec: ClassVar[AdapterSpec] = AdapterSpec(
        host="chatgpt",
        format="agent-plugins/1.0.0",
        manifest_path="plugin.json",
        roots=("skills", "LICENSE"),
        targets=(("work", "B0"),),
        deferred_surfaces=("chat",),
    )
    skill_path: ClassVar[str] = "skills/jai-persistent-workflow-management"
    capability_path: ClassVar[str] = skill_path + "/references/capabilities.json"
    binding_path: ClassVar[str] = skill_path + "/references/connection-binding.json"
    binding_template: bytes = field(kw_only=True)
    product_label: ClassVar[str] = "persistent workflow management"
    display_name: ClassVar[str] = "JAI Persistent Workflow Management"
    interface_capabilities: ClassVar[tuple[str, ...]] = ("Read", "Write")

    def _references(self):
        return super()._references() | {self.binding_path: self.binding_template}


@dataclass(frozen=True)
class ChatGPTGovernedAdapter(ChatGPTWorkflowAdapter):
    """Describe an unbound governed candidate with a separate binding contract."""

    spec: ClassVar[AdapterSpec] = replace(ChatGPTWorkflowAdapter.spec, targets=(("work", "B1"),))
    skill_path: ClassVar[str] = "skills/jai-governed-workflow-execution"
    capability_path: ClassVar[str] = skill_path + "/references/capabilities.json"
    binding_path: ClassVar[str] = skill_path + "/references/connection-binding.json"
    product_label: ClassVar[str] = "governed workflow execution"
    display_name: ClassVar[str] = "JAI Governed Workflow Execution"


@dataclass(frozen=True)
class ChatGPTGovernedPreviewAdapter(ChatGPTMCPAdapter):
    """Describe the offline governed archive with exact sources and no connected tools."""

    spec: ClassVar[AdapterSpec] = AdapterSpec(
        host="chatgpt",
        format="agent-plugins/1.0.0",
        manifest_path="plugin.json",
        roots=("skills", "LICENSE", "source"),
        targets=(("work", "B1"),),
        deferred_surfaces=("chat",),
    )
    skill_path: ClassVar[str] = "skills/jai-governed-workflow-execution-preview"
    capability_path: ClassVar[str] = skill_path + "/references/capabilities.json"
    source_members: Mapping[str, bytes] = field(kw_only=True)
    product_label: ClassVar[str] = "governed workflow execution preview"
    display_name: ClassVar[str] = "JAI Governed Workflow Execution Preview"
    interface_capabilities: ClassVar[tuple[str, ...]] = ()

    def _references(self):
        return super()._references() | dict(self.source_members)
