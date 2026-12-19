#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Assemble release metadata alongside a verified ChatGPT Work Lite export."""

from __future__ import annotations

import argparse
from datetime import datetime
from hashlib import file_digest, sha1, sha256
import json
from pathlib import Path
import re
import sys
from zipfile import BadZipFile, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.ai/setup/web'))
from distribution_naming import distribution_version

_SHA256 = re.compile(r"[a-f0-9]{64}")
_REVISION = re.compile(r"[a-f0-9]{40}|[a-f0-9]{64}")


def _json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _asset(path):
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    return {"name": path.name, "bytes": path.stat().st_size, "sha256": digest}


def _export(directory):
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("the export directory must be a real directory")
    contents = {path.name: path for path in directory.iterdir()}
    archives = [(name, version) for name in contents
                if (version := distribution_version('lite-complete', name)) is not None]
    if len(archives) != 1:
        raise ValueError("expected one versioned Lite ZIP")
    archive_name, version = archives[0]
    stem = archive_name.removesuffix('.zip')
    names = [f"{stem}.{suffix}" for suffix in ("zip", "manifest.json", "envelope.json")]
    if contents.keys() != {*names, "SHA256SUMS"} or any(
        path.is_symlink() or not path.is_file() for path in contents.values()
    ):
        raise ValueError("expected exactly four regular installer export files")
    assets = [_asset(contents[name]) for name in (*names, "SHA256SUMS")]
    checksums = "".join(f"{asset['sha256']}  {asset['name']}\n" for asset in assets[:3])
    if contents["SHA256SUMS"].read_bytes() != checksums.encode("ascii"):
        raise ValueError("SHA256SUMS does not match the installer export")
    manifest = json.loads(contents[names[1]].read_bytes())
    envelope = json.loads(contents[names[2]].read_bytes())
    if (envelope.get("artifact_digest"), envelope.get("manifest_sha256")) != (
        assets[0]["sha256"], assets[1]["sha256"],
    ):
        raise ValueError("the Lite envelope does not bind the archive and package manifest")
    if (manifest.get("release"), manifest.get("host"), manifest.get("surface"), manifest.get("profile")) != (
        version, "chatgpt", "work", "A",
    ):
        raise ValueError("expected a matching ChatGPT Work A Lite package manifest")
    if not (_REVISION.fullmatch(str(manifest.get("source_revision")))
            and _SHA256.fullmatch(str(manifest.get("source_digest")))
            and _SHA256.fullmatch(str(manifest.get("ir_sha256")))
            and manifest.get("source_state") in {"clean", "dirty"}):
        raise ValueError("expected checkout source revision and canonical provenance digests")
    return stem, version, manifest, assets


def _binding(zip_digest, qualified_zip_sha256, qualification_scope_sha256):
    if (qualified_zip_sha256 is None) != (qualification_scope_sha256 is None):
        raise ValueError("qualified ZIP and qualification scope SHA-256 must be supplied together")
    if qualified_zip_sha256 is None:
        return None
    if not (_SHA256.fullmatch(qualified_zip_sha256) and _SHA256.fullmatch(qualification_scope_sha256)):
        raise ValueError("expected lowercase SHA-256 digests for ZIP and qualification scope")
    if qualified_zip_sha256 != zip_digest:
        raise ValueError("export ZIP SHA-256 does not match the specified qualified ZIP")
    return qualification_scope_sha256


