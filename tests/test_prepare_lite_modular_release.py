# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Validate the modular release handoff using small, exact installer-export fixtures."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from uuid import NAMESPACE_URL, uuid5
from zipfile import ZipFile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import prepare_lite_modular_release as release


REVISION = "a" * 40


def _json(value):
    return json.dumps(value, sort_keys=True).encode()


def _sha(data):
    return sha256(data).hexdigest()


def lite_zip_fixture(name, source_digest, ir_digest, payload=None):
    """Return a synthetic deterministic Lite ZIP with the real catalogue identity fields."""
    from scripts.prepare_release import _canonical_json
    from scripts.prepare_lite_modular_release import _verification_archive
    root = '' if name.endswith('-copilot') else 'skills/' + name + '/'
    prefix = root + 'references/catalogue/'
    index = _canonical_json({'schema_version': 'jai-web-route-index/1', 'source_sha256': source_digest,
                             'ir_sha256': ir_digest})
    manifest = _canonical_json({'schema_version': 'jai-web-route-manifest/1', 'source_sha256': source_digest,
                                'ir_sha256': ir_digest, 'files': {'index.json': {'bytes': len(index), 'sha256': _sha(index)}}})
    return _verification_archive({prefix + 'index.json': index, prefix + 'manifest.json': manifest,
                                  root + 'SKILL.md': payload or name.encode()})


def configuration_fixture(version, modules):
    """Return the setup document payloads expected from a complete Copilot fixture."""
    setup = {f"jai-lite-modular-{module}-{version}-copilot.conf": f"[Name]\nFixture {module}\n".encode()
             for module in modules}
    setup[f"jai-lite-modular-{version}-copilot.agents.md"] = b"# Fixture recommended agents\n"
    return setup


def agent_fixture(version, modules, skill_archives):
    """Return a synthetic complete agent package with exact embedded fixture skills."""
    agent_id = "recommended-fixture"
    application_id = str(uuid5(NAMESPACE_URL, agent_id))
    filename = f"jai-lite-agent-{agent_id}-{version}-copilot.zip"
    embedded = {}
    for module in sorted(modules):
        name = f"jai-lite-modular-{module}-{version}-copilot.zip"
        with ZipFile(BytesIO(skill_archives[name])) as skill:
            embedded.update({f"skills/jai-lite-modular-{module}/{item.filename}": skill.read(item)
                             for item in skill.infolist()})
    members = {"manifest.json": _json({"id": application_id}),
               "declarativeAgent.json": b"{}", "color.png": b"fixture", "outline.png": b"fixture"} | embedded
    raw = release._verification_archive(members)
    row = {"id": agent_id, "application_id": application_id, "kind": "recommended", "name": "Fixture agent",
           "modules": sorted(modules), "archive": filename, "archive_bytes": len(raw),
           "archive_sha256": _sha(raw), "members": len(members), "skill_members": len(embedded)}
    return row, raw


