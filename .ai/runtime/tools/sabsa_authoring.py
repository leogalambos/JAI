# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Read a scoped SABSA authoring contract from an explicitly selected package."""

from contextlib import contextmanager
import json
import re
from pathlib import Path


_CELL_ID = re.compile(r"L[1-6]\.[1-6]")
_SECTION = re.compile(r"^## (\d+)\. .+$", re.MULTILINE)
_JSON_BLOCK = re.compile(r"^```json[ \t]*\n(.*?)^[ \t]*```[ \t]*$", re.MULTILINE | re.DOTALL)
_NORMATIVE_SECTIONS = {
    1: "assignment",
    2: "inputs",
    3: "deliverables",
    4: "record_schema",
    6: "review",
    7: "method_discovery",
}
CELL_CONTRACT_SECTIONS = ("templates", "engagement", "common_schema", *_NORMATIVE_SECTIONS.values())
_CELL_METADATA = (
    "title", "primary_deliverable", "scope_discriminator",
    "items", "deliverable_types", "candidate_method_source_ids",
)


def _package_file(root, relative):
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise ValueError("Contract assets require a relative package path")
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        raise ValueError("Contract asset is unavailable within the selected package")
    return candidate


def _cell_sections(chapter):
    parts = _SECTION.split(chapter)
    sections = {}
    for number, body in zip(parts[1::2], parts[2::2]):
        key = _NORMATIVE_SECTIONS.get(int(number))
        if key is None:
            continue
        if key in sections or not body.strip():
            raise ValueError("Authoring chapter contains a repeated or empty normative section")
        sections[key] = body.strip()
    if sections.keys() != set(_NORMATIVE_SECTIONS.values()):
        raise ValueError("Authoring chapter is missing a normative section")
    return sections


@contextmanager
def _package_errors():
    try:
        yield
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Authoring contract index is missing the selected cell or required metadata") from exc
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Authoring contract assets must be readable UTF-8 in the declared format") from exc


def _read_index(manifest):
    index = json.loads(manifest.read_text(encoding="utf-8"))
    if index["index_kind"] != "generic_assignment_templates":
        raise ValueError("Expected a generic assignment template index")
    version = index["standard_version"]
    if not isinstance(version, str) or not version.strip():
        raise ValueError("Authoring contract requires a declared version")
    return index


def _read_shared_sections(root, index, selected):
    shared = {}
    if "engagement" in selected:
        guidance = _package_file(root, index["engagement_contract"]).read_text(encoding="utf-8")
        if not guidance.strip():
            raise ValueError("Authoring contract requires engagement guidance")
        shared["engagement"] = guidance
    if "common_schema" in selected:
        schema = json.loads(_package_file(root, index["common_schema"]).read_text(encoding="utf-8"))
        if not isinstance(schema, dict) or not schema:
            raise ValueError("Authoring contract requires a common schema")
        shared["common_schema"] = schema
    return shared


def _read_cell(root, index, cell_id, selected, shared):
    cell = index["cells"][cell_id]
    chapter = _package_file(root, cell["path"]).read_text(encoding="utf-8")
    if chapter.partition("\n")[0] != f"# {cell['title']}" or not cell["title"].startswith(cell_id + " "):
        raise ValueError("Authoring chapter title does not match the selected coordinate")
    parts = _cell_sections(chapter)
    if "templates" in selected:
        parts["templates"] = {key: cell[key] for key in _CELL_METADATA}
    return {
        "version": index["standard_version"],
        "cell_id": cell_id,
        **shared,
        **{key: value for key, value in parts.items() if key in selected},
    }


