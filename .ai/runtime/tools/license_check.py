#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Validate licensing of release-owned sources, excluding private workspace inputs.

The release packager owns the traversal policy: INBOX and generated/private trees
are pruned before descent. In a Git checkout, only indexed source paths intersecting
that release inventory are checked; untracked and ignored workspace output is
never a header-policy input. Git-less artifacts retain filesystem inventory.
This gate does not license or inspect private inputs.
"""
import importlib.util
from pathlib import Path
import os
import re
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[3]
SPDX='SPDX-License-Identifier: BSD-4-Clause'
COPY='Copyright (c) 2026 Leo Galambos and the Egothor team'
FULL_SENTENCE='Redistribution and use in source and binary forms'
# Notice lines can use block-comment endings or quoted YAML metadata.
_NOTICE_END = r'\s*(?:\*/|-->|#\}|",?)?\s*$'
_SPDX_NOTICE = re.compile(re.escape(SPDX) + _NOTICE_END, re.MULTILINE)
_COPY_NOTICE = re.compile(
    r'Copyright \(c\) [0-9]{4}(?:[-–][0-9]{4})? Leo Galambos and the Egothor team'
    + _NOTICE_END, re.MULTILINE)
_SOURCE_SUFFIXES = frozenset({
    '.py', '.sh', '.cmd', '.ps1', '.js', '.mjs', '.cjs', '.ts', '.tsx', '.mts',
    '.yaml', '.yml', '.ini', '.css', '.html', '.sql', '.lua', '.tex', '.xsd',
})
_THIRD_PARTY = ('.ai/runtime/ea/vendor/archimate-3.2/',
                'apps/fabric-explorer/desktop/vendor/sigma/')

def _distribution_files(root):
    spec = importlib.util.spec_from_file_location(
        '_jai_license_release_bundle', Path(__file__).with_name('release_bundle.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    root = Path(root)
    marker = root / '.git'
    if not marker.exists() and not marker.is_symlink():
        return module.files(root)
    if marker.is_symlink() or not (marker.is_dir() or marker.is_file()):
        raise ValueError('source checkout Git marker must be a regular file or directory')
    location = subprocess.run(['git', '-C', str(root), 'rev-parse', '--show-toplevel'],
                              capture_output=True)
    if (location.returncode or not location.stdout
            or Path(os.fsdecode(location.stdout).rstrip('\n')).resolve() != root.resolve()):
        raise ValueError('source checkout Git root could not be verified')
    inventory = subprocess.run(['git', '-C', str(root), 'ls-files', '--cached', '-z'],
                               capture_output=True)
    if inventory.returncode or (inventory.stdout and not inventory.stdout.endswith(b'\0')):
        raise ValueError('source checkout tracked inventory could not be read')
    tracked = set()
    for raw in inventory.stdout.split(b'\0'):
        if not raw:
            continue
        name = os.fsdecode(raw)
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('source checkout tracked inventory contains an unsafe path')
        tracked.add(relative.as_posix())
    return (path for path in module.files(root)
            if path.relative_to(root).as_posix() in tracked)

def check(root=ROOT):
    """Return policy violations for the root licence and packaged source files.

    Args:
        root: Existing release source directory. A root-owned .git directory or
            worktree marker selects tracked checkout sources; a Git-less root
            selects artifact files without consulting an enclosing repository.
            Private inputs are not traversed; untracked source contents are not
            read in checkout mode. Root LICENSE remains mandatory in both modes.
    Returns:
        A list of diagnostics, empty when every applicable policy passes.
    Raises:
        OSError: If maintained input cannot be enumerated or read.
        ValueError: If the root is not a real distribution directory or its Git
            checkout marker, root identity or tracked inventory is invalid.
            A Git failure never falls back to archive scanning or success.
    """
    root = Path(root)
    if root.is_symlink():
        raise ValueError('release source root must not be a symbolic link')
    root = root.resolve()
    probs=[]; lic=root/'LICENSE'
    if not lic.is_file(): probs.append('root LICENSE missing')
    else:
        t=lic.read_text(encoding='utf-8')
        for token in ('BSD 4-Clause License','Egothor team','Leo Galambos','https://www.egothor.org',FULL_SENTENCE):
            if token not in t: probs.append(f'LICENSE missing {token!r}')
    for p in _distribution_files(root):
        rel=p.relative_to(root).as_posix()
        if rel in {'LICENSE','SBOM.spdx.json','PROVENANCE.json','COMPATIBILITY.json'}: continue
        if rel.startswith('.ai/') and p.suffix == '.md':
            if 'licence: internal-use' in p.read_text(encoding='utf-8',errors='replace'):
                probs.append(f'{rel}: stale internal-use licence metadata')
        # AI-consumed knowledge/prompt material intentionally avoids repetitive headers.
        if rel.startswith(('.ai/skills/', '.ai/agents/', '.ai/commands/')):
            txt=p.read_text(encoding='utf-8')
            if FULL_SENTENCE in txt: probs.append(f'{rel}: full license boilerplate must not consume AI context')
        if p.suffix in _SOURCE_SUFFIXES and not rel.startswith(_THIRD_PARTY):
            lines=p.read_text(encoding='utf-8',errors='replace').splitlines()
            head='\n'.join(lines[:8])
            if not _SPDX_NOTICE.search(head): probs.append(f'{rel}: compact SPDX header missing')
            if not _COPY_NOTICE.search(head): probs.append(f'{rel}: compact copyright header missing')
            if lines and any(line.startswith('#!') for line in lines[:8]):
                if not lines[0].startswith('#!'):
                    probs.append(f'{rel}: shebang must remain the first line')
    return probs

def main():
    """Print diagnostics for an optional CLI root and return zero only on success."""
    root=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT; p=check(root)
    [print('FAIL',x) for x in p]
    if not p: print('PASS BSD-4-Clause license policy: root full text + compact source headers + AI-context exemption')
    return 1 if p else 0
if __name__=='__main__': raise SystemExit(main())