def export_fixture(directory, version, target, modules, *, revision=REVISION, source_state="clean",
                   ir_digest="b" * 64, canonical_lite=False):
    """Write a small synthetic complete family with the installer export filenames and digests."""
    suffix, host, surface, package_format = release._FORMATS[target]
    stem = f"jai-lite-modular-{version}{suffix}"
    provenance = {
        "source_revision": revision, "source_state": source_state,
        "source_digest": "a" * 64, "ir_sha256": ir_digest,
    }
    catalogue = {
        "schema_version": "jai-lite-modular-catalogue/1", "target": target,
        "qualification": "unqualified", "complete_family": True, "release": version,
        "source": {"release": version, "state": source_state, "revision": revision, "source_sha256": "a" * 64},
        "ir_sha256": ir_digest, "policy_sha256": "c" * 64,
        "policy": {"max_members": 90, "warn_members": 80},
        "coverage": {key: {"expected": 1, "covered": 1, "copies": len(modules), "duplicated": {}}
                     for key in ('role', 'workflow')},
        "areas": {"architecture": "Architecture, Data, AI & Innovation"}, "modules": [],
    }
    outputs = {}
    for module in modules:
        name = f"jai-lite-modular-{module}-{version}{suffix}"
        zip_bytes = lite_zip_fixture(name, "a" * 64, ir_digest) if canonical_lite else release._verification_archive({
            "SKILL.md": f"{name} synthetic ZIP member".encode(),
        })
        sidecar = _json({"release": version, "host": host, "surface": surface, "format": package_format}
                        | provenance)
        outputs.update({
            name + ".zip": zip_bytes, name + ".manifest.json": sidecar,
            name + ".envelope.json": _json({"schema_version": "jai-web-package-envelope/1",
                                           "artifact_digest": _sha(zip_bytes), "manifest_sha256": _sha(sidecar)}),
        })
        catalogue["modules"].append({
            "id": module, "archive": name + ".zip", "archive_bytes": len(zip_bytes),
            "members": len(ZipFile(BytesIO(zip_bytes)).infolist()),
            "skill_name": f"jai-lite-modular-{module}", "archive_sha256": _sha(zip_bytes),
            "area": "architecture", "title": module.replace("-", " ").title(), "capacity_warning": False,
            "roles": {"architect": {"name": "Architect", "primary": True, "status": "DRAFT_ONLY"}},
            "workflows": {"design-review": {"title": "Design review", "steps": 2, "guard": None}},
            "categories": ["architecture"], "source_skills": [], "guards": [], "scoped_knowledge": {},
        })
    if target == 'copilot':
        outputs.update(configuration_fixture(version, modules))
        row, raw = agent_fixture(version, modules, outputs)
        catalogue['agents'] = [row]
        agent_stem = row['archive'].removesuffix('.zip')
        embedded_records = []
        for module in row['modules']:
            skill_row = next(item for item in catalogue['modules'] if item['id'] == module)
            skill_archive = skill_row['archive']
            skill_stem = skill_archive.removesuffix('.zip')
            embedded_records.append({'module': module, 'archive': skill_archive,
                                     'archive_sha256': _sha(outputs[skill_archive]),
                                     'manifest_sha256': _sha(outputs[skill_stem + '.manifest.json']),
                                     'envelope_sha256': _sha(outputs[skill_stem + '.envelope.json']),
                                     'folder': 'skills/' + skill_row['skill_name'], 'members': skill_row['members']})
        manifest = _json({"schema_version": "jai-copilot-agent-package/1", "release": version,
                          "host": "copilot", "surface": "declarative-agent", "format": release._AGENT_FORMAT[2],
                          "agent_id": row['id'], "application_id": row['application_id'], "modules": row['modules'],
                          "skill_members": row['skill_members'], "embedded_skills": embedded_records} | provenance)
        outputs.update({row['archive']: raw, agent_stem + '.manifest.json': manifest,
                        agent_stem + '.envelope.json': _json({"schema_version": "jai-web-package-envelope/1",
                                                            "artifact_digest": _sha(raw), "manifest_sha256": _sha(manifest)})})
    outputs[stem + ".catalogue.json"] = _json(catalogue)
    outputs[stem + ".catalogue.md"] = b"# Fixture catalogue\n"
    outputs[stem + ".sha256"] = "".join(
        f"{_sha(raw)}  {name}\n" for name, raw in sorted(outputs.items())
    ).encode()
    directory.mkdir()
    for name, raw in outputs.items():
        (directory / name).write_bytes(raw)
    return outputs


@pytest.fixture
def prepared(tmp_path):
    """Return three verified-input fixtures and a fresh public output location."""
    version = "27.01.4"
    work = tmp_path / "work"
    skills = tmp_path / "skills"
    copilot = tmp_path / "copilot"
    public = tmp_path / "dist"
    public.mkdir()
    for path, target in ((work, "chatgpt"), (skills, "claude"), (copilot, "copilot")):
        export_fixture(path, version, target, ["architecture", "quality-engineering"])
    return work, skills, copilot, public, version


def test_assemble_and_verify_preserve_exact_payloads_and_bind_provenance(prepared):
    """Expose three formats and preserve the original verification records together."""
    work, skills, copilot, public, version = prepared
    preserved = public / f"jai-chatgpt-lite-{version}.zip"
    preserved.write_bytes(b"Complete fixture")
    names = release.assemble(work, skills, copilot, public, version, source_revision=REVISION)
    assert names == release.verify(public, version, source_revision=REVISION)
    assert set(names) == {path.name for path in public.iterdir()} - {preserved.name}
    verification = f"jai-lite-modular-{version}.verification.zip"
    records = release._read_verification((public / verification).read_bytes())
    for path in [*work.iterdir(), *skills.iterdir(), *copilot.iterdir()]:
        if path.suffix in (".zip", ".conf") or path.name.endswith(".agents.md"):
            assert (public / path.name).read_bytes() == path.read_bytes()
        else:
            assert path.name not in names and records[path.name] == path.read_bytes()
    manifest = f"jai-lite-modular-{version}.release-manifest.json"
    record = json.loads(records[manifest])
    assert record["provenance"]["source_revision"] == REVISION
    assert {row["name"] for row in record["artifacts"]} == (set(names) - {verification}) | (records.keys() - {manifest})
    page = (public / f"jai-lite-modular-{version}.modules.md").read_text()
    for formats in record["modules"].values():
        assert all(archive in page for archive in formats.values())
    for agent in record["agents"].values():
        assert agent["archive"] in names and agent["archive"] in page
    assert preserved.read_bytes() == b"Complete fixture"
    other = public.parent / "repeat"
    other.mkdir()
    assert release.assemble(work, skills, copilot, other, version) == names
    assert (other / verification).read_bytes() == (public / verification).read_bytes()
    with pytest.raises(ValueError, match="already exist"):
        release.assemble(work, skills, copilot, public, version)