def load_cell(manifest: Path, cell_id: str, *, sections: tuple[str, ...] | list[str] | None = None) -> dict:
    """Read the project-independent guidance and schema for one SABSA matrix cell.

    Args:
        manifest: Explicitly selected package index. Referenced assets must be
            regular files within the directory containing the index.
        cell_id: Matrix coordinate of the form L1.1 through L6.6.
        sections: Optional names from CELL_CONTRACT_SECTIONS to include.

    Returns:
        A JSON-serialisable contract containing the declared version and
        coordinate with the requested sections. It excludes the optional
        worked example section and other cells. Candidate routes carry no
        scheduling or approval authority.

    Raises:
        ValueError: The coordinate or package structure is invalid or a
            required asset cannot be read as UTF-8.
    """
    if not _CELL_ID.fullmatch(cell_id):
        raise ValueError("Expected a SABSA matrix coordinate from L1.1 through L6.6")
    selected = set(CELL_CONTRACT_SECTIONS if sections is None else sections)
    if not selected or selected - set(CELL_CONTRACT_SECTIONS):
        raise ValueError("Unknown or empty authoring contract section selection")
    with _package_errors():
        manifest = manifest.resolve()
        index = _read_index(manifest)
        shared = _read_shared_sections(manifest.parent, index, selected)
        return _read_cell(manifest.parent, index, cell_id, selected, shared)


def compile_contract(manifest: Path) -> dict:
    """Project the 36 normative SABSA matrix cells into a Layered contract.

    Args:
        manifest: Explicitly selected package index with all 36 cells.

    Returns:
        A generic authoring-contract/1 object keyed by Layered coordinates,
        with a bounded discovery summary and a scoped authoring body per cell.
        Keep this result within the source package's confidentiality scope.

    Raises:
        ValueError: The package is incomplete or a selected asset is invalid.
    """
    questions = ("what", "why", "how", "who", "where", "when")
    coordinates = {f"L{layer}.{number}": f"L{layer}.{question}"
                   for layer in range(1, 7) for number, question in enumerate(questions, 1)}
    selected = set(CELL_CONTRACT_SECTIONS)
    with _package_errors():
        manifest = manifest.resolve()
        index = _read_index(manifest)
        if set(index["cells"]) != set(coordinates):
            raise ValueError("Compiling a Layered authoring contract requires exactly 36 SABSA cells")
        shared = _read_shared_sections(manifest.parent, index, selected)
        cells = {}
        for cell_id, coordinate in coordinates.items():
            cell = _read_cell(manifest.parent, index, cell_id, selected, shared)
            metadata = cell["templates"]
            cell["summary"] = "\n".join(metadata[key] for key in _CELL_METADATA[:3])[:512]
            cells[coordinate] = cell
        return {"protocol": "jai.authoring-contract/1", "version": index["standard_version"], "cells": cells}


def validate_record(contract: dict, record: dict) -> None:
    """Check an actual cell record envelope against its selected local schemas.

    Args:
        contract: A cell contract returned by :func:`load_cell`.
        record: Parsed JSON for an actual cell's record envelope.

    Raises:
        ValueError: The envelope does not satisfy the cell schema, the cell
            coordinate differs, or the selected schemas cannot be resolved.

    This structural check uses an offline reference registry. It does not
    establish actual input provenance, cross-cell graph closure or approval.
    """
    from jsonschema import Draft202012Validator, FormatChecker
    from jsonschema.exceptions import SchemaError, ValidationError
    from referencing import Registry
    from referencing.exceptions import Unresolvable
    from referencing.jsonschema import DRAFT202012

    if not isinstance(record, dict) or record.get("cell_id") != contract["cell_id"]:
        raise ValueError("Actual record envelope must identify the selected cell")
    blocks = _JSON_BLOCK.findall(contract["record_schema"])
    if len(blocks) != 1:
        raise ValueError("Cell schema section must contain one JSON code block")
    try:
        schema = json.loads(blocks[0])
    except json.JSONDecodeError as exc:
        raise ValueError("Cell schema block must contain valid JSON") from exc
    common = contract["common_schema"]
    common_id = common.get("$id")
    if not isinstance(common_id, str) or not common_id:
        raise ValueError("Shared authoring schema must have an identifier")
    try:
        Draft202012Validator.check_schema(common)
        Draft202012Validator.check_schema(schema)
        registry = Registry().with_resource(common_id, DRAFT202012.create_resource(common))
        validator = Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
        validator.validate(record)
    except (SchemaError, Unresolvable) as exc:
        raise ValueError("Authoring schemas must be valid and resolve within the selected package") from exc
    except ValidationError as exc:
        raise ValueError(f"Actual record violates the cell schema at {exc.json_path} ({exc.validator})") from exc
