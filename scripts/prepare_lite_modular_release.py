#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Assemble and verify the flat GitHub asset set from verified modular exports."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

if __package__:
    from .prepare_lite_release import _REVISION, _SHA256, _asset, _json_bytes, _write_release_metadata
    from .render_lite_modular_catalogue import render_catalogue
else:
    from prepare_lite_release import _REVISION, _SHA256, _asset, _json_bytes, _write_release_metadata
    from render_lite_modular_catalogue import render_catalogue


_PREFIX = "jai-lite-modular-"
_RELEASE = re.compile(r"[0-9]{2}\.(?:0[1-9]|1[0-2])\.[0-9]+")
_MODULE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_FORMATS = {
    "chatgpt-work": ("", "chatgpt", "work", "agent-plugins/1.0.0"),
    "standalone-skill": ("-skill", "agent-skills", "standalone", "agent-skills/1"),
}


def _regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected regular release asset: {path.name}")
    return path


def _read(path):
    return json.loads(_regular(path).read_bytes())


def _asset_set(directory):
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("the release directory must be a real directory")
    return {path.name for path in directory.iterdir()}


def _source(catalogue, release, revision):
    source = catalogue["source"]
    if (source["release"] != release or source["state"] not in {"clean", "dirty"}
            or not _REVISION.fullmatch(str(source["revision"]))
            or not all(_SHA256.fullmatch(str(digest)) for digest in (
                source["source_sha256"], catalogue["ir_sha256"], catalogue["policy_sha256"]
            ))):
        raise ValueError("expected canonical checkout provenance in the modular catalogue")
    if revision is not None and (source["revision"], source["state"]) != (revision, "clean"):
        raise ValueError("the modular release must come from the selected clean source revision")
    return {
        "source_revision": source["revision"], "source_state": source["state"],
        "source_digest": source["source_sha256"], "ir_sha256": catalogue["ir_sha256"],
        "policy_sha256": catalogue["policy_sha256"],
    }


def _package(directory, row, archive, target, release, provenance):
    stem = archive.removesuffix(".zip")
    zip_path, manifest_path, envelope_path = (
        _regular(directory / f"{stem}.{suffix}") for suffix in ("zip", "manifest.json", "envelope.json")
    )
    files = [_asset(path) for path in (zip_path, manifest_path, envelope_path)]
    identity, envelope = _read(manifest_path), _read(envelope_path)
    _, host, surface, package_format = _FORMATS[target]
    if ((identity["release"], identity["host"], identity["surface"], identity["format"])
            != (release, host, surface, package_format)
            or any(identity[key] != value for key, value in provenance.items() if key != "policy_sha256")):
        raise ValueError(f"package source or format differs from the catalogue: {archive}")
    if (files[0]["bytes"], files[0]["sha256"], files[1]["sha256"]) != (
        row["archive_bytes"], envelope["artifact_digest"], envelope["manifest_sha256"],
    ) or row["archive_sha256"] != files[0]["sha256"]:
        raise ValueError(f"archive, catalogue and provenance envelope do not agree: {archive}")
    return files


def _format(directory, target, release, revision, *, flat):
    suffix = _FORMATS[target][0]
    stem = f"{_PREFIX}{release}{suffix}"
    catalogue_name = stem + ".catalogue.json"
    catalogue = _read(directory / catalogue_name)
    if (catalogue["schema_version"], catalogue["release"], catalogue["target"], catalogue["complete_family"]) != (
        "jai-lite-modular-catalogue/1", release, target, True,
    ) or not catalogue["modules"] or not catalogue["coverage"] or any(
        item["expected"] != item["covered"] for item in catalogue["coverage"].values()
    ):
        raise ValueError(f"expected a complete {target} catalogue for {release}")
    provenance = _source(catalogue, release, revision)

    names = {catalogue_name, stem + ".catalogue.md", stem + ".sha256"}
    files = [_asset(_regular(directory / name)) for name in sorted(names - {stem + ".sha256"})]
    modules = {}
    for row in catalogue["modules"]:
        module_id = row["id"]
        if not isinstance(module_id, str) or not _MODULE.fullmatch(module_id) or module_id in modules:
            raise ValueError(f"invalid or duplicate modular release ID: {module_id!r}")
        archive = f"{_PREFIX}{module_id}-{release}{suffix}.zip"
        if row["archive"] != archive or row["skill_name"] != _PREFIX + module_id:
            raise ValueError(f"unexpected archive name or skill identity for module {module_id}")
        package = _package(directory, row, archive, target, release, provenance)
        names.update(item["name"] for item in package)
        files.extend(package)
        modules[module_id] = archive
    if not flat and _asset_set(directory) != names:
        raise ValueError(f"export files differ from the complete {target} catalogue")
    checksum = _regular(directory / (stem + ".sha256"))
    expected = "".join(f'{item["sha256"]}  {item["name"]}\n'
                       for item in sorted(files, key=lambda row: row["name"])).encode("ascii")
    if checksum.read_bytes() != expected:
        raise ValueError(f"checksum set differs from the complete {target} export")
    return catalogue, provenance, modules, [*files, _asset(checksum)]


