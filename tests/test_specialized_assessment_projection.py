# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise offline discovery, dependency closure and advisory assessment exports."""

from io import BytesIO
import json
from posixpath import dirname, join, normpath, relpath
import re
from zipfile import ZipFile

import pytest

from test_web_lite_modular import ROOT, _reader, lite, modular


_SPECIALIST = 'technical-security-assessments'
_NETWORK = 'network-security-segmentation-assessment'
_FRAUD = 'fraud-monitoring-platform-security-assessment'
_GENERIC = 'technical-security-evidence-assessment'
_COMMON_REFERENCES = {'technical-security-evidence-assessment.md',
                      'technical-security-evidence-methods.v1.json'}
_NETWORK_REFERENCES = _COMMON_REFERENCES | {'network-segmentation-methods.md',
                                           'banking-ict-assessment-applicability.md'}
_FRAUD_REFERENCES = _COMMON_REFERENCES | {'fraud-monitoring-assessment-method.md',
                                         'banking-ict-assessment-applicability.md',
                                         'feedzai-assessment-profile.md',
                                         'feedzai-assessment-profile.v1.json'}


def _assert_assessment_references(archive, manifest, selected):
    """Check exact reference bytes, source lineage and selected workflow links."""
    with ZipFile(BytesIO(archive)) as packed:
        members = {name: packed.read(name) for name in packed.namelist()}
    prefix = next(name.removesuffix('index.json') for name in members
                  if name.endswith('catalogue/index.json'))
    index = json.loads(members[prefix + 'index.json'])
    catalogue = json.loads(members[prefix + 'manifest.json'])
    declared = {row['path']: row for row in json.loads(manifest)['files']}
    logical = {row['logical_path'].split('references/catalogue/', 1)[1]: row['path'].removeprefix(prefix)
               for row in declared.values() if 'references/catalogue/' in row['logical_path']}
    references = set().union(*selected.values())
    assert {name.removeprefix('assessments/') for name in logical if name.startswith('assessments/')} == references
    workflows = index['entries']['workflow']
    for identifier, names in selected.items():
        row = workflows[identifier]
        for path in {row['navigation'], *(step['constraints'] for step in row['steps'])}:
            links = re.findall(r'\]\(([^)]+)\)', members[prefix + path].decode())
            destinations = {normpath(join(dirname(path), link)) for link in links}
            assert {logical['assessments/' + name] for name in names} <= destinations
    for name in references:
        source = lite.inventory.ROLE_ASSESSMENT_REFERENCES.get(
            name, '.ai/skills/it-role-workflows/references/' + name)
        path = logical['assessments/' + name]
        raw = (ROOT / source).read_bytes()
        record = declared[prefix + path]
        assert record['sources'][source] == modular.ir._sha(raw)
        assert record['canonical_ref'] == source
        assert catalogue['files'][path]['sha256'] == modular.ir._sha(members[prefix + path])
        if name.endswith('.md'):
            expected = raw.decode()
            for other in references:
                original_path = 'assessments/' + other
                if logical[original_path] != original_path:
                    relative = relpath(logical[original_path], dirname(path) or '.')
                    expected = expected.replace(f']({other})', f']({relative})')
            raw = expected.encode()
        if name == 'technical-security-evidence-assessment.md':
            # Only cross-workflow referral links differ from the original guidance.
            text = raw.decode()
            for target, label in (('dast-control-assurance', 'DAST control assurance'),
                                  ('vulnerability-to-remediation', 'vulnerability to remediation')):
                original = f'[{label}]({target}.md)'
                replacement = (f'[{label}]({relpath(workflows[target]["navigation"], dirname(path) or ".")})' if target in workflows else
                               f'{label} (refer to its owning workflow outside this module)')
                text = text.replace(original, replacement)
            assert members[prefix + path] == text.encode()
        else:
            assert members[prefix + path] == raw


def test_complete_assessment_reference_projection():
    """The Complete product includes the selected assessment references offline."""
    package = lite.build_lite(ROOT)
    assert package.archive
    _assert_assessment_references(package.archive, package.manifest, {
        _NETWORK: _NETWORK_REFERENCES, _FRAUD: _FRAUD_REFERENCES, _GENERIC: _COMMON_REFERENCES,
        'dast-control-assurance': {'dast-methodology.md', 'dast-evidence.md', 'webinspect-dast-profile.md'},
        'application-security-control-assurance': {'sast-evidence.md', 'sca-evidence.md',
                                                   'sonarqube-sast-profile.md', 'xray-sca-profile.md'},
        'itsm-platform-and-configuration-assurance': {
            'itsm-platform-evidence.md', 'itsm-cmdb-evidence.md', 'itsm-integration-evidence.md',
            'servicenow-itsm-profile.md', 'jira-service-management-profile.md', 'bmc-helix-itsm-profile.md'},
    })


