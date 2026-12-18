#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Portable, bounded shortlist and selected-reference reader."""

from __future__ import annotations

import argparse
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import unicodedata

import ir
from role_context_contract import alias_key

INDEX = "jai-web-route-index/1"
MANIFEST = "jai-web-route-manifest/1"
RESULT = "jai-web-route-result/1"
MAX_CANDIDATES = 5
MAX_QUERY = 512
DEFAULT_BYTES = 48 * 1024
MAX_BYTES = 128 * 1024
_METADATA_BYTES = 8 * 1024 * 1024
_MERGED_BYTES = 256 * 1024
_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,127}")
_TERM = re.compile(r"[^\W_]+", re.UNICODE)
_SECTION = re.compile(r"[a-z0-9][a-z0-9-]*(?:/[a-z0-9][a-z0-9-]*){0,15}")
_KINDS = ("role", "skill", "workflow")
_STOP = frozenset("a an and as at for from in is of on or the to using with".split())
_DIMENSIONS = frozenset({"activity", "method", "product", "provider", "responsibility", "task"})


class RouteError(ValueError):
    """Report a bounded portable routing failure and its stable reason code."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _check_path(value):
    try:
        return ir._path(value)
    except ValueError as error:
        raise RouteError("INVALID_MANIFEST", "Unsafe packaged resource path.") from error


def _validate_paths(files):
    ir._paths(files)
    prefixes = {}
    for path in files:
        for parent in PurePosixPath(path).parents:
            if parent == PurePosixPath("."):
                break
            name = parent.as_posix()
            key = unicodedata.normalize("NFC", name).casefold()
            if prefixes.setdefault(key, name) != name or name in files:
                raise ValueError("colliding packaged directory")
    if any(unicodedata.normalize("NFC", name).casefold() in prefixes for name in files):
        raise ValueError("colliding packaged file")


def _read(root, name, maximum):
    """Read one bounded regular file without following package-relative symlinks."""
    _check_path(name)
    return _read_checked(root, name, maximum)


def _read_checked(root, name, maximum):
    """Open bounded regular bytes for a relative path already checked by the caller."""
    if os.open not in os.supports_dir_fd or not hasattr(os, "O_NOFOLLOW"):
        raise RouteError("UNSUPPORTED_CAPABILITY", "Secure local file access is unavailable.")
    current = None
    try:
        current = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        parts = PurePosixPath(name).parts
        for part in parts[:-1]:
            following = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=current)
            os.close(current)
            current = following
        descriptor = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=current)
        with os.fdopen(descriptor, "rb") as file:
            info = os.fstat(file.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise RouteError("CONTENT_UNAVAILABLE", "The selected member is not a regular file.")
            if info.st_size > maximum:
                raise RouteError("CONTEXT_OVERFLOW", "The packaged member exceeds the read limit.")
            raw = file.read(maximum + 1)
            if len(raw) > maximum:
                raise RouteError("CONTEXT_OVERFLOW", "The packaged member exceeds the read limit.")
            return raw
    except OSError as error:
        raise RouteError("CONTENT_UNAVAILABLE", "The selected packaged member cannot be opened safely.") from error
    finally:
        if current is not None:
            os.close(current)


def _identity(identifier):
    if not isinstance(identifier, str) or not _ID.fullmatch(identifier):
        raise RouteError("INVALID_ID", "Use an exact canonical identifier.")
    return identifier


def _query(value):
    try:
        if not isinstance(value, str) or not 1 <= len(value.encode("utf-8")) <= MAX_QUERY:
            raise RouteError("INVALID_QUERY", f"Use 1–{MAX_QUERY} UTF-8 bytes for the query.")
    except UnicodeError as error:
        raise RouteError("INVALID_QUERY", "The query must be valid UTF-8.") from error
    normalized = alias_key(value)
    if (len(normalized.encode("utf-8")) > MAX_QUERY or any(unicodedata.category(c).startswith("C") for c in value)
            or any(token in normalized for token in ("`", "$(", "${", "://", "../", "\\", "|", "<", ">"))):
        raise RouteError("INVALID_QUERY", "Use plain deliverable, role or workflow keywords.")
    return normalized


def _tokens(text):
    synonyms = {"architecture": "architect", "architectural": "architect"}
    return {synonyms.get(word, word) for word in _TERM.findall(alias_key(text))} - _STOP


def _rank(query, terms, row):
    labels = (("id", row["id"]), ("name", row["name"]), *(("alias", x) for x in row["aliases"]))
    exact = [field for field, text in labels if alias_key(text) == query]
    if exact:
        return 10000, exact
    factors = {"id": 8, "name": 8, "alias": 9, "deliverable": 13, "category": 3}
    matches = {}
    for field, text in (*labels, *(("deliverable", d) for d in row["deliverables"]), ("category", row["category_label"])):
        words = _tokens(text)
        common = terms & words
        if not common:
            continue
        score = factors[field] * len(common) + (10 * len(common) ** 2 // max(1, len(words)))
        matches[field] = max(score, matches.get(field, 0))
    title = _tokens(row["name"])
    if len(title) >= 2 and title <= terms:
        matches["name"] += 30
    return sum(matches.values()), sorted(matches)


def _json(raw):
    try:
        return ir._decode(raw)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise RouteError("INVALID_MANIFEST", "Malformed packaged JSON.") from error


def _validate_manifest(manifest):
    try:
        ir._keys(manifest, "schema_version source_sha256 ir_sha256 policy_sha256 files")
        if manifest["schema_version"] != MANIFEST or not isinstance(manifest["files"], dict):
            raise ValueError("unsupported route manifest")
        for field in ("source_sha256", "ir_sha256", "policy_sha256"):
            ir._digest(manifest[field])
        _validate_paths(manifest["files"])
        if "index.json" not in manifest["files"] or "manifest.json" in manifest["files"]:
            raise ValueError("invalid index/manifest entries")
        for row in manifest["files"].values():
            ir._keys(row, "sha256 bytes")
            ir._digest(row["sha256"])
            if type(row["bytes"]) is not int or row["bytes"] < 0:
                raise ValueError("invalid member size")
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise RouteError("INVALID_MANIFEST", "Invalid package manifest or allowlist.") from error


def _paths_in(files, *paths):
    if any(_check_path(path) not in files for path in paths):
        raise ValueError("unlisted reference")


def _validate_span(files, path, span):
    size = files[path]["bytes"]
    if not (isinstance(span, list) and len(span) == 2 and all(type(value) is int for value in span)
            and 0 <= span[0] < span[1] <= size <= _MERGED_BYTES):
        raise ValueError("invalid consolidated member section")


def _validate_step_sections(files, step):
    sections = step["sections"]
    ir._keys(sections, "base variants")
    path = step["reference"]
    if (sections["variants"].keys() != step["variants"].keys()
            or any(reference != path for reference in step["variants"].values())):
        raise ValueError("consolidated variant coverage mismatch")
    spans = [sections["base"], *sections["variants"].values()]
    for span in spans:
        _validate_span(files, path, span)
    if (spans[0][0] != 0 or sorted(spans) != spans or spans[-1][1] != files[path]["bytes"]
            or any(left[1] != right[0] for left, right in zip(spans, spans[1:]))):
        raise ValueError("consolidated step sections must cover the member in order")


def _validate_metadata(manifest, index):
    try:
        keys = "schema_version source_sha256 ir_sha256 profiles categories entries commands guards"
        if "module" in index:
            _identity(index["module"])
            keys += " module"
        ir._keys(index, keys)
        if index["schema_version"] != INDEX:
            raise ValueError("unsupported route index")
        for field in ("source_sha256", "ir_sha256"):
            if manifest[field] != index[field]:
                raise ValueError("index provenance mismatch")
        if set(index["entries"]) != set(_KINDS):
            raise ValueError("invalid route namespaces")
        files = manifest["files"]
        for row in index["categories"].values():
            _paths_in(files, row["navigation"])
        for row in index["guards"].values():
            _paths_in(files, row["path"])
        for kind, entries in index["entries"].items():
            for identifier, row in entries.items():
                _identity(identifier)
                if row["id"] != identifier or row["kind"] != kind:
                    raise ValueError("typed identity mismatch")
                _paths_in(files, row["reference"], row["navigation"], *row["guards"])
                if "module" in index and kind == "skill":
                    _validate_span(files, row["reference"], row["section"])
                if "module" in index and kind == "role" and row["module_role"] not in {
                    "primary", "workflow-dependency",
                }:
                    raise ValueError("invalid role scope in modular index")
                for field in ("name", "category_label"):
                    if not isinstance(row[field], str):
                        raise ValueError("invalid label")
                for field in ("aliases", "deliverables", "categories"):
                    if not isinstance(row[field], list) or not all(isinstance(value, str) for value in row[field]):
                        raise ValueError("invalid index terms")
                for part in row.get("knowledge", []):
                    _paths_in(files, *part["files"])
                for number, step in enumerate(row.get("steps", []), 1):
                    if step["step"] != number:
                        raise ValueError("steps out of order")
                    _paths_in(files, step["reference"], step["constraints"], *step["guards"], *step["variants"].values())
                    if step["variants"].keys() != step["variant_targets"].keys():
                        raise ValueError("variant target coverage mismatch")
                    if "module" in index and step["variants"]:
                        _validate_step_sections(files, step)
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise RouteError("INVALID_MANIFEST", "Invalid index, provenance, or allowlist.") from error


def _variant_status(status, endpoints, roles):
    if status != "DRAFT_ONLY":
        return status
    producer = endpoints.get("producer_role")
    if producer is None:
        return status
    if producer["kind"] == "role":
        return roles[producer["id"]]["status"]
    return {
        "agent": "HANDOFF_REQUIRED",
        "dynamic-specialist": "OWNER_SELECTION_REQUIRED",
        "external-human": "HANDOFF_REQUIRED",
        "engagement-binding": "HANDOFF_REQUIRED",
    }[producer["kind"]]


class Catalogue:
    """Load a pinned package index and serve only typed, selected references."""

    def __init__(self, root, manifest_sha256):
        """Open an installed package root using an independently known digest.

        Args:
            root: Trusted local package directory supplied by a wrapper.
            manifest_sha256: Expected exact SHA-256 from the installed build.
        Raises:
            RouteError: Malformed digests, metadata or unavailable package content.
        """
        try:
            ir._digest(manifest_sha256)
        except ValueError as error:
            raise RouteError("INVALID_MANIFEST", "A pinned package manifest digest is required.") from error
        self.root = Path(root)
        self.manifest_sha256 = manifest_sha256
        self.reads = []
        raw = self._fetch("manifest.json", _METADATA_BYTES, manifest_sha256)
        self.manifest = _json(raw)
        _validate_manifest(self.manifest)
        self.index = _json(self._member("index.json", _METADATA_BYTES))
        _validate_metadata(self.manifest, self.index)

    def _fetch(self, path, maximum, digest):
        raw = _read(self.root, path, maximum)
        if ir._sha(raw) != digest:
            raise RouteError("STALE_DIGEST", "The packaged member does not match the pinned digest.")
        self.reads.append((path, len(raw)))
        return raw

    def _member(self, path, maximum):
        record = self.manifest["files"].get(path)
        if record is None:
            raise RouteError("CONTENT_UNAVAILABLE", "The selected member is absent from the allowlist.")
        if record["bytes"] > maximum:
            raise RouteError("CONTEXT_OVERFLOW", "The declared member exceeds the read limit.")
        try:
            raw = self._fetch(path, record["bytes"], record["sha256"])
        except RouteError as error:
            if error.code == "CONTEXT_OVERFLOW":
                raise RouteError("STALE_DIGEST", "The packaged member exceeds its pinned size.") from error
            raise
        if len(raw) != record["bytes"]:
            raise RouteError("STALE_DIGEST", "The packaged member does not match its pinned size.")
        return raw

    def _profile(self, profile, opt_in):
        if not isinstance(profile, str) or profile not in self.index["profiles"]:
            raise RouteError("UNSUPPORTED_CAPABILITY", "This profile is not present in the design matrix.")
        if profile == "C" and opt_in is not True:
            raise RouteError("UNSUPPORTED_CAPABILITY", "C requires explicit draft opt-in.")

    def _result(self, status, profile, result, next_action):
        return {
            "schema_version": RESULT, "status": status, "requested_profile": profile,
            "effective_profile": None, "qualification": "UNQUALIFIED/PREVIEW",
            "source_sha256": self.index["source_sha256"], "ir_sha256": self.index["ir_sha256"],
            "manifest_sha256": self.manifest_sha256, "next_action": next_action, "result": result,
        }

    def _entry(self, kind, identifier):
        if not isinstance(kind, str) or kind not in _KINDS:
            raise RouteError("INVALID_ID", "Use an exact role, skill or workflow identity.")
        return self.index["entries"][kind].get(_identity(identifier))

    def _outside_scope(self, message):
        if "module" in self.index:
            return RouteError("OUT_OF_SCOPE", "Consult the JAI Lite Modular catalogue or hand off to native JAI.")
        return RouteError("INVALID_ID", message)

    def shortlist(self, query, *, kind="role", profile="A", category=None, limit=MAX_CANDIDATES,
                  role_override=None, opt_in=False):
        """Return at most five reproducible advisory candidates from index data.

        Args:
            query: Plain bounded UTF-8 deliverable or identity keywords.
            kind: Role, skill or workflow namespace.
            profile: Requested design profile.
            category: Optional exact category ID.
            limit: Positive maximum candidate count, at most five.
            role_override: Optional exact role slug, still subject to bounds.
            opt_in: Explicit draft opt-in for C.
        Returns:
            Structured, unqualified candidates with factors, guard and next action.
        Raises:
            RouteError: Invalid query, identity, limit or profile.
        """
        self._profile(profile, opt_in)
        if not isinstance(kind, str) or kind not in _KINDS or type(limit) is not int or not 1 <= limit <= MAX_CANDIDATES:
            raise RouteError("INVALID_QUERY", "Select a known kind and a limit from one to five.")
        if category is not None and _identity(category) not in self.index["categories"]:
            raise self._outside_scope("Unknown exact category.")
        normalized = _query(query)
        terms = _tokens(normalized)
        entries = self.index["entries"][kind]
        if role_override is not None:
            if kind != "role":
                raise RouteError("INVALID_ID", "Overrides must select a role.")
            role = self._entry(kind, role_override)
            if role is None or (category and category not in role["categories"]):
                raise self._outside_scope("Unknown role override in the requested category.")
            ranked = [(10000, role_override, ["explicit-role-override"])]
        else:
            ranked = []
            for identifier, row in entries.items():
                if category and category not in row["categories"]:
                    continue
                score, factors = _rank(normalized, terms, row)
                if score:
                    ranked.append((score, identifier, factors))
            ranked.sort(key=lambda slot: (-slot[0], slot[1]))
        if ranked and ranked[0][0] == 10000:
            ranked = [item for item in ranked if item[0] == 10000]
        if not ranked:
            if "module" in self.index:
                return self._result("OUT_OF_SCOPE", profile, {"candidates": []},
                                    "Refine the request or consult the JAI Lite Modular catalogue for a handoff.")
            return self._result("UNKNOWN", profile, {"candidates": []}, "Refine the requested deliverable or select an exact ID.")
        ambiguous = len(ranked) > 1 and ranked[0][0] == ranked[1][0]
        candidates = [
            {**{field: entries[identifier][field] for field in (
                "id", "kind", "name", "tier", "guard", "status", "navigation", "categories")},
             "score": score, "matched": factors}
            for score, identifier, factors in ranked[:limit]
        ]
        if "module" in self.index and kind == "role":
            for candidate in candidates:
                candidate["module_role"] = entries[candidate["id"]]["module_role"]
        status = "AMBIGUOUS_ROLE" if ambiguous and kind == "role" else "AMBIGUOUS" if ambiguous else "CANDIDATES"
        next_action = "Compare scope and activation before selecting. Send guarded work to its named gate."
        return self._result(status, profile, {"ambiguous": ambiguous, "candidates": candidates}, next_action)

    def command(self, identifier, *, profile="A", surface="work", opt_in=False):
        """Report a canonical command's projected design support without invoking it.

        Args:
            identifier: Exact canonical command ID.
            profile: Requested design profile.
            surface: Declared surface ID from the packaged command matrix.
            opt_in: Explicit draft opt-in for C.
        Returns:
            A preview of the command support state or an explicit unavailable result.
        Raises:
            RouteError: Invalid identity, profile or surface.
        """
        self._profile(profile, opt_in)
        _identity(identifier)
        _identity(surface)
        commands = self.index["commands"].get(surface)
        if commands is None or identifier not in commands:
            raise RouteError("INVALID_ID", "Unknown command or surface identity.")
        decision = commands[identifier][profile]
        status = {
            "unavailable": "UNSUPPORTED_CAPABILITY", "deferred": "DEFERRED",
            "draft-only": "DRAFT_ONLY", "supported": "PREVIEW_ONLY",
        }[decision["support"]]
        return self._result(status, profile, {"id": identifier, "surface": surface, "design": decision},
                            "Use the declared command scope with the host's independent assurance decision.")

    def _step(self, row, step, variant):
        if type(step) is not int or not 1 <= step <= len(row["steps"]):
            raise RouteError("INVALID_ID", "Use an existing ordered workflow step number.")
        selected = row["steps"][step - 1]
        paths = [selected["reference"], selected["constraints"], *selected["guards"]]
        if variant is not None:
            if not isinstance(variant, str) or variant not in selected["variants"]:
                raise RouteError("INVALID_ID", "Use an exact variant defined for this step.")
            paths.append(selected["variants"][variant])
        return paths, selected

    def _knowledge(self, row, scope, sections):
        if scope is None:
            scope = {}
        if (not isinstance(scope, dict) or set(scope) - _DIMENSIONS
                or any(not isinstance(value, str) or not _SECTION.fullmatch(value) for value in scope.values())):
            raise RouteError("INVALID_ID", "Use canonical scope dimension values.")
        if sections is None:
            sections = ()
        if (not isinstance(sections, (list, tuple)) or len(sections) > MAX_CANDIDATES
                or any(not isinstance(value, str) or not _SECTION.fullmatch(value) for value in sections)
                or len(set(sections)) != len(sections)):
            raise RouteError("INVALID_ID", "Select distinct, exact knowledge section IDs.")
        known = {part["id"]: part for part in row.get("knowledge", [])}
        for section in sections:
            if section not in known:
                raise RouteError("INVALID_ID", "Unknown knowledge section for the selected role.")
            if not all(scope.get(key) in values for key, values in known[section]["scope"].items()):
                raise RouteError("UNSUPPORTED_CAPABILITY", "The selected knowledge scope is not established.")
        selected = []
        for part in known.values():
            if not all(scope.get(key) in values for key, values in part["scope"].items()):
                continue
            if part["delivery"] == "required" or part["id"] in sections:
                selected.append(part)
        return selected

    def context(self, kind, identifier, *, profile="A", step=None, variant=None, scope=None, sections=None,
                limit_bytes=DEFAULT_BYTES, references_available=True, script_available=True, opt_in=False):
        """Read only the selected typed projection under a total response-byte limit.

        Args:
            kind, identifier: Exact role, skill or workflow identity.
            profile: Requested design profile, never upgraded by the reader.
            step, variant: Optional exact workflow step and branch.
            scope, sections: Exact local scope facts and optional section IDs.
            limit_bytes: Maximum UTF-8 bytes of the complete JSON response.
            references_available, script_available: Observed availability flags
                that can only disable the corresponding portable behavior.
            opt_in: Explicit draft opt-in for C.
        Returns:
            Preview context, typed handoff or guard status, source witnesses and
            verified text including the effective advisory producer of a selected
            workflow variant. Consolidated members include their pinned whole-member
            digest and the content digest of only the returned sections.
        Raises:
            RouteError: Invalid selection, unsafe or unavailable content, stale
                digest, unsupported capability, or context overflow.
        """
        self._profile(profile, opt_in)
        row = self._entry(kind, identifier)
        if row is None:
            raise self._outside_scope("Unknown exact canonical identity.")
        if script_available is not True:
            raise RouteError("UNSUPPORTED_CAPABILITY", "Script unavailable; use the Markdown indexes.")
        if references_available is not True:
            raise RouteError("CONTENT_UNAVAILABLE", "Selected references are unavailable.")
        if type(limit_bytes) is not int or not 1 <= limit_bytes <= MAX_BYTES:
            raise RouteError("INVALID_QUERY", "The response byte limit is outside the supported range.")
        status, target, variant_targets, guard, knowledge = row["status"], None, None, row["guard"], []
        spans = {}
        next_action = "Keep the work in the selected scope and follow the named guard or operator handoff."
        if step is not None or variant is not None:
            if kind != "workflow":
                raise RouteError("INVALID_ID", "Steps and variants select a workflow only.")
            paths, selected = self._step(row, step, variant)
            status, target, guard = selected["status"], selected["target"], selected["guard"]
            if variant is not None:
                variant_targets = selected["variant_targets"][variant]
                status = _variant_status(status, variant_targets, self.index["entries"]["role"])
            if variant is None and selected["variants"]:
                next_action = "Choose the applicable canonical variant explicitly before continuing."
            if "module" in self.index and "sections" in selected:
                sections_in_step = selected["sections"]
                spans[selected["reference"]] = [sections_in_step["base"]]
                if variant is not None:
                    spans[selected["reference"]].append(sections_in_step["variants"][variant])
        else:
            paths = [row["reference"], *row["guards"]]
            if "module" in self.index and "section" in row:
                spans[row["reference"]] = [row["section"]]
        producer = variant_targets.get("producer_role") if variant_targets is not None else target
        target_role = row if kind == "role" else (
            self._entry("role", producer["id"]) if producer and producer["kind"] == "role" else None
        )
        if target_role is not None and status == "DRAFT_ONLY":
            if kind == "workflow":
                paths.append(target_role["reference"])
            knowledge = self._knowledge(target_role, scope, sections)
            for part in knowledge:
                paths.extend(part["files"])
        elif scope or sections:
            raise RouteError("UNSUPPORTED_CAPABILITY", "Optional knowledge is unavailable for this selection.")
        files = []
        paths = list(dict.fromkeys(paths))
        if any(path not in self.manifest["files"] for path in paths):
            raise RouteError("CONTENT_UNAVAILABLE", "The selected context has a missing packaged member.")
        sizes = {path: sum(end - start for start, end in spans[path]) if path in spans
                 else self.manifest["files"][path]["bytes"] for path in paths}
        if sum(sizes.values()) > limit_bytes:
            raise RouteError("CONTEXT_OVERFLOW", "Required context exceeds the limit; continue with a narrower selection.")
        for path in paths:
            raw = self._member(path, _MERGED_BYTES if path in spans else limit_bytes)
            member_digest = self.manifest["files"][path]["sha256"]
            if path in spans:
                raw = b"".join(raw[start:end] for start, end in spans[path])
            try:
                content = raw.decode("utf-8")
            except UnicodeError as error:
                raise RouteError("CONTENT_UNAVAILABLE", "Selected content is not valid UTF-8.") from error
            file = {"path": path, "sha256": member_digest, "content": content}
            if path in spans:
                file.update(sha256=ir._sha(raw), member_sha256=member_digest)
            files.append(file)
        result = self._result(status, profile, {
            "id": identifier, "kind": kind, "step": step, "variant": variant, "target": target,
            "variant_targets": variant_targets, "guard": guard,
            "canonical": row["canonical"], "files": files, "scope": scope or {}, "sections": list(sections or ()),
            "knowledge": [{"id": part["id"], "files": part["files"], "scope": part["scope"],
                           "delivery": part["delivery"], "canonical": part["canonical"]} for part in knowledge],
            "guards": {key: value for key, value in self.index["guards"].items() if value["path"] in paths},
            "content_bytes": sum(len(row["content"].encode("utf-8")) for row in files),
        }, next_action)
        if "module_role" in row:
            result["result"]["module_role"] = row["module_role"]
        if len(ir.encode(result)) > limit_bytes:
            raise RouteError("CONTEXT_OVERFLOW", "Required context exceeds the limit; continue with a narrower selection.")
        return result


def main(argv=None, *, root=None):
    """Run the standalone reader from its installed location.

    Args:
        argv: Optional command-line argument list.
        root: Trusted catalogue directory supplied by a packaging wrapper.
            Defaults to the standalone reader's directory.
    Returns:
        Zero for a structured result and two for a typed error.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--profile", default="A")
    parser.add_argument("--opt-in", action="store_true")
    commands = parser.add_subparsers(dest="action", required=True)
    route = commands.add_parser("shortlist")
    route.add_argument("query")
    route.add_argument("--kind", choices=_KINDS, default="role")
    route.add_argument("--category")
    route.add_argument("--limit", type=int, default=MAX_CANDIDATES)
    route.add_argument("--role")
    read = commands.add_parser("context")
    read.add_argument("kind", choices=_KINDS)
    read.add_argument("id")
    read.add_argument("--step", type=int)
    read.add_argument("--variant")
    read.add_argument("--scope", action="append", default=[], metavar="DIMENSION=VALUE")
    read.add_argument("--section", action="append", default=[])
    read.add_argument("--limit-bytes", type=int, default=DEFAULT_BYTES)
    read.add_argument("--references-unavailable", action="store_true")
    read.add_argument("--script-unavailable", action="store_true")
    command = commands.add_parser("command")
    command.add_argument("id")
    command.add_argument("--surface", default="work")
    args = parser.parse_args(argv)
    try:
        catalogue = Catalogue(Path(__file__).absolute().parent if root is None else root, args.manifest_sha256)
        if args.action == "shortlist":
            result = catalogue.shortlist(args.query, kind=args.kind, profile=args.profile, category=args.category,
                                         limit=args.limit, role_override=args.role, opt_in=args.opt_in)
        elif args.action == "context":
            scope = {}
            for dimension in args.scope:
                key, sep, value = dimension.partition("=")
                if not sep or key in scope:
                    raise RouteError("INVALID_ID", "Supply each scope dimension once.")
                scope[key] = value
            result = catalogue.context(args.kind, args.id, step=args.step, variant=args.variant,
                                       profile=args.profile, opt_in=args.opt_in,
                                       scope=scope, sections=args.section, limit_bytes=args.limit_bytes,
                                       references_available=not args.references_unavailable,
                                       script_available=not args.script_unavailable)
        else:
            result = catalogue.command(args.id, profile=args.profile, surface=args.surface, opt_in=args.opt_in)
        sys.stdout.buffer.write(ir.encode(result))
        return 0
    except RouteError as error:
        sys.stdout.buffer.write(ir.encode({"schema_version": RESULT, "status": error.code, "message": str(error)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
