# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise collection ownership, cumulative metadata and interrupted publication."""

import json
import os
from pathlib import Path

import pytest

from test_installer import ROOT, installer

import modular_export as export


pytestmark = pytest.mark.skipif(os.name != "posix", reason="Modular export requires POSIX file access")
_RELEASE = (ROOT / "VERSION").read_text().strip()


@pytest.fixture(autouse=True)
def _web_imports(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / ".ai/setup/web"))


def fixture_files(*modules, version=_RELEASE, target="chatgpt", revision="first", payload="normal"):
    """Produce a small checksum-consistent builder fixture with real catalogue structure."""
    import ir
    from lite_modular import _catalogue_markdown

    source = {"release": version, "revision": revision, "state": "dirty", "source_sha256": export.digest(revision.encode())}
    provenance = {"source": source, "ir_sha256": export.digest((revision + "ir").encode()),
                  "policy_sha256": export.digest(b"policy"), "policy": {"max_members": 90}}
    family = f"jai-lite-modular-{version}-{target}"
    files = {}
    rows = {}
    for module in sorted(modules):
        name = f"jai-lite-modular-{module}-{version}-{target}.zip"
        raw = f"{module} {target} {revision} {payload}".encode()
        stem = name.removesuffix(".zip")
        role = {"name": module, "primary": True, "status": "DRAFT_ONLY"}
        manifest = {"source_digest": source["source_sha256"], "source_revision": revision, "source_state": "dirty",
                    "ir_sha256": provenance["ir_sha256"], "release": version, "role_ids": [module],
                    "workflow_ids": [], "command_map": {"guide": "supported"}, "schema_version": "web-distribution/1",
                    "host": export._FORMATS[target][0], "surface": export._FORMATS[target][1],
                    "format": export._FORMATS[target][2], "files": [None] * 4, "provider_manifest": None}
        manifest_bytes = ir.encode(manifest)
        envelope = {"artifact_digest": export.digest(raw), "manifest_sha256": export.digest(manifest_bytes)}
        files.update({name: raw, stem + ".manifest.json": manifest_bytes, stem + ".envelope.json": ir.encode(envelope)})
        row = {"id": module, "archive": name, "archive_sha256": export.digest(raw), "archive_bytes": len(raw),
               "area": "area", "title": module, "description": f"Draft {module} work", "members": 4,
               "skill_name": "jai-lite-modular-" + module, "capacity_warning": False, "roles": {module: role},
               "workflows": {}, "source_skills": [], "guards": [], "scoped_knowledge": {}}
        if target == "copilot":
            row["starter_prompts"] = [f"Draft {module} advice."]
        rows[module] = (row, provenance, manifest["command_map"])
    expected = {key: 0 for key in ("role", "workflow", "skill", "guard", "knowledge", "command")}
    expected.update(role=2, command=1)
    catalogue = {"schema_version": "jai-lite-modular-catalogue/1", "qualification": "unqualified", "target": target,
                 "release": version, "areas": {"area": "Professional area"}, "module_inventory": ["alpha", "beta"],
                 "complete_family": sorted(modules) == ["alpha", "beta"], **provenance,
                 "modules": [value[0] for _, value in sorted(rows.items())], "coverage": export._coverage(rows, expected)}
    if target == "copilot":
        from lite_copilot_config import build_configs
        files.update(build_configs(catalogue))
    files[family + ".catalogue.json"] = ir.encode(catalogue)
    files[family + ".catalogue.md"] = _catalogue_markdown(catalogue)
    files[family + ".sha256"] = export._checksums(files)
    return files


def _run(destination, files, **options):
    return export.export_collection(destination, files, atomic_write=installer.atomic_write,
                                    dry_run=options.pop("dry_run", False), **options)


def _snapshot(destination):
    return {path.name: (path.read_bytes(), path.stat().st_ino, path.stat().st_mtime_ns)
            for path in destination.iterdir() if path.is_file()}


def _catalogue(destination, target="chatgpt", version=_RELEASE):
    return json.loads((destination / f"jai-lite-modular-{version}-{target}.catalogue.json").read_bytes())


def _verify_collection(destination):
    for checksums in destination.glob("*.sha256"):
        entries = export.checksum_entries(checksums, checksums.read_bytes())
        assert all(export.digest((destination / name).read_bytes()) == expected for name, expected in entries.items())