@pytest.mark.parametrize('target', modular._TARGETS)
def test_assessment_modules_discover_and_bound_work(target, tmp_path):
    release, files = modular.build_export(
        ROOT, target=target, modules=(_SPECIALIST, 'risk-compliance'))
    suffix = '-' + target
    catalog = json.loads(files[f'jai-lite-modular-{release}{suffix}.catalogue.json'])
    rows = {row['id']: row for row in catalog['modules']}
    assert set(rows) == {_SPECIALIST, 'risk-compliance'}
    specialist = rows[_SPECIALIST]
    assert set(specialist['workflows']) == {_NETWORK, _FRAUD}
    assert _GENERIC in rows['risk-compliance']['workflows']
    assert catalog['policy']['max_members'] == 90
    for row in rows.values():
        with ZipFile(BytesIO(files[row['archive']])) as archive:
            assert len(archive.infolist()) == row['members'] <= 90
            assert all(not name.endswith(('network_segmentation.py', 'network_policy_adapters.py',
                                          'fraud_monitoring_assessment.py'))
                       for name in archive.namelist())
    for row, selected in ((specialist, {_NETWORK: _NETWORK_REFERENCES, _FRAUD: _FRAUD_REFERENCES}),
                          (rows['risk-compliance'], {_GENERIC: _COMMON_REFERENCES})):
        manifest = files[row['archive'].removesuffix('.zip') + '.manifest.json']
        _assert_assessment_references(files[row['archive']], manifest, selected)
    reader = _reader(files, specialist, tmp_path / 'specialist')
    for query, expected in (
        ('Assess network security segmentation and firewall rule conformance in Azure and Check Point', _NETWORK),
        ('Assess cybersecurity of a Feedzai fraud monitoring platform and privileged decision rules', _FRAUD),
    ):
        result = reader.shortlist(query, kind='workflow')
        assert result['qualification'] == 'UNQUALIFIED/PREVIEW'
        assert result['result']['candidates'][0]['id'] == expected
        workflow = reader.index['entries']['workflow'][expected]
        assert len(workflow['steps']) == 8
        assert modular._workflow_roles(workflow) <= reader.index['entries']['role'].keys()
        for number in (1, 7, 8):
            handoff = reader.context('workflow', expected, step=number)
            assert handoff['qualification'] == 'UNQUALIFIED/PREVIEW'
    assert _GENERIC not in reader.index['entries']['workflow']
    generic = _reader(files, rows['risk-compliance'], tmp_path / 'generic')
    result = generic.shortlist('Technical security evidence assessment of supplied JBoss configuration',
                               kind='workflow')
    assert result['result']['candidates'][0]['id'] == _GENERIC
    assert len(generic.index['entries']['workflow'][_GENERIC]['steps']) == 4


def test_specialist_native_provider_installation(tmp_path):
    from test_installer import installer

    registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
    house, claude, codex = (tmp_path / name for name in ('house', 'claude', 'codex'))
    outputs, _ = installer.desired_outputs(ROOT, ['claude', 'codex'], house, claude, codex, registry)
    installed = json.loads(outputs[str(house / 'workflows.json')])
    workflows = {row['key']: row for row in installed['workflows']}
    assert len(workflows[_GENERIC]['steps']) == 4
    for key in (_NETWORK, _FRAUD):
        assert len(workflows[key]['steps']) == 8
    for name in ('network_segmentation.py', 'network_policy_adapters.py',
                 'fraud_monitoring_assessment.py'):
        path = f'tools/{name}'
        assert outputs[str(house / path)] == (ROOT / '.ai/runtime' / path).read_bytes()
    references = (
        'network-segmentation-methods.md', 'fraud-monitoring-assessment-method.md',
        'banking-ict-assessment-applicability.md', 'feedzai-assessment-profile.v1.json',
        'feedzai-assessment-profile.md',
        'technical-security-evidence-methods.v1.json',
    )
    for provider in (claude, codex):
        skill = provider / 'skills/it-role-workflows'
        for key in (_NETWORK, _FRAUD):
            assert f'(references/{key}.md)'.encode() in outputs[str(skill / 'SKILL.md')]
            assert str(skill / f'references/{key}.md') in outputs
        for name in references:
            path = f'references/{name}'
            assert outputs[str(skill / path)] == (ROOT / '.ai/skills/it-role-workflows' / path).read_bytes()
