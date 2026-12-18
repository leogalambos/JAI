# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Reproduce the 14,500-rule synthetic offline network assessment benchmark.

Usage: python3 tests/fixtures/network-segmentation/benchmark.py
No external provider, real configuration, remote execution or network access.
"""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

FIXTURES = Path(__file__).resolve().parent
ROOT = FIXTURES.parents[2]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
from network_policy_adapters import assemble_evidence, normalize_export
from network_segmentation import analyze


def _load(name):
    return json.loads((FIXTURES / name).read_bytes())


def _port(index):
    # Every twentieth rule duplicates its predecessor, introducing known
    # repeated selectors without an artificially all-overlapping data set.
    return 1024 + index - int(index > 0 and index % 20 == 0)


def _check_point(point, count):
    envelope = _load('check-point-ranges.json')
    envelope['enforcement_point'] = point
    envelope['source_ref'] = 'synthetic-' + point
    template_page = envelope['payload']['pages'][1]
    template_rule = template_page['rulebase'][0]['rulebase'][0]
    pages = []
    for offset in range(0, count, 20):
        page = deepcopy(template_page)
        page['from'], page['to'], page['total'] = offset + 1, min(offset + 20, count), count
        section = page['rulebase'][0]
        section['from'], section['to'] = page['from'], page['to']
        rules = []
        for index in range(offset, min(offset + 20, count)):
            rule = deepcopy(template_rule)
            rule['uid'] = f'cp-rule-{index}'
            rule['rule-number'] = index + 1
            port = str(_port(index))
            rule['service-ranges']['tcp'] = [{'start': port, 'end': port}]
            if index % 97 == 0:
                rule['action'] = 'drop'
            rules.append(rule)
        section['rulebase'] = rules
        pages.append(page)
    envelope['payload']['pages'] = pages
    return envelope


def _azure(count):
    envelope = _load('azure-arm-policy.json')
    parent, child = envelope['payload']['policy_chain']
    for node, start, end in ((parent, 0, count // 2), (child, count // 2, count)):
        collection = node['rule_collection_groups'][0]['properties']['ruleCollections'][0]
        template = collection['rules'][0]
        rows = []
        for index in range(start, end):
            rule = deepcopy(template)
            rule['name'] = f'azure-rule-{index}'
            rule['destinationPorts'] = [str(_port(index))]
            rows.append(rule)
        collection['rules'] = rows
    return envelope


def _palo(count):
    envelope = _load('pan-os-reviewed-policy.json')
    blocks = envelope['payload']['blocks']
    template = blocks[1]['rules'][0]
    for block in blocks:
        block['rules'] = []
    for index in range(count):
        rule = deepcopy(template)
        rule['name'] = f'pan-rule-{index}'
        rule['services'][0]['port_start'] = rule['services'][0]['port_end'] = _port(index)
        blocks[1 if index < count // 2 else 2]['rules'].append(rule)
    return envelope


def _baseline(envelopes):
    evidence = _load('baseline.json')
    evidence['enforcement_points'] = []
    evidence['policies'] = []
    evidence['stages'].append({'id': 'TEST', 'source': evidence['stages'][0]['source']})
    for index in range(5):
        evidence['zones'].append({'id': f'zone-{index}', 'source': evidence['zones'][0]['source']})
    source = evidence['networks'][0]['source']
    for index, zone in enumerate(evidence['zones']):
        for stage_number, stage in enumerate(evidence['stages']):
            identity = f'zone-{index}-stage-{stage_number}'
            evidence['networks'].append({'id': identity, 'cidr': f'10.{index}.{stage_number}.0/24', 'source': source})
            if (index + stage_number) % 7:
                evidence['approved_assignments'].append({'id': f'assignment-{identity}', 'network': identity,
                    'zone': zone['id'], 'stage': stage['id'], 'approval_ref': 'synthetic-zoning', 'source': source})
    vendor = {'check-point-management-ranges/v2.2.1': 'check-point',
              'azure-firewall-arm-policy/v1': 'azure-firewall',
              'pan-os-reviewed-policy/v1': 'palo-alto-ngfw'}
    for envelope in envelopes:
        evidence['enforcement_points'].append({'id': envelope['enforcement_point'],
            'vendor': vendor[envelope['format']], 'platform': 'synthetic-fixture',
            'control_observations': [], 'source': source})
    evidence['communication_requirements'][0]['services'] = [
        {'protocol': 6, 'port_start': 1024, 'port_end': 8000}]
    return evidence


def main():
    """Generate synthetic exports, measure local normalization and analysis, and print counts.

    Returns:
        Zero when representative rule counts and exact policy coverage are verified.
    """
    envelopes = [_check_point('cp-point-1', 4000), _check_point('cp-point-2', 4000),
                 _check_point('cp-point-3', 5000), _azure(1000), _palo(500)]
    baseline = _baseline(envelopes)
    files = [json.dumps(envelope, separators=(',', ':')).encode() for envelope in envelopes]
    start = perf_counter()
    normalized = [normalize_export(json.loads(raw), input_sha256=hashlib.sha256(raw).hexdigest())
                  for raw in files]
    normalization = perf_counter() - start
    start = perf_counter()
    evidence = assemble_evidence(baseline, normalized)
    assembly = perf_counter() - start
    start = perf_counter()
    report = analyze(evidence)
    analysis = perf_counter() - start
    assert len(evidence['rules']) == 14500
    assert all(row['coverage']['complete'] for row in normalized)
    assert report['coverage']['exact_policy_rules'] == 14500
    print(json.dumps({'fixture': 'synthetic-14500', 'zones': len(evidence['zones']),
                      'stages': len(evidence['stages']), 'enforcement_points': len(evidence['enforcement_points']),
                      'export_bytes': sum(map(len, files)), 'normalization_seconds': round(normalization, 6),
                      'assembly_seconds': round(assembly, 6), 'analysis_seconds': round(analysis, 6),
                      'findings': len(report['findings']), 'comparison_rows': len(report['communications']),
                      'unmapped_networks': len(report['unmapped_networks']), 'coverage': report['coverage']},
                     indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
