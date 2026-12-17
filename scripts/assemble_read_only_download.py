#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Wrap a verified read-only export in the deterministic public download ZIP."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))

from packaging_archive import _zip


_DOWNLOAD = re.compile(r"jai-chatgpt-read-only-([0-9]{2}\.(?:0[1-9]|1[0-2])\.[0-9]+)\.zip")


def assemble(export_dir: Path, output: Path) -> None:
    """Create the public download from one exact, canonically verified installer export.

    Args:
        export_dir: Trusted local export directory containing the ZIP and sidecars.
        output: New path named for the same read-only release version.
    Raises:
        ValueError: Unexpected files, version metadata or checksum mismatch.
        OSError: An input cannot be read or the output cannot be created exclusively.
    """
    match = _DOWNLOAD.fullmatch(output.name)
    if match is None:
        raise ValueError("the read-only download filename must include its release version")
    version = match[1]
    archive = f"jai-chatgpt-mcp-{version}.zip"
    names = {archive, "SHA256SUMS", "manifest.json", "envelope.json", "sbom.cdx.json"}
    if export_dir.is_symlink() or not export_dir.is_dir():
        raise ValueError("the export directory must be a real directory")
    inputs = {path.name: path for path in export_dir.iterdir()}
    if inputs.keys() != names or any(path.is_symlink() or not path.is_file() for path in inputs.values()):
        raise ValueError("expected exactly the read-only ZIP and its regular sidecar files")
    data = {name: path.read_bytes() for name, path in inputs.items()}
    digests = {name: sha256(data[name]).hexdigest() for name in sorted(names - {"SHA256SUMS"})}
    checksums = "".join(f"{digest}  {name}\n" for name, digest in digests.items()).encode("ascii")
    if data["SHA256SUMS"] != checksums:
        raise ValueError("SHA256SUMS differs from the installer export")
    manifest = json.loads(data["manifest.json"])
    envelope = json.loads(data["envelope.json"])
    if (type(manifest) is not dict or type(envelope) is not dict
            or (manifest.get("release"), manifest.get("host"), manifest.get("surface"), manifest.get("profile"))
            != (version, "chatgpt", "work", "B-read")
            or envelope.get("artifact_digest") != digests[archive]
            or envelope.get("manifest_sha256") != digests["manifest.json"]):
        raise ValueError("the envelope and manifest must identify the exact read-only package")
    result = _zip(data)
    with output.open("xb") as stream:
        stream.write(result)


def main(argv=None) -> int:
    """Write one release download from argv or the command-line arguments.

    Return zero on success or exit with status one on an invalid export.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        assemble(args.export_dir, args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Could not assemble the read-only download: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
