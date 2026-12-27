# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify Copilot-specific import constraints and deterministic relocation."""

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/setup/web'))

import ir
import adapters.copilot as copilot
from routing import route


@pytest.fixture
def skill():
    """Minimal complete route catalogue with one independent reference link."""
    index = ir.encode({"schema_version": route.INDEX, "source_sha256": "0" * 64,
                       "ir_sha256": "1" * 64, "entries": {"role": {}, "workflow": {}, "skill": {}},
                       "categories": {}, "guards": {}, "profiles": {}, "commands": {}})
    manifest = ir.encode({"schema_version": route.MANIFEST, "source_sha256": "0" * 64,
                          "ir_sha256": "1" * 64, "policy_sha256": "2" * 64,
                          "files": {"index.json": {"bytes": len(index), "sha256": ir._sha(index)}}})
    members = {"SKILL.md": b"---\nname: example\ndescription: Example.\n---\n\n[Reference](references/roles/example.md)\n",
               "LICENSE.txt": (ROOT / 'LICENSE').read_bytes(),
               "references/catalogue/index.json": index,
               "references/catalogue/manifest.json": manifest,
               "references/roles/example.md": b"# Example\n"}
    adapter = copilot.CopilotSkillAdapter('example', copilot.catalogue_paths(['index.json', 'manifest.json']))
    return adapter, members


def test_catalogue_paths_resolve_colliding_flat_names():
    original = ['knowledge/cloud/1.md', 'knowledge--cloud--1.md', 'index.json']
    paths = copilot.catalogue_paths(original)
    assert paths == copilot.catalogue_paths(reversed(original))
    assert len(set(paths.values())) == len(original)
    assert paths['index.json'] == 'index.json'
    assert all('/' not in name for name in paths.values())
    conflict = paths[original[0]]
    expanded = copilot.catalogue_paths(original + [conflict])
    assert len(set(expanded.values())) == len(expanded)
    assert expanded[conflict] == conflict


@pytest.mark.parametrize('paths', [['../unsafe.md'], ['a.md', 'A.md'], ['a.md', 'a.md']])
def test_catalogue_paths_reject_unsafe_or_aliased_logical_members(paths):
    with pytest.raises(ValueError):
        copilot.catalogue_paths(paths)


def test_adapter_maps_skill_and_licence_roots(skill):
    _, members = skill
    adapter = copilot.CopilotSkillAdapter('example', copilot.catalogue_paths(['index.json', 'manifest.json']))
    assert adapter.spec.host == 'copilot' and adapter.spec.manifest_path is None
    assert adapter.manifest() is None
    assert adapter.map_path('LICENSE') == 'LICENSE.txt'
    assert adapter.map_path('skills/example/SKILL.md') == 'SKILL.md'
    assert adapter.map_path('skills/example/references/catalogue/index.json') == 'references/catalogue/index.json'
    with pytest.raises(ValueError):
        adapter.map_path('skills/example/references/catalogue/missing.md')
    with pytest.raises(ValueError):
        adapter.map_path('skills/another/SKILL.md')
    adapter.validate(members)


@pytest.mark.parametrize('path, message', [('references/roles/detail/example.md', 'depth two'),
                                          ('references/example.exe', 'unexpected Copilot'),
                                          ('example/SKILL.md', 'unexpected Copilot'),
                                          ('/absolute.txt', 'path')])
def test_adapter_rejects_prohibited_member(skill, path, message):
    adapter, members = skill
    with pytest.raises(ValueError, match=message):
        adapter.validate(members | {path: b'x'})


def test_adapter_rejects_missing_link_and_tampered_catalogue(skill):
    _, members = skill
    adapter = copilot.CopilotSkillAdapter('example', copilot.catalogue_paths(['index.json', 'manifest.json']))
    with pytest.raises(ValueError) as rejected:
        adapter.validate({path: raw for path, raw in members.items() if path != 'references/roles/example.md'})
    assert 'missing Markdown reference' in str(rejected.value)
    with pytest.raises(ValueError, match='member digest mismatch'):
        adapter.validate(members | {'references/catalogue/index.json': b'{}'})


def test_adapter_member_limit(skill):
    adapter, members = skill
    members.update({f'references/{number}.txt': b'x' for number in range(90 - len(members))})
    adapter.validate(members)
    with pytest.raises(ValueError, match='member count'):
        adapter.validate(members | {'references/excess.txt': b'x'})


def test_adapter_instruction_limit(skill):
    adapter, members = skill
    members['SKILL.md'] += b'x' * (20_000 - len(members['SKILL.md']))
    adapter.validate(members)
    with pytest.raises(ValueError, match='20,000 characters'):
        adapter.validate(members | {'SKILL.md': members['SKILL.md'] + b'x'})


def test_adapter_file_and_uncompressed_limits(skill):
    adapter, members = skill
    maximum_file = b'x' * 25_000_000
    adapter.validate(members | {'references/large.txt': maximum_file})
    with pytest.raises(ValueError, match='25 MB'):
        adapter.validate(members | {'references/large.txt': maximum_file + b'x'})
    rest = 50_000_000 - len(maximum_file) - sum(map(len, members.values()))
    adapter.validate(members | {'references/large.txt': maximum_file, 'references/second.txt': b'x' * rest})
    with pytest.raises(ValueError, match='50 MB'):
        adapter.validate(members | {'references/large.txt': maximum_file, 'references/second.txt': b'x' * (rest + 1)})