def test_incremental_repeated_and_cross_family_export(tmp_path, capsys):
    destination = tmp_path / "existing"
    destination.mkdir()
    (destination / "notes.txt").write_bytes(b"my notes")
    _run(destination, fixture_files("alpha"))
    snapshot = _snapshot(destination)
    _run(destination, fixture_files("alpha"))
    assert _snapshot(destination) == snapshot
    assert "Unchanged:" in capsys.readouterr().out
    _run(destination, fixture_files("beta"))
    assert _snapshot(destination)[f"jai-lite-modular-alpha-{_RELEASE}-chatgpt.zip"] == snapshot[
        f"jai-lite-modular-alpha-{_RELEASE}-chatgpt.zip"]
    assert _catalogue(destination)["complete_family"]
    assert {row["id"] for row in _catalogue(destination)["modules"]} == {"alpha", "beta"}
    _run(destination, fixture_files("alpha", target="claude"))
    _run(destination, fixture_files("alpha", target="copilot"))
    _run(destination, fixture_files("beta", target="copilot"))
    _run(destination, fixture_files("alpha", version="25.12.1"))
    assert _catalogue(destination, "copilot")["complete_family"]
    assert (destination / f"jai-lite-modular-{_RELEASE}-copilot.agents.md").is_file()
    assert (destination / "notes.txt").read_bytes() == b"my notes"
    _verify_collection(destination)


def test_replacement_and_mixed_provenance_convergence(tmp_path):
    destination = tmp_path / "export"
    _run(destination, fixture_files("alpha", "beta"))
    first = _snapshot(destination)
    _run(destination, fixture_files("alpha", revision="second"))
    result = _catalogue(destination)
    assert result["mixed_provenance"] and not result["complete_family"] and result["source"] is None
    assert {row["id"]: row["export_provenance"]["source"]["revision"] for row in result["modules"]} == {
        "alpha": "second", "beta": "first"}
    beta = f"jai-lite-modular-beta-{_RELEASE}-chatgpt.zip"
    assert _snapshot(destination)[beta] == first[beta]
    mixed = _snapshot(destination)
    _run(destination, fixture_files("alpha", revision="second"))
    assert _snapshot(destination) == mixed
    _run(destination, fixture_files("beta", revision="second"))
    result = _catalogue(destination)
    assert result["complete_family"] and "mixed_provenance" not in result
    assert result["source"]["revision"] == "second"
    assert all("export_provenance" not in row for row in result["modules"])
    _verify_collection(destination)


def test_force_conflicts_and_symlinks(tmp_path, capsys):
    destination = tmp_path / "export"
    original = fixture_files("alpha", target="copilot")
    _run(destination, original)
    name = f"jai-lite-modular-alpha-{_RELEASE}-copilot.conf"
    application = destination / name
    application.write_bytes(b"my edits")
    before = _snapshot(destination)
    with pytest.raises(FileExistsError, match="user-modified"):
        _run(destination, original)
    assert _snapshot(destination) == before
    _run(destination, original, force=True, dry_run=True)
    assert _snapshot(destination) == before
    assert "Back up and replace" in capsys.readouterr().out
    _run(destination, original, force=True)
    backup, = tmp_path.glob(".export.jai-modular-backup-*")
    assert (backup / name).read_bytes() == b"my edits"
    assert application.read_bytes() == original[name]
    beta = fixture_files("beta", target="claude")
    name = f"jai-lite-modular-beta-{_RELEASE}-claude.zip"
    target = destination / name
    target.write_bytes(b"mine")
    with pytest.raises(FileExistsError, match="unowned"):
        _run(destination, beta)
    _run(destination, beta, force=True)
    assert any((path / name).is_file() and (path / name).read_bytes() == b"mine"
               for path in tmp_path.glob(".export.jai-modular-backup-*"))
    unrelated = tmp_path / "outside"
    unrelated.write_bytes(b"outside")
    bad = f"jai-lite-modular-alpha-{_RELEASE}-claude.zip"
    (destination / bad).symlink_to(unrelated)
    with pytest.raises(FileExistsError, match="unsafe unowned"):
        _run(destination, fixture_files("alpha", target="claude"), force=True)
    assert unrelated.read_bytes() == b"outside" and (destination / bad).is_symlink()
    _verify_collection(destination)


def test_modified_metadata_and_unselected_artifacts_are_never_replaced(tmp_path):
    destination = tmp_path / "export"
    _run(destination, fixture_files("alpha", "beta"))
    unselected = destination / f"jai-lite-modular-beta-{_RELEASE}-chatgpt.zip"
    original = unselected.read_bytes()
    unselected.write_bytes(b"user file")
    snapshot = _snapshot(destination)
    with pytest.raises(FileExistsError, match="user-modified"):
        _run(destination, fixture_files("alpha"), force=True)
    assert _snapshot(destination) == snapshot
    unselected.write_bytes(original)
    catalogue = destination / f"jai-lite-modular-{_RELEASE}-chatgpt.catalogue.json"
    catalogue.write_bytes(b"user metadata")
    snapshot = _snapshot(destination)
    with pytest.raises(FileExistsError, match="user-modified"):
        _run(destination, fixture_files("alpha", "beta"), force=True)
    assert _snapshot(destination) == snapshot


