# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Maintain independent versioned Modular export collections on POSIX filesystems."""

from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import tempfile


CHECKSUMS = re.compile(r"jai-lite-modular-([0-9]+\.[0-9]+\.[0-9]+)(-skill|-chatgpt|-claude|-copilot)?\.sha256")
_ID = r"[a-z0-9]+(?:-[a-z0-9]+)*"
_PROVENANCE = ("source", "ir_sha256", "policy_sha256", "policy")
_FAMILY = "JAI Lite Modular"
_FORMATS = {
    "chatgpt": ("chatgpt", "work", "agent-plugins/1.0.0"),
    "claude": ("agent-skills", "standalone", "agent-skills/1"),
    "copilot": ("copilot", "skill", "copilot-skills/1"),
}


def _expected_names(checksums, names):
    """Validate the flat checksum-owned filename set for one version and platform."""
    match = CHECKSUMS.fullmatch(checksums.name)
    if not match:
        raise ValueError(f"invalid {_FAMILY} checksum filename")
    version, variant = match.groups()
    suffix = re.escape(version + (variant or ""))
    package = re.compile(rf"jai-lite-modular-{_ID}-{suffix}\.zip")
    archives = {name for name in names if package.fullmatch(name)}
    family = checksums.stem
    expected = {f"{family}.catalogue.json", f"{family}.catalogue.md"}
    for name in archives:
        stem = name.removesuffix(".zip")
        expected.update({name, stem + ".manifest.json", stem + ".envelope.json"})
        if variant == "-copilot":
            expected.add(stem + ".conf")
    if variant == "-copilot":
        recommended = f"{family}.agents.md"
        if recommended in names:
            expected.add(recommended)
        applications = re.compile(rf"jai-lite-agent-{_ID}-{suffix}\.zip")
        for name in names:
            if applications.fullmatch(name):
                stem = name.removesuffix(".zip")
                expected.update({name, stem + ".manifest.json", stem + ".envelope.json"})
    if not archives or names != expected:
        raise ValueError(f"invalid {_FAMILY} export checksum manifest")


def checksum_entries(checksums, raw):
    """Return unique checksum entries after validating their bounded flat paths."""
    if len(raw) > 1024 * 1024:
        raise ValueError(f"invalid {_FAMILY} export checksum manifest")
    rows = [re.fullmatch(r"([a-f0-9]{64})  ([a-z0-9.-]+)", line) for line in raw.decode("ascii").splitlines()]
    if not all(rows):
        raise ValueError(f"invalid {_FAMILY} export checksum manifest")
    entries = {row[2]: row[1] for row in rows}
    if len(entries) != len(rows):
        raise ValueError(f"invalid {_FAMILY} export checksum manifest")
    _expected_names(checksums, set(entries))
    return entries


def digest(raw):
    """Calculate the SHA-256 identity of artifact bytes."""
    return sha256(raw).hexdigest()


def _checksums(files):
    return "".join(f"{digest(raw)}  {name}\n" for name, raw in sorted(files.items())).encode("ascii")


def _read(path, limit=100_000_000):
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError(f"unsafe or oversized managed export file: {path}")
        raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise ValueError(f"oversized managed export file: {path}")
    return raw


