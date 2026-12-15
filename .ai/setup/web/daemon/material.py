# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Validate bounded untrusted artifact bytes for local quarantine."""

import base64
import hashlib
from io import BytesIO
import json
import math
import re
import stat
import struct
import unicodedata
import zipfile
import zlib

MAX_ARTIFACT_BYTES = 256 * 1024
MAX_ARTIFACT_BASE64 = 4 * ((MAX_ARTIFACT_BYTES + 2) // 3)
MAX_ARCHIVE_MEMBERS = 64
MAX_ARCHIVE_EXPANDED_BYTES = 1024 * 1024
MAX_ARCHIVE_RATIO = 100
MAX_JSON_DEPTH = 64
ARTIFACT_MEDIA_TYPES = frozenset({"text/plain", "application/json", "application/zip"})

_HEX_SHA256 = re.compile(r"[0-9a-f]{64}")
_ZIP_HEADER = struct.Struct("<4s5H3I2H")
_RESERVED_NAMES = frozenset({
    "CON", "PRN", "AUX", "NUL",
    *(f"{family}{number}" for family in ("COM", "LPT") for number in range(1, 10)),
})


def _json_pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Duplicate JSON member")
        key.encode("utf-8")
        value[key] = item
    return value


def _json_number(token):
    number = float(token)
    if not math.isfinite(number):
        raise ValueError("Nonfinite JSON number")
    return number


def _json_depth(text):
    # Bound containers before invoking the parser, including on runtimes that
    # have a higher recursion limit or parse nested arrays on the heap.
    depth, quoted, escaped = 0, False, False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise ValueError("JSON nesting exceeds limit")
        elif char in "]}":
            depth -= 1
            if depth < 0:
                raise ValueError("Unexpected JSON container end")


def _json_text(text):
    _json_depth(text)
    value = json.loads(text, object_pairs_hook=_json_pairs, parse_float=_json_number, parse_constant=_json_number)
    # Strict UTF-8 on the wire still permits an escaped lone surrogate in JSON.
    json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")


def _portable_path(path):
    normalized = unicodedata.normalize("NFKC", path)
    parts = normalized.split("/")
    if (len(path.encode("utf-8")) > 240 or normalized.count("/") != path.count("/")
            or any(char in normalized for char in '\\:<>"|?*')
            or any(unicodedata.category(char).startswith("C") for char in normalized)
            or any(part in {"", ".", ".."} or part.rstrip(" .") != part
                   or part.split(".")[0].upper() in _RESERVED_NAMES for part in parts)):
        raise ValueError("Unsafe ZIP member")
    return normalized.casefold()


def _member_bytes(raw, member):
    # ZipExtFile clips a stream to its declared uncompressed length. Check the
    # actual deflate end and byte count so false size metadata cannot hide expansion.
    header = _ZIP_HEADER.unpack_from(raw, member.header_offset)
    if header[2:4] != (member.flag_bits, member.compress_type):
        raise ValueError("Inconsistent ZIP member metadata")
    start = member.header_offset + _ZIP_HEADER.size + header[-2] + header[-1]
    packed = raw[start:start + member.compress_size]
    if member.compress_type == zipfile.ZIP_DEFLATED:
        decoder = zlib.decompressobj(-15)
        unpacked = decoder.decompress(packed, member.file_size + 1)
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
            raise ValueError("ZIP member expands beyond its declared length")
    else:
        unpacked = packed
    if len(unpacked) != member.file_size or zlib.crc32(unpacked) != member.CRC:
        raise ValueError("ZIP member integrity mismatch")


def _archive_bytes(raw):
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        members = archive.infolist()
        if not 0 < len(members) <= MAX_ARCHIVE_MEMBERS:
            raise ValueError("ZIP member count exceeds limits")
        if sum(member.file_size for member in members) > MAX_ARCHIVE_EXPANDED_BYTES:
            raise ValueError("ZIP expansion exceeds limit")

        files = set()
        directories = {}
        for member in members:
            # orig_filename retains embedded NULs stripped from filename by zipfile.
            path = member.orig_filename
            key = _portable_path(path)
            mode = stat.S_IFMT(member.external_attr >> 16)
            if (member.flag_bits & ~0x80e or member.is_dir() or member.external_attr & 0x10
                    or mode not in {0, stat.S_IFREG} or key in files or key in directories
                    or member.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
                    or member.file_size > MAX_ARCHIVE_RATIO * max(1, member.compress_size)):
                raise ValueError("Unsupported or unsafe ZIP member")
            files.add(key)
            parts = path.split("/")
            for depth in range(1, len(parts)):
                directory = "/".join(parts[:depth])
                directory_key = _portable_path(directory)
                if directory_key in files or directories.setdefault(directory_key, directory) != directory:
                    raise ValueError("Conflicting ZIP paths")

            # The standard reader checks local name consistency and member overlap.
            with archive.open(member):
                _member_bytes(raw, member)


def validate_artifact(payload: dict) -> bytes:
    """Return exact bytes from a bounded artifact input for quarantine.

    Args:
        payload: Closed mapping with canonical base64 content, an allowed media
            type, and its lowercase SHA-256 digest. JSON nesting is bounded.
    Returns:
        Decoded bytes after digest, type and archive integrity checks.
    Raises:
        ValueError: Invalid, oversized, mismatched or unsafe content. Messages
            omit input text and filenames.
    """
    if type(payload) is not dict or set(payload) != {"content", "media_type", "sha256"}:
        raise ValueError("Invalid artifact fields")
    encoded, media, digest = (payload[field] for field in ("content", "media_type", "sha256"))
    if (type(encoded) is not str or len(encoded) > MAX_ARTIFACT_BASE64
            or type(media) is not str or media not in ARTIFACT_MEDIA_TYPES
            or type(digest) is not str or not _HEX_SHA256.fullmatch(digest)):
        raise ValueError("Invalid artifact type, size or digest")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except ValueError:
        raise ValueError("Invalid artifact encoding") from None
    if not 0 < len(raw) <= MAX_ARTIFACT_BYTES or base64.b64encode(raw).decode("ascii") != encoded:
        raise ValueError("Invalid artifact encoding or size")
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Artifact digest mismatch")

    try:
        if media == "application/zip":
            _archive_bytes(raw)
        else:
            text = raw.decode("utf-8")
            if "\x00" in text:
                raise ValueError("NUL in text artifact")
            if media == "application/json":
                _json_text(text)
    except (ValueError, RuntimeError, zipfile.BadZipFile, struct.error, zlib.error):
        raise ValueError("Malformed or unsafe artifact content") from None
    return raw
