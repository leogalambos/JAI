# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Check complete Copilot agent packages against pinned Microsoft schemas."""

from io import BytesIO
import json
from pathlib import Path
import re
import struct
import sys
from uuid import UUID
from zipfile import ZipFile

from jsonschema import Draft6Validator
import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / '.ai/setup/web'
SCHEMAS = ROOT / 'tests/fixtures/copilot-agent'
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
sys.path.insert(0, str(WEB))

import adapters.copilot_agent as copilot_agent
import lite_copilot_config as config
import lite_modular
import ir


@pytest.fixture(scope='module')
def exported():
    release, files = lite_modular.build_export(ROOT, target='copilot', agent_mode='recommended')
    catalogue = json.loads(files[f'jai-lite-modular-{release}-copilot.catalogue.json'])
    return catalogue, files


def _members(raw):
    with ZipFile(BytesIO(raw)) as zipped:
        return {name: zipped.read(name) for name in zipped.namelist()}


def _fields(raw):
    return dict(re.findall(r'^\[([^\n]+)]\n(.*?)(?=\n\n\[|\Z)', raw.strip(), flags=re.M | re.S))


def test_recommended_agent_app_manifests_match_setup_and_embedded_skills(exported):
    catalogue, files = exported
    module_rows = {row['id']: row for row in catalogue['modules']}
    configurations = {item.identifier: item for item in config.agent_configurations(catalogue, 'recommended')}
    app_schema = Draft6Validator(json.loads((SCHEMAS / 'app-manifest-1.28.schema.json').read_bytes()))
    agent_schema = Draft6Validator(json.loads((SCHEMAS / 'declarative-agent-1.9.schema.json').read_bytes()))
    all_modules, identities = [], set()
    document = files[f'jai-lite-modular-{catalogue["release"]}-copilot.agents.md'].decode()
    fields = {_fields(block)['Name']: _fields(block) for block in re.findall(r'```text\n(.*?)\n```', document, re.S)}
    for row in catalogue['agents']:
        expected = configurations[row['id']]
        raw = files[row['archive']]
        members = _members(raw)
        app = json.loads(members['manifest.json']); agent = json.loads(members['declarativeAgent.json'])
        app_schema.validate(app); agent_schema.validate(agent)
        assert UUID(app['id']).version == 5
        assert app['id'] == row['application_id'] and app['id'] not in identities
        identities.add(app['id'])
        assert app['copilotAgents']['declarativeAgents'] == [{'id': agent['id'], 'file': 'declarativeAgent.json'}]
        assert app['name']['short'] == agent['name'] == expected.name == fields[expected.name]['Name']
        assert app['description']['full'] == agent['description'] == fields[expected.name]['Description']
        assert agent['instructions'] == fields[expected.name]['Instructions']
        assert [p['text'] for p in agent['conversation_starters']] == list(expected.prompts)
        assert not ({'capabilities', 'actions', 'worker_agents'} & agent.keys())
        assert not ({'agentSkills', 'permissions', 'webApplicationInfo', 'validDomains'} & app.keys())
        assert struct.unpack('>II', members['color.png'][16:24]) == (192, 192)
        assert struct.unpack('>II', members['outline.png'][16:24]) == (32, 32)
        expected_members = {'manifest.json','declarativeAgent.json','color.png','outline.png'}
        for module, reference in zip(row['modules'], agent['agent_skills'], strict=True):
            skill = module_rows[module]
            prefix = f'skills/{skill["skill_name"]}/'
            assert reference['folder'] == './' + prefix.rstrip('/')
            standalone = _members(files[skill['archive']])
            assert {k.removeprefix(prefix): v for k,v in members.items() if k.startswith(prefix)} == standalone
            assert members[prefix + 'LICENSE.txt'] == (ROOT / 'LICENSE').read_bytes()
            expected_members.update(prefix + k for k in standalone)
        assert set(members) == expected_members
        assert row['skill_members'] == len(members) - 4 <= 300 and len(raw) <= 10_000_000
        assert row['members'] == len(members) and row['archive_bytes'] == len(raw)
        stem = row['archive'].removesuffix('.zip')
        manifest = json.loads(files[stem+'.manifest.json']); envelope = json.loads(files[stem+'.envelope.json'])
        assert manifest['modules'] == row['modules'] and manifest['application_id'] == app['id']
        assert envelope['artifact_digest'] == row['archive_sha256'] == ir._sha(raw)
        assert envelope['manifest_sha256'] == ir._sha(files[stem+'.manifest.json'])
        assert {file['path']: file['sha256'] for file in manifest['files']} == {k: ir._sha(v) for k,v in members.items()}
        all_modules.extend(row['modules'])
    assert sorted(all_modules) == sorted(module_rows)


def test_selected_agent_identity_and_metadata_are_deterministic(exported):
    catalogue, files = exported
    selected = catalogue | {'complete_family': False, 'modules': [catalogue['modules'][0]]}
    rows, output = copilot_agent.build_agents(ROOT, selected, files, 'selected')
    assert len(rows) == 1 and rows[0]['archive'] in output
    individual, = rows
    assert individual['id'] == catalogue['modules'][0]['id']
    assert json.loads(_members(output[individual['archive']])['declarativeAgent.json'])['name'] == config.agent_configurations(selected, 'selected')[0].name
    selected['modules'] = catalogue['modules'][:2]
    rows, output = copilot_agent.build_agents(ROOT, selected, files, 'selected')
    reverse = selected | {'modules': list(reversed(selected['modules']))}
    assert copilot_agent.build_agents(ROOT, reverse, files, 'selected') == (rows, output)
    custom, = rows
    assert custom['application_id'] != individual['application_id']
    assert custom['id'].startswith('custom-')
    setup, = config.agent_configurations(selected, 'selected')
    folders = [f'skills/jai-lite-modular-{module}' for module in setup.modules]
    next_id, next_app, _ = copilot_agent._manifests('27.01.1', setup, folders)
    assert next_id == custom['application_id'] and next_app['version'] == '27.1.1'
    bad = files | {selected['modules'][0]['archive']: b'corrupt'}
    with pytest.raises(ValueError, match='skill archive'):
        copilot_agent.build_agents(ROOT, selected, bad, 'selected')


def test_complete_agent_build_checks_capacity_before_packaging(exported, monkeypatch):
    catalogue, files = exported
    selected = catalogue | {'complete_family': False, 'modules': [catalogue['modules'][0]]}
    monkeypatch.setattr(copilot_agent, 'MAX_APP_BYTES', 1000)
    with pytest.raises(ValueError, match='complete Copilot agent.*10 MB'):
        copilot_agent.build_agents(ROOT, selected, files, 'selected')


def test_agent_mode_requires_matching_target_and_selection():
    for options in ({'target': 'claude', 'agent_mode': 'selected', 'modules': ['architecture']},
                    {'target': 'copilot', 'agent_mode': 'selected'},
                    {'target': 'copilot', 'agent_mode': 'recommended', 'modules': ['architecture']}):
        with pytest.raises(ValueError, match='agent mode'):
            lite_modular.build_export(ROOT, **options)