@contextmanager
def export_lock(destination, *, dry_run=False):
    """Serialize export and cleanup operations on a real parent directory.

    Locking a directory descriptor avoids leaving lock files in a user's
    destination. Missing parents are created only for a real operation;
    their empty remnants are removed on failure.
    """
    import fcntl

    destination = destination.absolute()
    if destination.parent.resolve() != destination.parent or destination.is_symlink():
        raise ValueError(f"symbolic link in export destination: {destination}")
    parent = destination.parent
    missing = []
    while not parent.is_dir():
        if os.path.lexists(parent):
            raise NotADirectoryError(parent)
        missing.append(parent)
        parent = parent.parent
    created = []
    descriptor = None
    try:
        for path in reversed(missing):
            if dry_run:
                break
            try:
                path.mkdir(mode=0o700)
                created.append(path)
            except FileExistsError:
                if path.is_symlink() or not path.is_dir():
                    raise
        lock_parent = parent if dry_run and missing else destination.parent
        descriptor = os.open(lock_parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        if destination.parent.resolve() != destination.parent or destination.is_symlink():
            raise ValueError(f"symbolic link in export destination: {destination}")
        yield destination
    finally:
        if descriptor is not None:
            os.close(descriptor)
        for path in reversed(created):
            try:
                path.rmdir()
            except OSError:
                pass


def _owned_collection(destination, checksums, replacements, force):
    path = destination / checksums.name
    if not os.path.lexists(path):
        return {}, set()
    raw = _read(path, 1024 * 1024)
    entries = checksum_entries(checksums, raw)
    owned = {checksums.name: raw}
    modified = set()
    for name, expected in entries.items():
        try:
            data = _read(destination / name)
        except (OSError, ValueError) as error:
            raise FileExistsError(f"missing or unsafe managed artifact {destination / name}") from error
        if digest(data) != expected:
            if not (force and name in replacements and name.endswith(('.zip', '.conf', '.agents.md'))):
                raise FileExistsError(f"user-modified managed artifact {destination / name}")
            modified.add(name)
        owned[name] = data
    return owned, modified


def _row_provenance(catalogue, row):
    return row.get("export_provenance", {key: catalogue[key] for key in _PROVENANCE})


def _module_rows(catalogue, files, modified=(), expected=None):
    rows = {}
    version, target = catalogue["release"], catalogue["target"]
    for row in catalogue["modules"]:
        identifier = row["id"]
        archive = f"jai-lite-modular-{identifier}-{version}-{target}.zip"
        if (not re.fullmatch(_ID, identifier) or identifier in rows or row["archive"] != archive
                or row["skill_name"] != "jai-lite-modular-" + identifier):
            raise ValueError("inconsistent Modular catalogue identity")
        actual = expected[archive] if archive in modified else digest(files[archive])
        if actual != row["archive_sha256"] or (archive not in modified and len(files[archive]) != row["archive_bytes"]):
            raise ValueError(f"inconsistent Modular catalogue digest: {archive}")
        stem = archive.removesuffix(".zip")
        manifest = json.loads(files[stem + ".manifest.json"])
        envelope = json.loads(files[stem + ".envelope.json"])
        provenance = _row_provenance(catalogue, row)
        source = provenance["source"]
        if (envelope["artifact_digest"] != row["archive_sha256"]
                or envelope["manifest_sha256"] != digest(files[stem + ".manifest.json"])
                or manifest["source_digest"] != source["source_sha256"]
                or manifest["source_revision"] != source["revision"]
                or manifest["source_state"] != source["state"]
                or manifest["ir_sha256"] != provenance["ir_sha256"]
                or manifest["release"] != version or source["release"] != version
                or manifest["schema_version"] != "web-distribution/1"
                or (manifest["host"], manifest["surface"], manifest["format"]) != _FORMATS[target]
                or len(manifest["files"]) + bool(manifest["provider_manifest"]) != row["members"]
                or set(manifest["role_ids"]) != row["roles"].keys()
                or set(manifest["workflow_ids"]) != row["workflows"].keys()):
            raise ValueError(f"inconsistent Modular catalogue provenance: {archive}")
        rows[identifier] = (row, provenance, manifest["command_map"])
    actual = {name for name in files if name.startswith("jai-lite-modular-") and name.endswith(".zip")}
    if actual != {row[0]["archive"] for row in rows.values()}:
        raise ValueError("Modular catalogue omits checksum-owned archives")
    return rows


def _agent_rows(catalogue, files, modified=(), expected=None):
    rows = {}
    for row in catalogue.get("agents", []):
        identifier = row["id"]
        archive = f'jai-lite-agent-{identifier}-{catalogue["release"]}-copilot.zip'
        if not re.fullmatch(_ID, identifier) or identifier in rows or row["archive"] != archive:
            raise ValueError("inconsistent complete-agent catalogue identity")
        stem = archive.removesuffix(".zip")
        envelope = json.loads(files[stem + ".envelope.json"])
        manifest = json.loads(files[stem + ".manifest.json"])
        actual = expected[archive] if archive in modified else digest(files[archive])
        if (actual != row["archive_sha256"]
                or (archive not in modified and len(files[archive]) != row["archive_bytes"])
                or envelope["artifact_digest"] != row["archive_sha256"]
                or envelope["manifest_sha256"] != digest(files[stem + ".manifest.json"])):
            raise ValueError(f"inconsistent complete-agent catalogue digest: {archive}")
        provenance = _row_provenance(catalogue, row)
        source = provenance["source"]
        if (manifest["source_digest"] != source["source_sha256"]
                or manifest["source_revision"] != source["revision"]
                or manifest["source_state"] != source["state"]
                or manifest["ir_sha256"] != provenance["ir_sha256"]
                or manifest["policy_sha256"] != provenance["policy_sha256"]
                or manifest["release"] != catalogue["release"] or source["release"] != catalogue["release"]
                or manifest["schema_version"] != "jai-copilot-agent-package/1"
                or (manifest["host"], manifest["surface"], manifest["format"]) != (
                    "copilot", "declarative-agent", "copilot-declarative-agent/1.9")
                or len(manifest["files"]) != row["members"]
                or manifest["agent_id"] != identifier
                or any(manifest[key] != row[key] for key in ("application_id", "kind", "modules", "skill_members"))):
            raise ValueError(f"inconsistent complete-agent catalogue provenance: {archive}")
        embeds = manifest["embedded_skills"]
        module_names = {item["module"]: item["archive"] for item in embeds}
        allowed = {item["id"]: item["archive"] for item in catalogue["modules"]}
        if (len(embeds) != len(module_names) or set(module_names) != set(row["modules"])
                or any(allowed.get(module) != name for module, name in module_names.items())
                or sum(item["members"] for item in embeds) != row["skill_members"]):
            raise ValueError(f"inconsistent complete-agent skill snapshots: {archive}")
        if any(not re.fullmatch(r"[a-f0-9]{64}", item[key]) for item in embeds
               for key in ("archive_sha256", "manifest_sha256", "envelope_sha256")):
            raise ValueError(f"invalid complete-agent skill snapshot digest: {archive}")
        rows[identifier] = (row, provenance, embeds)
    actual = {name for name in files if name.startswith("jai-lite-agent-") and name.endswith(".zip")}
    if actual != {row[0]["archive"] for row in rows.values()}:
        raise ValueError("complete-agent catalogue omits checksum-owned archives")
    return rows


def _agent_record(value, files, mixed):
    row, provenance, embeds = value
    row = {key: item for key, item in row.items() if key not in ("export_provenance", "retained_skill_snapshots")}
    if mixed:
        row["export_provenance"] = provenance
    snapshots = []
    for item in embeds:
        stem = item["archive"].removesuffix(".zip")
        for suffix, key in ((".zip", "archive_sha256"), (".manifest.json", "manifest_sha256"),
                            (".envelope.json", "envelope_sha256")):
            if digest(files[stem + suffix]) != item[key]:
                snapshots.append(item)
                break
    if snapshots:
        row["retained_skill_snapshots"] = snapshots
    return row


def _coverage(rows, expected):
    counts = {key: Counter() for key in expected}
    for row, _, commands in rows.values():
        counts["role"].update(row["roles"].keys())
        counts["workflow"].update(row["workflows"].keys())
        counts["skill"].update(row["source_skills"])
        counts["guard"].update(row["guards"])
        counts["command"].update(commands.keys())
        counts["knowledge"].update(f"{role}:{section}" for role, sections in row["scoped_knowledge"].items()
                                   for section in sections)
    return {key: {"expected": expected[key], "covered": len(values), "copies": sum(values.values()),
                  "duplicated": {item: count for item, count in sorted(values.items()) if count > 1}}
            for key, values in counts.items()}


def _merge_collection(checksums, old, new, modified=()):
    """Combine verified version/platform outputs into an honest cumulative catalogue.

    Package bytes and their sidecars remain exact builder outputs. In a local
    mixed-version-of-source collection, identify each row's original source
    rather than attributing untouched artifacts to the latest build.
    """
    from lite_modular import _catalogue_markdown
    import ir

    name = checksums.stem + ".catalogue.json"
    before, after = json.loads(old[name]), json.loads(new[name])
    for key in ("schema_version", "target", "release"):
        if before[key] != after[key]:
            raise ValueError(f"inconsistent existing Modular catalogue: {key}")
    expected_old = checksum_entries(checksums, old[checksums.name])
    prior_modules, current_modules = _module_rows(before, old, modified, expected_old), _module_rows(after, new)
    prior_agents, current_agents = _agent_rows(before, old, modified, expected_old), _agent_rows(after, new)
    for identifier in prior_agents.keys() & current_agents.keys():
        previous, current = prior_agents[identifier][0], current_agents[identifier][0]
        if (previous["application_id"] != current["application_id"] or previous["kind"] != current["kind"]
                or (current["kind"] == "selected" and previous["modules"] != current["modules"])):
            raise ValueError(f"complete-agent identity collision: {identifier}")
    rows, agents = prior_modules | current_modules, prior_agents | current_agents
    if len({value[0]["application_id"] for value in agents.values()}) != len(agents):
        raise ValueError("complete-agent application identity collision")
    current_provenance = {key: after[key] for key in _PROVENANCE}
    mixed = any(value[1] != current_provenance for value in (*rows.values(), *agents.values()))
    catalogue = dict(after)
    catalogue["areas"] = before["areas"] | after["areas"]
    catalogue["modules"] = [value[0] | {"export_provenance": value[1]} if mixed else
                            {key: item for key, item in value[0].items() if key != "export_provenance"}
                            for _, value in sorted(rows.items())]
    files = old | new
    if agents:
        catalogue["agents"] = [_agent_record(value, files, mixed) for _, value in sorted(agents.items())]
    complete = after["complete_family"] or (before["complete_family"] and not mixed)
    if "module_inventory" in after:
        complete = set(rows) == set(after["module_inventory"])
    catalogue["complete_family"] = complete and not mixed
    expected = {key: item["expected"] if not mixed else None for key, item in after["coverage"].items()}
    catalogue["coverage"] = _coverage(rows, expected)
    if mixed:
        catalogue["mixed_provenance"] = True
        catalogue.update(dict.fromkeys(_PROVENANCE))
    files.pop(checksums.name)
    if after["target"] == "copilot" and (complete or checksums.stem + ".agents.md" in old):
        # The guide lists manual skill combinations; regenerate its capacity
        # metrics from the complete set of retained and refreshed skills.
        from lite_copilot_config import build_configs

        guide = checksums.stem + ".agents.md"
        files[guide] = build_configs(catalogue | {"complete_family": True})[guide]
    files[name] = ir.encode(catalogue)
    markdown = _catalogue_markdown(catalogue)
    retained = [row["archive"] for row in catalogue.get("agents", []) if row.get("retained_skill_snapshots")]
    if retained:
        markdown += ("\n## Retained complete agent snapshots\n\nThese app ZIPs embed an earlier verified skill "
                     "snapshot. Their sidecars identify the embedded resources. Export the corresponding agent "
                     "selection again to refresh it.\n\n" + "\n".join(f"- `{name}`" for name in retained) + "\n").encode()
    if mixed:
        lines = markdown.splitlines(keepends=True)
        lines[1:1] = [b"\nThis local collection includes multiple source snapshots. See the JSON catalogue for "
                      b"per-package provenance.\n"]
        markdown = b"".join(lines)
    files[checksums.stem + ".catalogue.md"] = markdown
    files[checksums.name] = _checksums(files)
    return files


def _plan(destination, files, force):
    checksums, = (Path(name) for name in files if CHECKSUMS.fullmatch(name))
    entries = checksum_entries(checksums, files[checksums.name])
    if set(entries) | {checksums.name} != files.keys() or any(digest(files[name]) != value for name, value in entries.items()):
        raise ValueError("builder output differs from its Modular checksums")
    if os.path.lexists(destination) and not destination.is_dir():
        raise FileExistsError(f"export destination is not a directory: {destination}")
    old, forced = _owned_collection(destination, checksums, files, force)
    if old:
        files = _merge_collection(checksums, old, files, forced)
    changed = {}
    for name, data in files.items():
        path = destination / name
        if name in old:
            if old[name] == data:
                print(f"Unchanged: {path}")
                continue
            print(f"{'Back up and replace' if name in forced else 'Replace'}: {path}")
        elif os.path.lexists(path):
            if not force:
                raise FileExistsError(f"unowned artifact {path}")
            try:
                old[name] = _read(path)
            except (OSError, ValueError) as error:
                raise FileExistsError(f"unsafe unowned artifact {path}") from error
            forced.add(name)
            print(f"Back up and replace unowned artifact: {path}")
        else:
            print(f"Add: {path}")
        changed[name] = data
    return files, old, changed, forced


def _transaction_path(destination):
    return destination.parent / f".{destination.name}.jai-modular-transaction"


def _sync(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _transaction_state(destination, transaction):
    """Validate the recoverable journal and identify each destination file state."""
    if transaction.is_symlink() or not transaction.is_dir():
        raise ValueError(f"unsafe interrupted-export location: {transaction}")
    journal = json.loads(_read(transaction / "journal.json", 1024 * 1024))
    if (journal["schema"] != "jai-lite-modular-transaction/1" or journal["destination"] != destination.name
            or not isinstance(journal["changes"], dict) or not journal["changes"]):
        raise ValueError("invalid interrupted-export journal")
    checksum = Path(journal["checksum"])
    if checksum.name != str(checksum) or not CHECKSUMS.fullmatch(checksum.name):
        raise ValueError("invalid interrupted-export checksum name")
    staged = transaction / "new"
    backups = transaction / "old"
    if staged.is_symlink() or backups.is_symlink() or not staged.is_dir() or not backups.is_dir():
        raise ValueError("unsafe interrupted-export resources")
    raw = _read(staged / checksum.name, 1024 * 1024)
    expected = checksum_entries(checksum, raw) | {checksum.name: digest(raw)}
    changes = journal["changes"]
    if not changes.keys() <= expected.keys():
        raise ValueError("interrupted-export journal contains unowned paths")
    expected_backups = set()
    states = {}
    for name, row in changes.items():
        before, after = row["before"], row["after"]
        if after != expected[name] or digest(_read(staged / name)) != after:
            raise ValueError(f"invalid interrupted-export staged bytes: {name}")
        if before is not None:
            if not re.fullmatch(r"[a-f0-9]{64}", before) or digest(_read(backups / name)) != before:
                raise ValueError(f"invalid interrupted-export rollback bytes: {name}")
            expected_backups.add(name)
        path = destination / name
        actual = digest(_read(path)) if os.path.lexists(path) else None
        if actual not in (before, after):
            raise FileExistsError(f"artifact changed since interrupted export: {path}")
        states[name] = actual
    if ({item.name for item in staged.iterdir()} != changes.keys() | {checksum.name}
            or {item.name for item in backups.iterdir()} != expected_backups
            or not {item.name for item in transaction.iterdir()} <= {"new", "old", "journal.json", "publish"}):
        raise ValueError("unexpected interrupted-export resources")
    return changes, states


def _replace_staged(source, destination, temporary):
    # Retain staged/rollback bytes through interruptions of atomic replacement.
    if os.path.lexists(temporary):
        temporary.unlink()
    os.link(source, temporary, follow_symlinks=False)
    os.replace(temporary, destination)


def _finish_transaction(transaction):
    # Retire atomically so termination during scratch cleanup cannot leave
    # a partially deleted journal blocking a subsequent operation.
    with tempfile.TemporaryDirectory(prefix=".jai-lite-modular-retired-", dir=transaction.parent) as retired:
        transaction.replace(retired)
        _sync(transaction.parent)


def _recover(destination, *, dry_run=False, rollback=False):
    transaction = _transaction_path(destination)
    if not os.path.lexists(transaction):
        return
    if dry_run:
        raise FileExistsError(f"interrupted export at {transaction}; rerun without --dry-run to recover")
    if destination.is_symlink() or not destination.is_dir():
        raise ValueError(f"interrupted export destination is no longer a real directory: {destination}")
    changes, states = _transaction_state(destination, transaction)
    if rollback or any(states[name] != row["after"] for name, row in changes.items()):
        for name, row in reversed(list(changes.items())):
            if states[name] == row["before"]:
                continue
            path = destination / name
            if row["before"] is None:
                path.unlink()
            else:
                _replace_staged(transaction / "old" / name, path, transaction / "publish")
        print(f"Restored previous export after interrupted publication: {destination}")
    else:
        print(f"Recovered completed export publication: {destination}")
    _sync(destination)
    # Only the identified, validated transaction scratch directory is removed.
    _finish_transaction(transaction)


def _publish(destination, files, old, changed, forced, atomic_write):
    if not changed:
        return
    with tempfile.TemporaryDirectory(prefix=".jai-lite-modular-", dir=destination.parent) as stage:
        stage = Path(stage)
        staged = stage / "new"
        staged.mkdir(mode=0o700)
        for name, data in changed.items():
            atomic_write(staged / name, data)
            if _read(staged / name) != data:
                raise ValueError(f"Checksum verification failed for {name}")
        if not destination.exists():
            destination.mkdir(mode=0o700)
            try:
                staged.replace(destination)
            except BaseException:
                destination.rmdir()
                raise
            return
        backups = stage / "old"
        backups.mkdir(mode=0o700)
        for name in changed:
            path = destination / name
            if name in old:
                # Preserve the old inode for rollback, including its original
                # modification time and permissions.
                os.link(path, backups / name, follow_symlinks=False)
                if _read(backups / name) != old[name]:
                    raise FileExistsError(f"managed artifact changed during export: {path}")
            elif os.path.lexists(path):
                raise FileExistsError(f"unowned artifact appeared during export: {path}")
        if forced:
            backup_stage = stage / "backup"
            backup_stage.mkdir(mode=0o700)
            for name in sorted(forced):
                atomic_write(backup_stage / name, old[name])
                if _read(backup_stage / name) != old[name]:
                    raise ValueError(f"Checksum verification failed for backup {name}")
            backup = Path(tempfile.mkdtemp(prefix=f".{destination.name}.jai-modular-backup-", dir=destination.parent))
            backup_stage.replace(backup)
            print(f"Local conflicts backed up to: {backup}")
        checksum, = (name for name in files if CHECKSUMS.fullmatch(name))
        if checksum not in changed:
            atomic_write(staged / checksum, files[checksum])
            if _read(staged / checksum) != files[checksum]:
                raise ValueError(f"Checksum verification failed for {checksum}")
        ordered = sorted(changed, key=lambda value: (value.endswith(".sha256"), value))
        journal = {"schema": "jai-lite-modular-transaction/1", "destination": destination.name,
                   "checksum": checksum, "changes": {name: {"before": digest(old[name]) if name in old else None,
                                                             "after": digest(changed[name])} for name in ordered}}
        journal_bytes = json.dumps(journal).encode("utf-8")
        atomic_write(stage / "journal.json", journal_bytes)
        if _read(stage / "journal.json") != journal_bytes:
            raise ValueError("Checksum verification failed for export journal")
        for folder in (backups, staged):
            for path in folder.iterdir():
                _sync(path)
            _sync(folder)
        _sync(stage / "journal.json")
        _sync(stage)
        transaction = _transaction_path(destination)
        if os.path.lexists(transaction):
            raise FileExistsError(f"interrupted export transaction already exists: {transaction}")
        # Publish the complete prepared journal before changing any destination
        # name. This permits recovery after process termination as well as an
        # exception raised during ordinary publication.
        stage.rename(transaction)
        _sync(destination.parent)
        try:
            for name in ordered:
                path = destination / name
                source = transaction / "new" / name
                if name in old:
                    if (not os.path.samestat(path.lstat(), (transaction / "old" / name).lstat())
                            or _read(path) != old[name]):
                        raise FileExistsError(f"managed artifact changed during export: {path}")
                    _replace_staged(source, path, transaction / "publish")
                else:
                    # No overwrite race when publishing a newly owned name.
                    os.link(source, path, follow_symlinks=False)
            _sync(destination)
        except BaseException:
            _recover(destination, rollback=True)
            raise
        _finish_transaction(transaction)


def export_collection(destination, files, *, dry_run, atomic_write, force=False):
    """Validate and publish an incremental flat collection under its exporter lock."""
    with export_lock(destination, dry_run=dry_run) as destination:
        _recover(destination, dry_run=dry_run)
        files, old, changed, forced = _plan(destination, files, force)
        if not dry_run:
            _publish(destination, files, old, changed, forced, atomic_write)
        return files
