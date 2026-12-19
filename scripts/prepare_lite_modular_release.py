#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Assemble and verify the flat GitHub asset set from verified modular exports."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_STORED, ZipFile, ZipInfo

if __package__:
    from .prepare_lite_release import _REVISION, _SHA256, _asset, _json_bytes, _write_release_metadata
    from .render_lite_modular_catalogue import render_catalogue
else:
    from prepare_lite_release import _REVISION, _SHA256, _asset, _json_bytes, _write_release_metadata
    from render_lite_modular_catalogue import render_catalogue

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.ai/setup/web'))
from distribution_naming import platform_archive_name, platform_stem


_PREFIX = "jai-lite-modular-"
_AGENT_PREFIX = "jai-lite-agent-"
_RELEASE = re.compile(r"[0-9]{2}\.(?:0[1-9]|1[0-2])\.[0-9]+")
_MODULE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_RECORD = re.compile(r"jai-lite-(?:modular|agent)-[a-z0-9.-]+\.(?:json|md|sha256)")
_FORMATS = {
    "chatgpt": ("-chatgpt", "chatgpt", "work", "agent-plugins/1.0.0"),
    "claude": ("-claude", "agent-skills", "standalone", "agent-skills/1"),
    "copilot": ("-copilot", "copilot", "skill", "copilot-skills/1"),
}
_AGENT_FORMAT = ("copilot", "declarative-agent", "copilot-declarative-agent/1.9")


def _is_configuration(name):
    return name.startswith(_PREFIX) and name.endswith(("-copilot.conf", "-copilot.agents.md"))


def _is_agent(name):
    return name.startswith(_AGENT_PREFIX) and name.endswith("-copilot.zip")


def _is_modular_asset(name):
    return name.startswith((_PREFIX, _AGENT_PREFIX))


def _is_public(name):
    return name.endswith(".zip") or _is_configuration(name)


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


def _source(catalogue, release, revision, source_state):
    source = catalogue["source"]
    if (source["release"] != release or source["state"] not in {"clean", "dirty"}
            or not _REVISION.fullmatch(str(source["revision"]))
            or not all(_SHA256.fullmatch(str(digest)) for digest in (
                source["source_sha256"], catalogue["ir_sha256"], catalogue["policy_sha256"]
            ))):
        raise ValueError("expected canonical checkout provenance in the modular catalogue")
    if revision is not None and (source["revision"], source["state"]) != (revision, source_state):
        raise ValueError(f"the modular release must come from the selected {source_state} source revision")
    return {
        "source_revision": source["revision"], "source_state": source["state"],
        "source_digest": source["source_sha256"], "ir_sha256": catalogue["ir_sha256"],
        "policy_sha256": catalogue["policy_sha256"],
    }


def _package(directory, archives, row, archive, format_identity, release, provenance):
    stem = archive.removesuffix(".zip")
    zip_path = _regular(archives / archive)
    manifest_path, envelope_path = (
        _regular(directory / f"{stem}.{suffix}") for suffix in ("manifest.json", "envelope.json")
    )
    files = [_asset(path) for path in (zip_path, manifest_path, envelope_path)]
    identity, envelope = _read(manifest_path), _read(envelope_path)
    if ((identity["release"], identity["host"], identity["surface"], identity["format"])
            != (release, *format_identity)
            or any(identity[key] != value for key, value in provenance.items() if key != "policy_sha256")):
        raise ValueError(f"package source or format differs from the catalogue: {archive}")
    if (files[0]["bytes"], files[0]["sha256"], files[1]["sha256"]) != (
        row["archive_bytes"], envelope["artifact_digest"], envelope["manifest_sha256"],
    ) or row["archive_sha256"] != files[0]["sha256"]:
        raise ValueError(f"archive, catalogue and provenance envelope do not agree: {archive}")
    with ZipFile(zip_path) as bundle:
        if len(bundle.infolist()) != row["members"]:
            raise ValueError(f"archive member count differs from the catalogue: {archive}")
    return files


