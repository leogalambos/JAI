# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise deterministic wrapping and variant isolation for read-only downloads."""

from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

import pytest

from scripts.assemble_read_only_download import assemble, main


_VERSION = "26.12.3"
_ZIP = f"jai-read-only-mcp-{_VERSION}-chatgpt.zip"
_DOWNLOAD = f"jai-read-only-{_VERSION}-chatgpt.zip"
_LEGACY_ZIP = f"jai-chatgpt-mcp-{_VERSION}.zip"


def _checksums(export):
    (export / "SHA256SUMS").write_text("".join(
        f"{sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
        for path in sorted(export.iterdir()) if path.name != "SHA256SUMS"), encoding="ascii")


@pytest.fixture
def export(tmp_path):
    root = tmp_path / "verified read-only export"
    root.mkdir()
    with ZipFile(root / _ZIP, "w") as archive:
        archive.writestr("LICENSE", "Fixture licence notice")
    manifest = json.dumps({"release": _VERSION, "host": "chatgpt", "surface": "work", "profile": "B-read"})
    (root / "manifest.json").write_text(manifest, encoding="utf-8")
    (root / "envelope.json").write_text(json.dumps({
        "artifact_digest": sha256((root / _ZIP).read_bytes()).hexdigest(),
        "manifest_sha256": sha256(manifest.encode("utf-8")).hexdigest(),
    }), encoding="utf-8")
    (root / "sbom.cdx.json").write_text("{}", encoding="utf-8")
    _checksums(root)
    return root


def test_read_only_download_is_reproducible_across_input_mtimes(export, tmp_path):
    """The pipeline wrapper preserves members and ignores source file timestamps."""
    first = tmp_path / _DOWNLOAD
    second = tmp_path / "new"
    second.mkdir()
    assert main(["--export-dir", str(export), "--output", str(first)]) == 0
    for path in export.iterdir():
        os.utime(path, (1_500_000_000, 1_500_000_000))
    assemble(export, second / _DOWNLOAD)
    assert first.read_bytes() == (second / _DOWNLOAD).read_bytes()
    with ZipFile(first) as wrapper:
        assert wrapper.namelist() == sorted(path.name for path in export.iterdir())
        assert all(wrapper.read(path.name) == path.read_bytes() for path in export.iterdir())


def test_read_only_download_refuses_collision_and_mixed_variants(export, tmp_path):
    """The wrapper cannot replace existing files or mix two private export sets."""
    output = tmp_path / _DOWNLOAD
    output.write_bytes(b"reviewed download")
    with pytest.raises(FileExistsError):
        assemble(export, output)
    assert output.read_bytes() == b"reviewed download"
    (export / f"jai-persistent-workflow-management-{_VERSION}-chatgpt.zip").write_bytes(b"separate product")
    with pytest.raises(ValueError, match="exactly the read-only ZIP"):
        assemble(export, output)
    assert output.read_bytes() == b"reviewed download"


def test_read_only_download_refuses_stale_and_wrong_version_inputs(export, tmp_path):
    """A modified SBOM or a different release version yields no output."""
    output = tmp_path / _DOWNLOAD
    (export / "sbom.cdx.json").write_text('{"changed":true}', encoding="utf-8")
    assert _ZIP in {path.name for path in export.iterdir()}
    with pytest.raises(ValueError, match="SHA256SUMS"):
        assemble(export, output)
    other = tmp_path / "jai-read-only-26.12.2-chatgpt.zip"
    with pytest.raises(ValueError, match="exactly the read-only ZIP"):
        assemble(export, other)
    assert not output.exists() and not other.exists()


def test_legacy_inner_is_verified_and_rebound_without_changing_content(export, tmp_path):
    """The new wrapper has one current inner filename and retains the old export intact."""
    current = tmp_path / "current"
    current.mkdir()
    assemble(export, current / _DOWNLOAD)
    (export / _ZIP).rename(export / _LEGACY_ZIP)
    _checksums(export)
    original = {path.name: path.read_bytes() for path in export.iterdir()}
    output = tmp_path / _DOWNLOAD
    assemble(export, output)
    assert output.read_bytes() == (current / _DOWNLOAD).read_bytes()
    assert {path.name: path.read_bytes() for path in export.iterdir()} == original
    with ZipFile(output) as wrapper:
        assert _ZIP in wrapper.namelist() and _LEGACY_ZIP not in wrapper.namelist()
        assert wrapper.read(_ZIP) == original[_LEGACY_ZIP]
        for sidecar in ("manifest.json", "envelope.json", "sbom.cdx.json"):
            assert wrapper.read(sidecar) == original[sidecar]
        assert wrapper.read("SHA256SUMS") == original["SHA256SUMS"].replace(
            _LEGACY_ZIP.encode("ascii"), _ZIP.encode("ascii"))


def test_legacy_wrapper_rejects_mixed_names_and_wrong_checksum(export, tmp_path):
    """Historical filename compatibility never permits duplicate inputs or stale pins."""
    output = tmp_path / _DOWNLOAD
    historical = export / _LEGACY_ZIP
    current = export / _ZIP
    historical.write_bytes(current.read_bytes())
    with pytest.raises(ValueError, match="exactly the read-only ZIP"):
        assemble(export, output)
    current.unlink()
    with pytest.raises(ValueError, match="SHA256SUMS"):
        assemble(export, output)
    with pytest.raises(ValueError, match="download filename"):
        assemble(export, tmp_path / f"jai-chatgpt-read-only-{_VERSION}.zip")
    assert not output.exists()