def _spdx(zip_path, zip_digest, version, manifest):
    package_files = {row["path"]: row for row in manifest["files"]}
    provider = manifest["provider_manifest"]
    package_files[provider["path"]] = {**provider, "license": "NOASSERTION"}
    files = []
    with ZipFile(zip_path) as bundle:
        members = sorted(bundle.namelist())
        if members != sorted(package_files):
            raise ValueError("ZIP members differ from the package manifest")
        # The deterministic ZIP timestamp also keeps the SPDX output reproducible.
        created = datetime(*bundle.getinfo(members[0]).date_time).isoformat() + "Z"
        for index, name in enumerate(members, 1):
            raw = bundle.read(name)
            actual_sha256 = sha256(raw).hexdigest()
            advertised = package_files[name]
            if actual_sha256 != advertised["sha256"]:
                raise ValueError(f"ZIP member checksum differs from the package manifest: {name}")
            license_id = advertised["license"]
            files.append({
                "SPDXID": f"SPDXRef-File-{index}",
                "fileName": f"./{name}",
                "checksums": [
                    {"algorithm": "SHA1", "checksumValue": sha1(raw, usedforsecurity=False).hexdigest()},
                    {"algorithm": "SHA256", "checksumValue": actual_sha256},
                ],
                "licenseConcluded": license_id,
                "licenseInfoInFiles": [license_id],
                "copyrightText": "NOASSERTION",
            })
    # SPDX 2.3 defines this package verification code over sorted file SHA-1 values.
    code = "".join(sorted(entry["checksums"][0]["checksumValue"] for entry in files)).encode("ascii")
    licenses = {row["licenseConcluded"] for row in files}
    return {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": zip_path.stem,
        "documentNamespace": f"https://www.egothor.org/spdx/{zip_path.stem}/{zip_digest}",
        "creationInfo": {"created": created, "creators": ["Tool: JAI prepare_lite_release.py"]},
        "packages": [{
            "SPDXID": "SPDXRef-Package",
            "name": "JAI ChatGPT Work Lite",
            "versionInfo": version,
            "packageFileName": zip_path.name,
            "downloadLocation": "NOASSERTION",
            "filesAnalyzed": True,
            "packageVerificationCode": {"packageVerificationCodeValue": sha1(code, usedforsecurity=False).hexdigest()},
            "checksums": [{"algorithm": "SHA256", "checksumValue": zip_digest}],
            "licenseDeclared": "BSD-4-Clause",
            "licenseConcluded": "NOASSERTION",
            "licenseInfoFromFiles": ["NOASSERTION"] if "NOASSERTION" in licenses else sorted(licenses),
            "copyrightText": "NOASSERTION",
        }],
        "files": files,
        "relationships": [
            {"spdxElementId": "SPDXRef-DOCUMENT", "relationshipType": "DESCRIBES",
             "relatedSpdxElement": "SPDXRef-Package"},
            *[{"spdxElementId": "SPDXRef-Package", "relationshipType": "CONTAINS",
               "relatedSpdxElement": row["SPDXID"]} for row in files],
        ],
    }


def _notes(stem, version):
    return f"""# JAI Lite for ChatGPT Work {version}

Use the private Markdown plugin to consult professional JAI roles and skills,
get advice, and draft workflow deliverables in an eligible ChatGPT Work workspace.
Use native JAI in Claude Code or Codex for governed execution, verification,
trusted records and accountable approval.

- After publication, download the versioned ZIP from **Assets** on the official
  GitHub Release and compare its checksum with `jai-release-{version}.sha256`.
- To inspect this build's verification files, place them beside the ZIP and run
  `sha256sum -c {stem}.sha256` to check the ZIP, package manifest and envelope.
- Upload the verified `{stem}.zip` as a private plugin in ChatGPT Work and
  select `jai-lite` from the skill picker.
- To build the plugin locally, run `./install.sh --export-chatgpt-lite` from
  the extracted universal archive. The default destination is
  `~/.ai/it-role-house/exports/chatgpt-lite/`. To override it, append a fresh
  directory with an existing parent. Verify the local export from its
  directory with `sha256sum -c SHA256SUMS`.
- Consult `{stem}.spdx.json` for the file inventory of the Lite ZIP.

[JAI Lite guide](https://github.com/leogalambos/JAI/blob/release@{version}/docs/getting-started/chatgpt-lite.md)
"""


def _write_release_metadata(directory, outputs):
    created = []
    try:
        for name, data in outputs.items():
            path = directory / name
            with path.open("xb") as stream:
                created.append(path)
                stream.write(data)
    except OSError:
        for path in created:
            path.unlink()
        raise