def _agents(catalogue, directory, archives, modules, skill_assets, release, provenance):
    # Each recommended group owns a disjoint set of modules. Publication includes
    # the complete derived partition, while selected custom groups are local exports.
    files, seen, applications, covered = [], set(), set(), set()
    rows = {row["id"]: row for row in catalogue["modules"]}
    for row in catalogue.get("agents", []):
        agent_id = row["id"]
        skills = row["modules"]
        application_id = row["application_id"]
        archive = platform_archive_name(_AGENT_PREFIX.removesuffix('-'), release, 'copilot', module=agent_id)
        if (row["kind"] != "recommended" or not _MODULE.fullmatch(agent_id)
                or agent_id in seen or application_id in applications or row["archive"] != archive
                or not skills or len(set(skills)) != len(skills) or set(skills) - modules.keys()
                or covered.intersection(skills)):
            raise ValueError(f"invalid recommended Copilot agent inventory: {agent_id}")
        seen.add(agent_id)
        applications.add(application_id)
        covered.update(skills)
        files.extend(_package(directory, archives, row, archive, _AGENT_FORMAT, release, provenance))
        manifest = _read(directory / (archive.removesuffix(".zip") + ".manifest.json"))
        if (manifest["schema_version"] != "jai-copilot-agent-package/1"
                or any(manifest[key] != value for key, value in (("agent_id", agent_id),
                        ("application_id", application_id), ("modules", skills),
                        ("skill_members", row["skill_members"])))):
            raise ValueError(f"Copilot agent manifest differs from its catalogue: {archive}")
        embedded_records = []
        for module in skills:
            skill_archive = modules[module]
            stem = skill_archive.removesuffix(".zip")
            embedded_records.append({"module": module, "archive": skill_archive,
                                     "archive_sha256": skill_assets[skill_archive]["sha256"],
                                     "manifest_sha256": skill_assets[stem + ".manifest.json"]["sha256"],
                                     "envelope_sha256": skill_assets[stem + ".envelope.json"]["sha256"],
                                     "folder": "skills/" + rows[module]["skill_name"],
                                     "members": rows[module]["members"]})
        if manifest["embedded_skills"] != embedded_records:
            raise ValueError(f"Copilot agent embedded skill provenance differs from the verified exports: {archive}")
        # Bind every embedded skill's paths and bytes to the separately downloadable
        # verified skill archive. Re-computing an outer ZIP digest cannot mask a
        # different, omitted or additional skill at this packaging boundary.
        expected = {}
        for module in skills:
            prefix = "skills/" + rows[module]["skill_name"] + "/"
            with ZipFile(_regular(archives / modules[module])) as skill:
                expected.update({prefix + item.filename: skill.read(item) for item in skill.infolist()})
        with ZipFile(_regular(archives / archive)) as bundle:
            entries = bundle.infolist()
            actual = {item.filename: bundle.read(item) for item in entries if item.filename.startswith("skills/")}
            if (len(entries) != len({item.filename for item in entries})
                    or row["skill_members"] != len(expected) or actual != expected):
                raise ValueError(f"embedded Copilot skills differ from verified skill archives: {archive}")
            if json.loads(bundle.read("manifest.json"))["id"] != application_id:
                raise ValueError(f"Copilot app identity differs from its catalogue: {archive}")
    if covered != modules.keys():
        raise ValueError("recommended Copilot agents must cover each release module exactly once")
    return files


def _format(directory, target, release, revision, *, archives=None, source_state="clean"):
    stem = platform_stem(_PREFIX.removesuffix("-"), release, target)
    catalogue_name = stem + ".catalogue.json"
    catalogue = _read(directory / catalogue_name)
    if (catalogue["schema_version"], catalogue["release"], catalogue["target"], catalogue["complete_family"]) != (
        "jai-lite-modular-catalogue/1", release, target, True,
    ) or not catalogue["modules"] or not catalogue["coverage"] or any(
        item["expected"] != item["covered"] for item in catalogue["coverage"].values()
    ):
        raise ValueError(f"expected a complete {target} catalogue for {release}")
    provenance = _source(catalogue, release, revision, source_state)

    names = {catalogue_name, stem + ".catalogue.md", stem + ".sha256"}
    files = [_asset(_regular(directory / name)) for name in sorted(names - {stem + ".sha256"})]
    modules = {}
    for row in catalogue["modules"]:
        module_id = row["id"]
        if not isinstance(module_id, str) or not _MODULE.fullmatch(module_id) or module_id in modules:
            raise ValueError(f"invalid or duplicate modular release ID: {module_id!r}")
        archive = platform_archive_name(_PREFIX.removesuffix("-"), release, target, module=module_id)
        if row["archive"] != archive or row["skill_name"] != _PREFIX + module_id:
            raise ValueError(f"unexpected archive name or skill identity for module {module_id}")
        package = _package(directory, archives or directory, row, archive, _FORMATS[target][1:], release, provenance)
        names.update(item["name"] for item in package)
        files.extend(package)
        modules[module_id] = archive
    if target == "copilot":
        configurations = {archive.removesuffix(".zip") + ".conf" for archive in modules.values()}
        configurations.add(stem + ".agents.md")
        names.update(configurations)
        files.extend(_asset(_regular((archives or directory) / name)) for name in sorted(configurations))
        agent_files = _agents(catalogue, directory, archives or directory, modules,
                              {item["name"]: item for item in files}, release, provenance)
        names.update(item["name"] for item in agent_files)
        files.extend(agent_files)
    if archives is None and _asset_set(directory) != names:
        raise ValueError(f"export files differ from the complete {target} catalogue")
    checksum = _regular(directory / (stem + ".sha256"))
    expected = "".join(f'{item["sha256"]}  {item["name"]}\n'
                       for item in sorted(files, key=lambda row: row["name"])).encode("ascii")
    if checksum.read_bytes() != expected:
        raise ValueError(f"checksum set differs from the complete {target} export")
    return catalogue, provenance, modules, [*files, _asset(checksum)]