def test_conflicting_parent_or_destination_symlink(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    shortcut = tmp_path / "shortcut"
    shortcut.symlink_to(real, target_is_directory=True)
    for destination in (shortcut, shortcut / "export"):
        with pytest.raises(ValueError, match="symbolic link"):
            _run(destination, fixture_files("alpha"))
    assert not list(real.iterdir())


def test_staged_failure_and_exception_rollback_existing_collection(tmp_path, monkeypatch):
    destination = tmp_path / "export"
    _run(destination, fixture_files("alpha"))
    before = _snapshot(destination)
    original_write = installer.atomic_write
    def corrupt(path, data):
        original_write(path, data + b"bad" if path.name.endswith(".zip") else data)
    monkeypatch.setattr(installer, "atomic_write", corrupt)
    with pytest.raises(ValueError, match="Checksum verification failed"):
        _run(destination, fixture_files("beta"))
    assert _snapshot(destination) == before
    monkeypatch.setattr(installer, "atomic_write", original_write)
    original_replace = export._replace_staged
    interrupted = False
    def interrupt(source, path, temporary):
        nonlocal interrupted
        original_replace(source, path, temporary)
        if not interrupted:
            interrupted = True
            raise KeyboardInterrupt
    monkeypatch.setattr(export, "_replace_staged", interrupt)
    with pytest.raises(KeyboardInterrupt):
        _run(destination, fixture_files("alpha", payload="update"))
    assert _snapshot(destination) == before
    assert not export._transaction_path(destination).exists()


def test_recover_after_process_termination_during_publication(tmp_path):
    destination = tmp_path / "export"
    _run(destination, fixture_files("alpha", "beta"))
    previous = _snapshot(destination)
    new = fixture_files("alpha", payload="update")
    child = os.fork()
    if child == 0:
        original = export._replace_staged
        def terminate(source, path, temporary):
            original(source, path, temporary)
            os._exit(77)
        export._replace_staged = terminate
        _run(destination, new)
        os._exit(76)
    _, status = os.waitpid(child, 0)
    assert os.waitstatus_to_exitcode(status) == 77
    journal = export._transaction_path(destination)
    assert journal.is_dir()
    interrupted = _snapshot(destination)
    with pytest.raises(FileExistsError, match="interrupted export"):
        _run(destination, new, dry_run=True)
    assert _snapshot(destination) == interrupted and journal.is_dir()
    _run(destination, fixture_files("alpha"))
    assert not journal.exists()
    assert _snapshot(destination) == previous
    _run(destination, new)
    _verify_collection(destination)


def test_concurrent_selected_exports_preserve_union(tmp_path):
    destination = tmp_path / "export"
    children = []
    for module in ("alpha", "beta"):
        files = fixture_files(module)
        child = os.fork()
        if child == 0:
            try:
                _run(destination, files)
            except BaseException:
                os._exit(1)
            os._exit(0)
        children.append(child)
    assert [os.waitstatus_to_exitcode(os.waitpid(child, 0)[1]) for child in children] == [0, 0]
    assert _catalogue(destination)["complete_family"]
    _verify_collection(destination)


def _with_agent(files):
    """Attach fixture app package and complete manifest to a selected Copilot export."""
    import ir
    from lite_modular import _catalogue_markdown

    family = f"jai-lite-modular-{_RELEASE}-copilot"
    name = f"jai-lite-agent-alpha-{_RELEASE}-copilot.zip"
    skill = f"jai-lite-modular-alpha-{_RELEASE}-copilot"
    catalogue = json.loads(files[family + ".catalogue.json"])
    row = {"id": "alpha", "application_id": "uuid-alpha", "kind": "selected", "name": "Alpha", "archive": name,
           "archive_bytes": 3, "archive_sha256": export.digest(b"app"), "members": 8, "skill_members": 4,
           "modules": ["alpha"]}
    snapshot = {"module": "alpha", "archive": skill + ".zip", "archive_sha256": export.digest(files[skill + ".zip"]),
                "manifest_sha256": export.digest(files[skill + ".manifest.json"]),
                "envelope_sha256": export.digest(files[skill + ".envelope.json"]), "members": 4}
    manifest = {"release": _RELEASE, "agent_id": row["id"], "application_id": row["application_id"],
                "kind": row["kind"], "modules": row["modules"], "skill_members": 4, "embedded_skills": [snapshot],
                "source_digest": catalogue["source"]["source_sha256"], "source_revision": catalogue["source"]["revision"],
                "source_state": catalogue["source"]["state"], "ir_sha256": catalogue["ir_sha256"],
                "policy_sha256": catalogue["policy_sha256"], "files": [None] * 8,
                "schema_version": "jai-copilot-agent-package/1", "host": "copilot", "surface": "declarative-agent",
                "format": "copilot-declarative-agent/1.9"}
    stem = name.removesuffix(".zip")
    raw = ir.encode(manifest)
    files.update({name: b"app", stem + ".manifest.json": raw,
                  stem + ".envelope.json": ir.encode({"artifact_digest": row["archive_sha256"],
                                                       "manifest_sha256": export.digest(raw)})})
    catalogue["agents"] = [row]
    files[family + ".catalogue.json"] = ir.encode(catalogue)
    files[family + ".catalogue.md"] = _catalogue_markdown(catalogue)
    files.pop(family + ".sha256")
    files[family + ".sha256"] = export._checksums(files)
    return files


def test_retained_agent_snapshot_stays_bound_to_original_skill(tmp_path):
    destination = tmp_path / "agent export"
    old = _with_agent(fixture_files("alpha", target="copilot"))
    _run(destination, old)
    agent = f"jai-lite-agent-alpha-{_RELEASE}-copilot.zip"
    prior = _snapshot(destination)[agent]
    changed = fixture_files("alpha", target="copilot", payload="new skill")
    _run(destination, changed)
    row, = _catalogue(destination, "copilot")["agents"]
    snapshot, = row["retained_skill_snapshots"]
    assert snapshot["archive_sha256"] == export.digest(old[snapshot["archive"]])
    assert _snapshot(destination)[agent] == prior
    _run(destination, _with_agent(changed))
    row, = _catalogue(destination, "copilot")["agents"]
    assert "retained_skill_snapshots" not in row
    _verify_collection(destination)


def test_inconsistent_agent_catalogue_rejected_even_with_recomputed_checksums(tmp_path):
    destination = tmp_path / "agent export"
    _run(destination, _with_agent(fixture_files("alpha", target="copilot")))
    family = f"jai-lite-modular-{_RELEASE}-copilot"
    path = destination / (family + ".catalogue.json")
    catalogue = json.loads(path.read_bytes())
    catalogue["agents"][0]["application_id"] = "different"
    path.write_text(json.dumps(catalogue))
    checksums = destination / (family + ".sha256")
    files = {path.name: path.read_bytes() for path in destination.iterdir() if path != checksums}
    checksums.write_bytes(export._checksums(files))
    snapshot = _snapshot(destination)
    with pytest.raises(ValueError, match="inconsistent complete-agent catalogue provenance"):
        _run(destination, fixture_files("beta", target="copilot"))
    assert _snapshot(destination) == snapshot


def test_export_lock_dry_run_never_creates_parent_directories(tmp_path):
    destination = tmp_path / "missing" / "nested" / "export"
    with export.export_lock(destination, dry_run=True) as locked:
        assert locked == destination
        assert not list(tmp_path.iterdir())
    assert not list(tmp_path.iterdir())


def test_journal_retired_before_interrupted_disposal(tmp_path):
    destination = tmp_path / "export"
    _run(destination, fixture_files("alpha"))
    updated = fixture_files("alpha", payload="new")
    child = os.fork()
    if child == 0:
        temporary = export.tempfile.TemporaryDirectory
        original = temporary.__exit__
        def stop_on_retirement(self, *args):
            if Path(self.name).name.startswith(".jai-lite-modular-retired-"):
                os._exit(78)
            return original(self, *args)
        temporary.__exit__ = stop_on_retirement
        _run(destination, updated)
        os._exit(76)
    _, status = os.waitpid(child, 0)
    assert os.waitstatus_to_exitcode(status) == 78
    assert not export._transaction_path(destination).exists()
    assert list(tmp_path.glob(".jai-lite-modular-retired-*"))
    assert (destination / f"jai-lite-modular-alpha-{_RELEASE}-chatgpt.zip").read_bytes() == updated[
        f"jai-lite-modular-alpha-{_RELEASE}-chatgpt.zip"]
    completed = _snapshot(destination)
    _run(destination, updated)
    assert _snapshot(destination) == completed
    _verify_collection(destination)