def _prepare(work, standalone, release, source_revision, *, flat):
    if not _RELEASE.fullmatch(release):
        raise ValueError("expected the current versioned release")
    if source_revision is not None and not _REVISION.fullmatch(source_revision):
        raise ValueError("expected a full source revision")
    work_catalogue, source, work_modules, work_assets = _format(
        work, "chatgpt-work", release, source_revision, flat=flat
    )
    skill_catalogue, skill_source, skill_modules, skill_assets = _format(
        standalone, "standalone-skill", release, source_revision, flat=flat
    )
    if source != skill_source or work_modules.keys() != skill_modules.keys():
        raise ValueError("the two formats must cover the same modules from one canonical source")
    page = f"{_PREFIX}{release}.modules.md"
    markdown = render_catalogue(work_catalogue, skill_catalogue).encode("utf-8")
    inputs = {asset["name"]: work / asset["name"] for asset in work_assets}
    for asset in skill_assets:
        name = asset["name"]
        if name in inputs:
            raise ValueError(f"format asset name collision: {name}")
        inputs[name] = standalone / name
    assets = sorted([
        *work_assets, *skill_assets,
        {"name": page, "bytes": len(markdown), "sha256": sha256(markdown).hexdigest()},
    ], key=lambda row: row["name"])
    record = {
        "schema_version": "jai-lite-modular-release/1", "release": release, "provenance": source,
        "modules": {key: {"chatgpt-work": work_modules[key], "standalone-skill": skill_modules[key]}
                    for key in sorted(work_modules)},
        "artifacts": assets,
    }
    return inputs, {page: markdown, f"{_PREFIX}{release}.release-manifest.json": _json_bytes(record)}


def assemble(work: Path, standalone: Path, directory: Path, release: str, *, source_revision=None) -> list[str]:
    """Copy two verified installer exports and their release records to one directory.

    Args:
        work: Complete ChatGPT Work export directory.
        standalone: Complete standalone skill export directory.
        directory: Existing release output directory.
        release: Version expected in both exports.
        source_revision: Full revision to require on clean tagged builds, if supplied.
    Returns:
        Sorted flat names of all modular release files.
    Raises:
        ValueError, OSError: Exports disagree or the output cannot be created exclusively.
    """
    if any(name.startswith(_PREFIX) for name in _asset_set(directory)):
        raise ValueError("modular release assets already exist in the output directory")
    inputs, generated = _prepare(work, standalone, release, source_revision, flat=False)
    outputs = {name: path.read_bytes() for name, path in inputs.items()} | generated
    record = json.loads(generated[f"{_PREFIX}{release}.release-manifest.json"])
    for asset in record["artifacts"]:
        if sha256(outputs[asset["name"]]).hexdigest() != asset["sha256"]:
            raise ValueError(f'export changed during release assembly: {asset["name"]}')
    _write_release_metadata(directory, outputs)
    return sorted(outputs)


def verify(directory: Path, release: str, *, source_revision=None, release_checksums=False) -> list[str]:
    """Return all verified flat modular asset names from a restored candidate.

    Args:
        directory: Restored candidate, which can contain other distribution families.
        release: Expected release version.
        source_revision: Full revision to require on clean tagged builds, if supplied.
        release_checksums: Require every modular asset in the aggregate release checksum list.
    Returns:
        Sorted names of the exact modular publication set.
    Raises:
        ValueError, OSError: The modular set is absent, incomplete or differs from its records.
    """
    contents = {name for name in _asset_set(directory) if name.startswith(_PREFIX)}
    inputs, generated = _prepare(directory, directory, release, source_revision, flat=True)
    expected = inputs.keys() | generated.keys()
    if contents != expected:
        raise ValueError("candidate differs from the complete modular publication asset set")
    for name, data in generated.items():
        if _regular(directory / name).read_bytes() != data:
            raise ValueError(f"invalid modular release verification file: {name}")
    if release_checksums:
        checksum = _regular(directory / f"jai-release-{release}.sha256")
        names = [line.partition("  ")[2] for line in checksum.read_text(encoding="ascii").splitlines()]
        modular_names = [name for name in names if name.startswith(_PREFIX)]
        if set(modular_names) != expected or len(modular_names) != len(expected):
            raise ValueError("aggregate checksums must list every modular release asset exactly once")
    return sorted(expected)


def main(argv=None):
    """Assemble release files or list the exact validated publication set.

    Args:
        argv: Optional arguments selecting the release, inputs and action.
    Returns:
        Zero after the full verified asset set has been printed.
    Raises:
        SystemExit: The request, release provenance or asset set is invalid.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    build = actions.add_parser("assemble")
    build.add_argument("--work-dir", type=Path, required=True)
    build.add_argument("--standalone-dir", type=Path, required=True)
    check = actions.add_parser("verify")
    check.add_argument("--release-checksums", action="store_true")
    for action in (build, check):
        action.add_argument("--directory", type=Path, required=True)
        action.add_argument("--release", required=True)
        action.add_argument("--source-revision")
    args = parser.parse_args(argv)
    try:
        if args.action == "assemble":
            names = assemble(args.work_dir, args.standalone_dir, args.directory, args.release,
                             source_revision=args.source_revision)
        else:
            names = verify(args.directory, args.release, source_revision=args.source_revision,
                           release_checksums=args.release_checksums)
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(1, f"Modular release rejected: {error}\n")
    print(*names, sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