def _prepare(work, standalone, copilot, release, source_revision, *, archives=None, source_state="clean"):
    if not _RELEASE.fullmatch(release):
        raise ValueError("expected the current versioned release")
    if source_revision is not None and not _REVISION.fullmatch(source_revision):
        raise ValueError("expected a full source revision")
    directories = {"chatgpt": work, "claude": standalone, "copilot": copilot}
    formats = {target: _format(directory, target, release, source_revision,
                               archives=archives, source_state=source_state)
               for target, directory in directories.items()}
    _, source, modules, _ = formats["chatgpt"]
    if any(provenance != source or inventory.keys() != modules.keys()
           for _, provenance, inventory, _ in formats.values()):
        raise ValueError("all three formats must cover the same modules from one canonical source")
    page = f"{_PREFIX}{release}.modules.md"
    markdown = render_catalogue(*(value[0] for value in formats.values())).encode("utf-8")
    inputs, assets = {}, []
    for target, (_, _, _, format_assets) in formats.items():
        for asset in format_assets:
            name = asset["name"]
            if name in inputs:
                raise ValueError(f"format asset name collision: {name}")
            inputs[name] = (archives if archives is not None and _is_public(name) else directories[target]) / name
        assets.extend(format_assets)
    assets.append({"name": page, "bytes": len(markdown), "sha256": sha256(markdown).hexdigest()})
    record = {
        "schema_version": "jai-lite-modular-release/1", "release": release, "provenance": source,
        "modules": {key: {target: value[2][key] for target, value in formats.items()} for key in sorted(modules)},
        "agents": {row["id"]: {key: row[key] for key in ("archive", "modules", "application_id")}
                   for row in formats["copilot"][0]["agents"]},
        "artifacts": sorted(assets, key=lambda row: row["name"]),
    }
    return inputs, {page: markdown, f"{_PREFIX}{release}.release-manifest.json": _json_bytes(record)}


def _verification_archive(records):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, data in sorted(records.items()):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)
    return buffer.getvalue()


def _read_verification(raw):
    with ZipFile(BytesIO(raw)) as archive:
        entries = archive.infolist()
        names = {entry.filename for entry in entries}
        if len(entries) != len(names) or any(
            not _RECORD.fullmatch(entry.filename) or entry.compress_type != ZIP_STORED
            or entry.file_size != entry.compress_size or entry.file_size > len(raw)
            for entry in entries
        ):
            raise ValueError("invalid Modular verification archive members")
        return {entry.filename: archive.read(entry) for entry in entries}


def assemble(work: Path, standalone: Path, copilot: Path, directory: Path, release: str, *, source_revision=None,
             source_state="clean") -> list[str]:
    """Copy three verified installer exports and their release records to one directory.

    Args:
        work: Complete ChatGPT Work export directory.
        standalone: Complete Claude standalone skill export directory.
        copilot: Complete Copilot skill and agent configuration export directory.
        directory: Existing release output directory.
        release: Version expected in every export.
        source_revision: Full revision to require on the selected source, if supplied.
        source_state: Clean for publication, dirty only for a local working-tree candidate.
    Returns:
        Sorted flat names of all modular release files.
    Raises:
        ValueError, OSError: Exports disagree or the output cannot be created exclusively.
    """
    if any(_is_modular_asset(name) for name in _asset_set(directory)):
        raise ValueError("modular release assets already exist in the output directory")
    inputs, generated = _prepare(work, standalone, copilot, release, source_revision, source_state=source_state)
    outputs = {name: path.read_bytes() for name, path in inputs.items()} | generated
    record = json.loads(generated[f"{_PREFIX}{release}.release-manifest.json"])
    for asset in record["artifacts"]:
        if sha256(outputs[asset["name"]]).hexdigest() != asset["sha256"]:
            raise ValueError(f'export changed during release assembly: {asset["name"]}')
    page = f"{_PREFIX}{release}.modules.md"
    public = {name: data for name, data in outputs.items() if _is_public(name) or name == page}
    records = {name: data for name, data in outputs.items() if name not in public}
    public[f"{_PREFIX}{release}.verification.zip"] = _verification_archive(records)
    _write_release_metadata(directory, public)
    return sorted(public)


