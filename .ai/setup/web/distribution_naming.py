# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Names for platform-specific portable installation distributions."""

import argparse
import re


_IDENTIFIER = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_VERSION = re.compile(r"[0-9]{2}\.(?:0[1-9]|1[0-2])\.[0-9]+")
_PLATFORM = re.compile(r"[a-z0-9]+")
_DISTRIBUTIONS = {
    "lite-complete": ("jai-lite-complete", None, "jai-chatgpt-lite"),
    "read-only": ("jai-read-only", None, "jai-chatgpt-read-only"),
    "read-only-mcp": ("jai-read-only-mcp", None, "jai-chatgpt-mcp"),
    "persistent-workflow-management": ("jai-persistent-workflow-management", None, "jai-persistent-workflow-management"),
    "governed-workflow-execution": ("jai-governed-workflow-execution", None, "jai-governed-workflow-execution"),
    "governed-workflow-execution-preview": ("jai-governed-workflow-execution", "preview", "jai-governed-workflow-execution-preview"),
}


def platform_stem(product, version, platform, *, module=None, status=None):
    """Return the canonical platform-specific distribution stem.

    Args:
        product: Portable lowercase product identifier.
        version: JAI release version in YY.MM.patch form.
        platform: Single lowercase platform name.
        module: Optional stable product module identifier.
        status: Optional distribution status, such as development.
    Returns:
        Product, optional module, version, optional status and platform joined
        by hyphens, suitable as the common stem of a ZIP and its sidecars.
    Raises:
        ValueError: A filename component is not a valid portable identifier.
    """
    identifiers = [value for value in (product, module, status) if value is not None]
    if (product is None or any(not isinstance(value, str) or not _IDENTIFIER.fullmatch(value)
                               for value in identifiers)
            or not isinstance(version, str) or not _VERSION.fullmatch(version)
            or not isinstance(platform, str) or not _PLATFORM.fullmatch(platform)):
        raise ValueError("invalid platform distribution filename component")
    return "-".join(value for value in (product, module, version, status, platform) if value is not None)


def platform_archive_name(product, version, platform, *, module=None, status=None):
    """Return the canonical ZIP filename for a platform-specific distribution.

    Args:
        product: Portable lowercase product identifier.
        version: JAI release version in YY.MM.patch form.
        platform: Single lowercase platform name.
        module: Optional stable product module identifier.
        status: Optional distribution status, such as development.
    Returns:
        Canonical stem with the final platform component followed by .zip.
    Raises:
        ValueError: A filename component is not a valid portable identifier.
    """
    return platform_stem(product, version, platform, module=module, status=status) + ".zip"


def distribution_filename(family, version, *, legacy=False):
    """Return a registered ChatGPT distribution filename for an exact release.

    Args:
        family: Stable distribution family, including the read-only outer and
            inner distributions as separate families.
        version: JAI release version in YY.MM.patch form.
        legacy: Select the original published name for historical reads only.
    Returns:
        Exact ZIP filename using the common platform suffix by default.
    Raises:
        ValueError: Unknown distribution family or invalid release version.
    """
    if family not in _DISTRIBUTIONS:
        raise ValueError("unknown platform distribution family")
    product, status, legacy_product = _DISTRIBUTIONS[family]
    current = platform_archive_name(product, version, "chatgpt", status=status)
    return f"{legacy_product}-{version}.zip" if legacy else current


def distribution_version(family, filename, *, allow_legacy=True):
    """Read a complete registered ZIP basename and recover its release version.

    Args:
        family: Stable distribution family as used by distribution_filename.
        filename: Complete archive basename, with no directory components.
        allow_legacy: Permit the exact historical filename for this family.
    Returns:
        Matching release version, or None for a different or malformed name.
    Raises:
        ValueError: Unknown distribution family.
    """
    if family not in _DISTRIBUTIONS:
        raise ValueError("unknown platform distribution family")
    match = _VERSION.search(filename) if isinstance(filename, str) else None
    if match:
        version = match.group()
        if filename == distribution_filename(family, version):
            return version
        if allow_legacy and filename == distribution_filename(family, version, legacy=True):
            return version
    return None


def main(argv=None):
    """Print the canonical archive basename for shell export and release commands.

    Args:
        argv: Optional family and version command-line arguments.
    Raises:
        SystemExit: Unsupported family or malformed release version.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=sorted(_DISTRIBUTIONS))
    parser.add_argument("version")
    args = parser.parse_args(argv)
    try:
        print(distribution_filename(args.family, args.version))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