def _assemble(directory, qualified_zip_sha256, qualification_scope_sha256):
    stem, version, manifest, assets = _export(directory)
    zip_asset = assets[0]
    scope_sha256 = _binding(zip_asset["sha256"], qualified_zip_sha256, qualification_scope_sha256)
    assets.pop()  # The installer checksum is published under a versioned name.
    outputs = {
        f"{stem}.sha256": (directory / "SHA256SUMS").read_bytes(),
        f"{stem}.release-notes.md": _notes(stem, version).encode("utf-8"),
        f"{stem}.spdx.json": _json_bytes(
            _spdx(directory / zip_asset["name"], zip_asset["sha256"], version, manifest)
        ),
    }
    assets.extend({"name": name, "bytes": len(data), "sha256": sha256(data).hexdigest()}
                  for name, data in outputs.items())
    release_manifest = f"{stem}.release-manifest.json"
    outputs[release_manifest] = _json_bytes({
        "release": version,
        "scope_sha256": scope_sha256,
        "target_scope": {"host": "chatgpt", "surface": "work", "profile": "A", "mode": "markdown-only"},
        "provenance": {
            "baseline_revision": manifest["source_revision"],
            "source_state": manifest["source_state"],
            "canonical_source_sha256": manifest["source_digest"],
            "ir_sha256": manifest["ir_sha256"],
        },
        "qualification": {"status": "external-evidence-required"},
        "signature": {"status": "not-required"},
        "artifacts": sorted(assets, key=lambda asset: asset["name"]),
    })
    _write_release_metadata(directory, outputs)
    return release_manifest


def _verify(manifest_path, source_revision, *, source_state="clean"):
    suffix = ".release-manifest.json"
    stem = manifest_path.name.removesuffix(suffix)
    version = distribution_version('lite-complete', stem + '.zip')
    if manifest_path.name != stem + suffix or version is None or manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("expected a versioned Lite release manifest")
    manifest = json.loads(manifest_path.read_bytes())
    if manifest.get("release") != version:
        raise ValueError("release manifest version does not match its filename")
    if source_revision is not None:
        provenance = manifest["provenance"]
        if (not _REVISION.fullmatch(source_revision) or provenance["baseline_revision"] != source_revision
                or provenance["source_state"] != source_state):
            raise ValueError(f"the candidate must come from the selected {source_state} source revision")
    names = {f"{stem}.{suffix}" for suffix in (
        "zip", "manifest.json", "envelope.json", "sha256", "release-notes.md", "spdx.json"
    )}
    assets = manifest["artifacts"]
    if len(assets) != len(names) or {row["name"] for row in assets} != names:
        raise ValueError("release manifest must list the complete versioned asset set")
    for row in assets:
        path = manifest_path.parent / row["name"]
        if path.is_symlink() or not path.is_file() or _asset(path) != row:
            raise ValueError(f"release asset differs from manifest: {path.name}")


def main(argv: list[str] | None = None) -> int:
    """Assemble or verify the versioned files for a GitHub Release.

    Args:
        argv: Optional arguments selecting the export directory and the paired
            exact ZIP and external qualification scope digests.
    Returns:
        Zero after assembly or successful release asset verification.
    Raises:
        SystemExit: The export, scope binding or output destination is invalid.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--export-dir", type=Path)
    action.add_argument("--verify", type=Path, metavar="RELEASE_MANIFEST")
    parser.add_argument("--source-revision", help="require an exact clean source revision during verification")
    parser.add_argument("--qualified-zip-sha256")
    parser.add_argument("--qualification-scope-sha256")
    args = parser.parse_args(argv)
    if args.verify and (args.qualified_zip_sha256 is not None or args.qualification_scope_sha256 is not None):
        parser.error("qualification binding options require --export-dir")
    if args.export_dir and args.source_revision is not None:
        parser.error("--source-revision requires --verify")
    try:
        if args.verify:
            _verify(args.verify, args.source_revision)
            print(f"Verified the Lite release assets listed in {args.verify}")
            return 0
        manifest_name = _assemble(args.export_dir, args.qualified_zip_sha256, args.qualification_scope_sha256)
    except (AttributeError, BadZipFile, KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(1, f"Lite release metadata rejected: {error}\n")
    print(args.export_dir / manifest_name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