def verify(directory: Path, release: str, *, source_revision=None, release_checksums=False,
           verification_records=None, source_state="clean") -> list[str]:
    """Return all verified flat modular asset names from a restored candidate.

    Args:
        directory: Restored candidate, which can contain other distribution families.
        release: Expected release version.
        source_revision: Full revision to require on the selected source, if supplied.
        source_state: Clean for publication, dirty only for a local working-tree candidate.
        release_checksums: Require every modular asset in the aggregate release checksum list.
        verification_records: Optional records from the consolidated release verification archive.
    Returns:
        Sorted names of the exact modular publication set.
    Raises:
        ValueError, OSError: The modular set is absent, incomplete or differs from its records.
    """
    contents = {name for name in _asset_set(directory) if _is_modular_asset(name)}
    verification_name = f"{_PREFIX}{release}.verification.zip"
    if verification_records is None:
        raw = _regular(directory / verification_name).read_bytes()
        records = _read_verification(raw)
    else:
        records = verification_records
        raw = _verification_archive(records)
        contents.discard(verification_name)
        _read_verification(raw)
    with TemporaryDirectory() as working:
        staging = Path(working)
        for name, data in records.items():
            (staging / name).write_bytes(data)
        inputs, generated = _prepare(staging, staging, staging, release, source_revision,
                                     archives=directory, source_state=source_state)
    page = f"{_PREFIX}{release}.modules.md"
    manifest = f"{_PREFIX}{release}.release-manifest.json"
    expected = {name for name in inputs if _is_public(name)} | {page}
    if verification_records is None:
        expected.add(verification_name)
    if contents != expected:
        raise ValueError("candidate differs from the complete modular publication asset set")
    expected_records = (inputs.keys() - expected) | {manifest}
    if (records.keys() != expected_records or records[manifest] != generated[manifest]
            or raw != _verification_archive(records)):
        raise ValueError(f"invalid modular release verification file: {verification_name}")
    if _regular(directory / page).read_bytes() != generated[page]:
        raise ValueError(f"invalid modular release catalogue: {page}")
    if release_checksums:
        checksum = _regular(directory / f"jai-release-{release}.sha256")
        rows = [line.partition("  ") for line in checksum.read_text(encoding="ascii").splitlines()]
        modular_rows = [(digest, name) for digest, _, name in rows if _is_modular_asset(name)]
        if len(modular_rows) != len(expected) or {name: digest for digest, name in modular_rows} != {
            name: _asset(_regular(directory / name))["sha256"] for name in expected
        }:
            raise ValueError("aggregate checksums must cover every modular release asset exactly once")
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
    build.add_argument("--copilot-dir", type=Path, required=True)
    check = actions.add_parser("verify")
    check.add_argument("--release-checksums", action="store_true")
    for action in (build, check):
        action.add_argument("--directory", type=Path, required=True)
        action.add_argument("--release", required=True)
        action.add_argument("--source-revision")
        action.add_argument("--local-candidate", action="store_true",
                            help="validate the local dirty candidate without granting publication readiness")
    args = parser.parse_args(argv)
    try:
        if args.action == "assemble":
            names = assemble(args.work_dir, args.standalone_dir, args.copilot_dir, args.directory, args.release,
                             source_revision=args.source_revision,
                             source_state="dirty" if args.local_candidate else "clean")
        else:
            names = verify(args.directory, args.release, source_revision=args.source_revision,
                           release_checksums=args.release_checksums,
                           source_state="dirty" if args.local_candidate else "clean")
    except (AttributeError, BadZipFile, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
        parser.exit(1, f"Modular release rejected: {error}\n")
    print(*names, sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