@pytest.mark.parametrize("difference", ["source", "module"])
def test_assemble_rejects_disagreement_across_formats_without_writing(prepared, difference):
    """One valid format cannot silently substitute for a complete matched release."""
    work, skills, _, public, version = prepared
    other = public.parent / "other-copilot"
    ids = ["architecture", "quality-engineering"] if difference == "source" else ["architecture"]
    revision = "b" * 40 if difference == "source" else REVISION
    export_fixture(other, version, "copilot", ids, revision=revision)
    with pytest.raises(ValueError, match="same modules from one canonical source"):
        release.assemble(work, skills, other, public, version)
    assert not list(public.iterdir())


def test_verify_rejects_missing_tampered_or_extra_assets_and_wrong_revision(prepared):
    """Fail closed across upload, download and source identity boundaries."""
    work, skills, copilot, public, version = prepared
    names = release.assemble(work, skills, copilot, public, version)
    with pytest.raises(ValueError, match="selected clean source revision"):
        release.verify(public, version, source_revision="b" * 40)

    verification = public / f"jai-lite-modular-{version}.verification.zip"
    original = verification.read_bytes()
    verification.unlink()
    with pytest.raises(ValueError, match="expected regular release asset"):
        release.verify(public, version)
    records = release._read_verification(original)
    envelope = next(name for name in records if name.endswith(".envelope.json"))
    verification.write_bytes(release._verification_archive(records | {
        envelope: _json({"artifact_digest": "other", "manifest_sha256": "other"}),
    }))
    with pytest.raises(ValueError, match="do not agree"):
        release.verify(public, version)
    verification.write_bytes(release._verification_archive(records | {"../unexpected.json": b"{}"}))
    with pytest.raises(ValueError, match="invalid Modular verification archive members"):
        release.verify(public, version)
    verification.write_bytes(original)

    configuration = next(public.glob('*.conf'))
    original_config = configuration.read_bytes()
    configuration.unlink()
    with pytest.raises(ValueError, match="expected regular release asset"):
        release.verify(public, version)
    configuration.write_bytes(original_config + b"tampered setup")
    with pytest.raises(ValueError, match="checksum set differs"):
        release.verify(public, version)
    configuration.write_bytes(original_config)

    agent_path = next(public.glob('jai-lite-agent-*.zip'))
    original_agent = agent_path.read_bytes()
    agent_path.unlink()
    with pytest.raises(ValueError, match="expected regular release asset"):
        release.verify(public, version)
    agent_path.write_bytes(original_agent)

    extra = public / f"jai-lite-modular-unlisted-{version}.zip"
    extra.write_bytes(b"Unlisted asset")
    with pytest.raises(ValueError, match="complete modular publication asset set"):
        release.verify(public, version)
    extra.unlink()
    (public / f"jai-lite-agent-custom-{version}-copilot.zip").write_bytes(b"Unlisted agent")
    with pytest.raises(ValueError, match="complete modular publication asset set"):
        release.verify(public, version)


def test_cli_lists_the_same_verified_modular_assets(prepared, capsys):
    """Supply the publication shell with checked flat names and no extra output."""
    work, skills, copilot, public, version = prepared
    args = ["--directory", str(public), "--release", version, "--source-revision", REVISION]
    assert release.main(["assemble", "--work-dir", str(work), "--standalone-dir", str(skills),
                         "--copilot-dir", str(copilot), *args]) == 0
    assembled = capsys.readouterr().out.splitlines()
    assert release.main(["verify", *args]) == 0
    assert capsys.readouterr().out.splitlines() == assembled


def test_aggregate_checksums_bind_all_copilot_setup_documents(prepared):
    work, skills, copilot, public, version = prepared
    names = release.assemble(work, skills, copilot, public, version)
    checksums = public / f'jai-release-{version}.sha256'
    rows = {name: _sha((public / name).read_bytes()) for name in names}

    def write_checksums():
        checksums.write_text(''.join(f'{digest}  {name}\n' for name, digest in sorted(rows.items())),
                             encoding='ascii')

    write_checksums()
    assert release.verify(public, version, release_checksums=True) == names
    configuration = next(name for name in names if name.endswith('.conf'))
    rows[configuration] = 'f' * 64
    write_checksums()
    with pytest.raises(ValueError, match='aggregate checksums must cover every modular release asset'):
        release.verify(public, version, release_checksums=True)
    rows[configuration] = _sha((public / configuration).read_bytes())
    agent = next(name for name in names if release._is_agent(name))
    rows.pop(agent)
    write_checksums()
    with pytest.raises(ValueError, match='aggregate checksums must cover every modular release asset'):
        release.verify(public, version, release_checksums=True)


def test_assemble_rejects_misreported_member_count_and_missing_configuration(prepared):
    work, skills, copilot, public, version = prepared
    stem = f"jai-lite-modular-{version}-copilot"
    catalogue = copilot / (stem + '.catalogue.json')
    original = catalogue.read_bytes()
    row = json.loads(original)
    row['modules'][0]['members'] += 1
    catalogue.write_bytes(_json(row))
    with pytest.raises(ValueError, match="member count differs"):
        release.assemble(work, skills, copilot, public, version)
    assert not list(public.iterdir())
    catalogue.write_bytes(original)
    (copilot / (stem + '.agents.md')).unlink()
    with pytest.raises(ValueError, match="expected regular release asset"):
        release.assemble(work, skills, copilot, public, version)
    assert not list(public.iterdir())


@pytest.mark.parametrize("difference", ["missing", "custom", "duplicate", "foreign-module"])
def test_release_requires_complete_recommended_agent_partition(prepared, difference):
    """A selected custom agent or missing module cannot silently alter public inventory."""
    work, skills, copilot, public, version = prepared
    catalogue = copilot / f"jai-lite-modular-{version}-copilot.catalogue.json"
    data = json.loads(catalogue.read_bytes())
    if difference == "missing":
        data["agents"] = []
    elif difference == "custom":
        data["agents"][0]["kind"] = "selected"
    elif difference == "duplicate":
        data["agents"].append(data["agents"][0])
    else:
        data["agents"][0]["modules"].append("foreign")
    catalogue.write_bytes(_json(data))
    with pytest.raises(ValueError, match="recommended Copilot agent"):
        release.assemble(work, skills, copilot, public, version)
    assert not list(public.iterdir())


def test_release_rejects_resealed_agent_with_changed_embedded_skill(prepared):
    """An outer digest and coherent envelope cannot authorize a different embedded skill."""
    work, skills, copilot, public, version = prepared
    stem = f"jai-lite-modular-{version}-copilot"
    catalogue = copilot / (stem + '.catalogue.json')
    data = json.loads(catalogue.read_bytes())
    row, = data['agents']
    archive_path = copilot / row['archive']
    with ZipFile(archive_path) as bundle:
        members = {name: bundle.read(name) for name in bundle.namelist()}
    skill = next(name for name in members if name.startswith('skills/') and name.endswith('SKILL.md'))
    members[skill] += b'changed guidance'
    raw = release._verification_archive(members)
    archive_path.write_bytes(raw)
    row.update(archive_bytes=len(raw), archive_sha256=_sha(raw))
    manifest_path = archive_path.with_suffix('.manifest.json')
    archive_path.with_suffix('.envelope.json').write_bytes(_json({
        "artifact_digest": _sha(raw), "manifest_sha256": _sha(manifest_path.read_bytes())}))
    catalogue.write_bytes(_json(data))
    checksum = copilot / (stem + '.sha256')
    checksum.write_text(''.join(f'{_sha(path.read_bytes())}  {path.name}\n' for path in sorted(copilot.iterdir())
                                if path != checksum), encoding='ascii')
    with pytest.raises(ValueError, match="embedded Copilot skills differ"):
        release.assemble(work, skills, copilot, public, version)
    assert not list(public.iterdir())


def test_release_rejects_changed_embedded_provenance(prepared):
    """The agent sidecar must bind the actual verified per-skill manifest and envelope."""
    work, skills, copilot, public, version = prepared
    stem = f"jai-lite-modular-{version}-copilot"
    data = json.loads((copilot / (stem + '.catalogue.json')).read_bytes())
    row, = data['agents']
    archive_path = copilot / row['archive']
    manifest_path = archive_path.with_suffix('.manifest.json')
    manifest = json.loads(manifest_path.read_bytes())
    manifest['embedded_skills'][0]['manifest_sha256'] = 'f' * 64
    manifest_path.write_bytes(_json(manifest))
    archive_path.with_suffix('.envelope.json').write_bytes(_json({
        "artifact_digest": _sha(archive_path.read_bytes()), "manifest_sha256": _sha(manifest_path.read_bytes())}))
    checksum = copilot / (stem + '.sha256')
    checksum.write_text(''.join(f'{_sha(path.read_bytes())}  {path.name}\n' for path in sorted(copilot.iterdir())
                                if path != checksum), encoding='ascii')
    with pytest.raises(ValueError, match="embedded skill provenance differs"):
        release.assemble(work, skills, copilot, public, version)
    assert not list(public.iterdir())
