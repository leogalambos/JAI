# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Analyze supplied segmentation evidence locally using bounded symbolic selectors.

The CLI writes an attributable private report. Host code must explicitly select
and authorize projected findings before any model or external recipient sees them.
"""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from itertools import accumulate
from datetime import datetime
import argparse
import hashlib
import hmac
import ipaddress
import json
import os
import re
from pathlib import Path

from technical_security_evidence import evaluate_referral_precondition, load_method_manifest

_SCHEMA_DIR = Path(__file__).resolve().parents[1] / 'schema/contracts'
_FRAGMENT_LIMIT = 4096
_CANDIDATE_LIMIT = 16384
_CHECKS = (
    'zone-assignment', 'stage-separation', 'matrix-conformance', 'default-deny',
    'broad-allow', 'duplicate-rule', 'shadowing', 'conflicting-overlap',
    'disabled-rule', 'expired-rule', 'rule-approval', 'management-access',
    'logging-coverage', 'anti-spoofing', 'periodic-review', 'lateral-movement',
    'hit-observation', 'policy-coverage', 'reachability',
)


def _canonical_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def _strict_json(raw):
    def pairs(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError('Duplicate JSON object key')
        return result

    def reject_constant(_):
        raise ValueError('Nonfinite JSON number')

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)


def _digest(value):
    return hashlib.sha256(_canonical_bytes(value)).hexdigest()


def _validate_schema(record, name):
    from jsonschema import Draft202012Validator, FormatChecker
    schema = json.loads((_SCHEMA_DIR / name).read_bytes())
    # Do not echo validation errors containing configuration data to the terminal.
    if not Draft202012Validator(schema, format_checker=FormatChecker()).is_valid(record):
        raise ValueError('Invalid network assessment contract')


def _index(rows, label, key='id'):
    index = {row[key]: row for row in rows}
    if len(index) != len(rows):
        raise ValueError(f'Duplicate {label} identifier')
    return index


def _instant(value):
    instant = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if instant.tzinfo is None:
        raise ValueError('Network assessment timestamps require a timezone')
    return instant


def _networks(cidrs):
    try:
        nets = [ipaddress.ip_network(cidr, strict=True) for cidr in cidrs]
    except ValueError:
        raise ValueError('Invalid normalized CIDR') from None
    return tuple(net for family in (4, 6)
                 for net in ipaddress.collapse_addresses(n for n in nets if n.version == family))


def _range(net):
    return int(net.network_address), int(net.broadcast_address)


def _service(service):
    protocol = service['protocol']
    ports = service['port_start'], service['port_end']
    if protocol != 'any' and (type(protocol) is not int or not 0 <= protocol <= 255):
        raise ValueError('Invalid service protocol')
    if any(type(port) is not int for port in ports) or not 0 <= ports[0] <= ports[1] <= 65535:
        raise ValueError('Invalid service port interval')
    # Non-port protocols and wildcard protocols use the entire port dimension.
    if protocol not in (6, 17) and ports != (0, 65535):
        raise ValueError('Unsupported port selector for this protocol')
    return (0, 255) if protocol == 'any' else (protocol, protocol), ports


def _intersection(left, right):
    if left[0] != right[0]:
        return None
    ranges = tuple((max(a, c), min(b, d)) for (a, b), (c, d) in zip(left[1:], right[1:]))
    if any(a > b for a, b in ranges):
        return None
    return (left[0], *ranges)


def _subtract(box, covering):
    intersection = _intersection(box, covering)
    if intersection is None:
        return [box]
    result = []
    center = list(box)
    for dimension, (lower, upper) in enumerate(intersection[1:], 1):
        start, end = center[dimension]
        if start < lower:
            fragment = center.copy()
            fragment[dimension] = (start, lower - 1)
            result.append(tuple(fragment))
        if upper < end:
            fragment = center.copy()
            fragment[dimension] = (upper + 1, end)
            result.append(tuple(fragment))
        center[dimension] = (lower, upper)
    return result


def _subtract_all(fragments, coverings):
    for covering in coverings:
        fragments = [piece for fragment in fragments for piece in _subtract(fragment, covering)]
        if len(fragments) > _FRAGMENT_LIMIT:
            raise OverflowError('Symbolic fragment limit')
        if not fragments:
            break
    return fragments


def _boxes(sources, destinations, services):
    if len(sources) * len(destinations) * len(services) > _FRAGMENT_LIMIT:
        raise OverflowError('Symbolic fragment limit')
    return [(src.version, _range(src), _range(dst), *_service(service))
            for src in sources for dst in destinations if src.version == dst.version
            for service in services]


class _PrefixIndex:
    def __init__(self, candidates):
        buckets = defaultdict(lambda: defaultdict(set))
        for index, networks in candidates:
            for network in networks:
                buckets[(network.version, network.prefixlen)][int(network.network_address)].add(index)
        self.buckets = {}
        for key, entries in buckets.items():
            starts = sorted(entries)
            counts = list(accumulate((len(entries[start]) for start in starts), initial=0))
            self.buckets[key] = (starts, entries, counts)

    def estimate(self, networks):
        count = 0
        for net in networks:
            start, end = _range(net)
            for (family, size), (starts, entries, counts) in self.buckets.items():
                if family != net.version:
                    continue
                if size <= net.prefixlen:
                    shift = net.max_prefixlen - size
                    count += len(entries.get((start >> shift) << shift, ()))
                else:
                    count += counts[bisect_right(starts, end)] - counts[bisect_left(starts, start)]
        return count

    def overlap(self, networks):
        matches = set()
        for net in networks:
            start, end = _range(net)
            for (family, size), (starts, entries, _) in self.buckets.items():
                if family != net.version:
                    continue
                if size <= net.prefixlen:
                    shift = net.max_prefixlen - size
                    matches.update(entries.get((start >> shift) << shift, ()))
                else:
                    for value in starts[bisect_left(starts, start):bisect_right(starts, end)]:
                        matches.update(entries[value])
        return matches


def _port_prefixes(service):
    return tuple(ipaddress.summarize_address_range(ipaddress.IPv4Address(service['port_start']),
                                                   ipaddress.IPv4Address(service['port_end'])))


class _ServiceIndex:
    def __init__(self, candidates):
        by_protocol = defaultdict(list)
        for index, services in candidates:
            for service in services:
                by_protocol[service['protocol']].append((index, _port_prefixes(service)))
        self.indexes = {protocol: _PrefixIndex(rows) for protocol, rows in by_protocol.items()}

    def _queries(self, services):
        for service in services:
            protocol = service['protocol']
            keys = self.indexes if protocol == 'any' else (protocol, 'any')
            prefixes = _port_prefixes(service)
            for key in keys:
                if key in self.indexes:
                    yield self.indexes[key], prefixes

    def estimate(self, services):
        return sum(index.estimate(prefixes) for index, prefixes in self._queries(services))

    def overlap(self, services):
        return set().union(*(index.overlap(prefixes) for index, prefixes in self._queries(services)))


class _NetworkPartitions:
    def __init__(self, networks, approved):
        self.boundaries = {}
        for family in (4, 6):
            max_end = 1 << (32 if family == 4 else 128)
            events = defaultdict(list)
            events[0] = []
            events[max_end] = []
            for identity, net in networks.items():
                if net.version == family:
                    start, end = _range(net)
                    events[start].append((identity, True))
                    events[end + 1].append((identity, False))
            starts = sorted(events)
            active = set()
            partitions = []
            for index, start in enumerate(starts[:-1]):
                for identity, added in events[start]:
                    if added:
                        active.add(identity)
                    else:
                        active.discard(identity)
                network = next(iter(active)) if len(active) == 1 else None
                assignment = approved.get(network)
                partitions.append((start, starts[index + 1] - 1, network, assignment))
            self.boundaries[family] = (starts, partitions)

    def partition(self, family, address_range):
        starts, partitions = self.boundaries[family]
        lower, upper = address_range
        start = bisect_right(starts, lower) - 1
        end = bisect_right(starts, upper)
        return [(max(a, lower), min(b, upper), network, assignment)
                for a, b, network, assignment in partitions[start:end]]


def _finding(output, check, status, subject, reason, refs=()):
    record = {'check': check, 'status': status, 'subject': subject, 'reason': reason,
              'related_refs': sorted(set(refs))}
    record['id'] = 'finding-' + _digest(record)
    output[record['id']] = record


def _known(index, key, label):
    if key not in index:
        raise ValueError(f'Unresolved {label}')


def _verify_source_bindings(indexes):
    known = {}
    for rows in indexes.values():
        for row in rows.values():
            sources = [row['source']]
            if row.get('hit_observation'):
                sources.append(row['hit_observation']['source'])
            sources.extend(control['source'] for control in row.get('control_observations', ()))
            for source in sources:
                binding = source['ref'], source['revision']
                if binding in known and known[binding] != source['sha256']:
                    raise ValueError('Conflicting evidence digest for source revision')
                known[binding] = source['sha256']


def _intake(evidence, findings):
    datasets = ('networks', 'address_objects', 'zones', 'stages', 'approved_assignments',
                'candidate_assignments', 'enforcement_points', 'policies', 'rules',
                'communication_requirements', 'observed_traffic', 'paths')
    indexes = {dataset: _index(evidence[dataset], dataset) for dataset in datasets}
    _verify_source_bindings(indexes)
    networks = {key: _networks([row['cidr']])[0] for key, row in indexes['networks'].items()}
    address_objects = {key: _networks(row['cidrs']) for key, row in indexes['address_objects'].items()}
    if set(networks) & set(address_objects):
        raise ValueError('Network and address-object identities collide')
    address_objects.update({key: (net,) for key, net in networks.items()})
    if '*' in address_objects:
        raise ValueError('Wildcard is a reserved selector')
    address_objects['*'] = _networks(['0.0.0.0/0', '::/0'])
    assignments = defaultdict(list)
    for category in ('approved_assignments', 'candidate_assignments'):
        for row in evidence[category]:
            _known(networks, row['network'], 'assignment network')
            if row['zone'] is not None:
                _known(indexes['zones'], row['zone'], 'assignment zone')
            if row['stage'] is not None:
                _known(indexes['stages'], row['stage'], 'assignment stage')
            if category == 'approved_assignments':
                assignments[row['network']].append(row)
    approved = {}
    for key in networks:
        rows = assignments[key]
        options = {(row['zone'], row['stage']) for row in rows}
        if len(options) == 1:
            approved[key] = next(iter(options))
        else:
            _finding(findings, 'zone-assignment', 'indeterminate', key,
                     'conflicting-approved-assignments' if options else 'missing-approved-assignment',
                     [row['id'] for row in rows])
    # Overlapping inventory ranges must be reconciled, even where individual
    # network records each have an approval.
    network_order = list(networks.items())
    index = _PrefixIndex((number, [net]) for number, (_, net) in enumerate(network_order))
    for number, (key, net) in enumerate(network_order):
        for other in index.overlap([net]):
            if other > number:
                other_key = network_order[other][0]
                _finding(findings, 'zone-assignment', 'indeterminate', key,
                         'overlapping-network-inventory', [other_key])
                approved.pop(key, None)
                approved.pop(other_key, None)
    return indexes, address_objects, networks, approved


def _check_controls(points, findings):
    for identity, point in points.items():
        by_criterion = defaultdict(list)
        for observation in point['control_observations']:
            by_criterion[observation['criterion']].append(observation)
        for criterion in ('management-access', 'anti-spoofing', 'periodic-review', 'logging-coverage'):
            observations = by_criterion[criterion]
            # These are reviewed control observations, not automated inspection.
            statuses = {row['observation'] for row in observations}
            outcome = next(iter(statuses)) if len(statuses) == 1 else 'indeterminate'
            _finding(findings, criterion, outcome, identity,
                     'supplied-control-observation' if len(statuses) == 1 else
                     'missing-or-conflicting-control-evidence',
                     [row['source']['ref'] for row in observations])


def _validate_policy(policy, points):
    point = points.get(policy['enforcement_point'])
    if not point or point['vendor'] != policy['vendor']:
        raise ValueError('Policy enforcement point or vendor is unresolved')


def _resolve_rule(rule, policy, objects):
    if any(rule[key] != policy[key] for key in ('vendor', 'enforcement_point', 'scope')):
        raise ValueError('Rule and policy scope differ')
    unsupported = bool(rule['unsupported_features'] or rule['nat_refs'] or rule['source_zones'] not in ([], ['any'])
                       or rule['destination_zones'] not in ([], ['any']) or rule['action'] == 'unknown')
    grouped = []
    for field in ('source_selectors', 'destination_selectors'):
        selectors = rule[field]
        if any(selector not in objects for selector in selectors) or not selectors:
            unsupported = True
        grouped.append(_networks(str(net) for selector in selectors if selector in objects
                                 for net in objects[selector]
                                 if net.version in policy.get('address_families', (4, 6))))
    if not rule['services']:
        unsupported = True
    services = rule['services']
    for service in services:
        _service(service)
    try:
        boxes = _boxes(*grouped, services)
    except OverflowError:
        boxes = []
        unsupported = True
    if not boxes:
        unsupported = True
    return (*grouped, boxes, unsupported)


def _check_rule(rule, findings, as_of):
    key = rule['id']
    if not rule['enabled']:
        _finding(findings, 'disabled-rule', 'observation', key, 'rule-disabled')
    if rule['expires_at'] and _instant(rule['expires_at']) <= as_of:
        _finding(findings, 'expired-rule', 'deviation' if rule['enabled'] else 'observation',
                 key, 'expiry-elapsed')
    if not rule['approval_ref']:
        _finding(findings, 'rule-approval', 'indeterminate', key, 'missing-rule-approval')
    if rule['enabled'] and rule['action'] == 'allow' and rule['logging'] != 'enabled':
        _finding(findings, 'logging-coverage',
                 'indeterminate' if rule['logging'] == 'unknown' else 'observation',
                 key, 'rule-logging-not-established')
    observation = rule['hit_observation']
    if observation and observation['count'] == 0:
        start, end = observation['start'], observation['end']
        reliable = (start and end and _instant(start) < _instant(end) <= as_of
                    and observation['reset_status'] == 'none'
                    and observation['rule_unchanged'] == 'yes'
                    and observation['logging_coverage'] == 'complete')
        _finding(findings, 'hit-observation', 'observation' if reliable else 'indeterminate',
                 key, 'zero-hits-in-evidenced-period' if reliable else
                 'zero-hits-without-reliable-period', [observation['source']['ref']])


def _prepare_matrix(indexes):
    matrix = defaultdict(list)
    for requirement in indexes['communication_requirements'].values():
        for field in ('source_zone', 'destination_zone'):
            _known(indexes['zones'], requirement[field], 'matrix zone')
        for field in ('source_stage', 'destination_stage'):
            _known(indexes['stages'], requirement[field], 'matrix stage')
        scope = (requirement['source_zone'], requirement['source_stage'],
                 requirement['destination_zone'], requirement['destination_stage'])
        services = [_service(service) for service in requirement['services']]
        matrix[scope].append((requirement, services))
    return matrix


def _prepare_traffic(indexes, networks, as_of):
    traffic = defaultdict(list)
    for row in indexes['observed_traffic'].values():
        _known(networks, row['source_network'], 'traffic network')
        _known(networks, row['destination_network'], 'traffic network')
        _known(indexes['enforcement_points'], row['enforcement_point'], 'traffic enforcement point')
        if _instant(row['start']) >= _instant(row['end']) or _instant(row['end']) > as_of:
            raise ValueError('Invalid traffic evidence interval')
        traffic[(row['source_network'], row['destination_network'], row['enforcement_point'])].append(
            (row, _service(row['service'])))
    for row in indexes['paths'].values():
        _known(networks, row['source_network'], 'path network')
        _known(networks, row['destination_network'], 'path network')
        for point in row['enforcement_points']:
            _known(indexes['enforcement_points'], point, 'path enforcement point')
    return traffic


def _matrix_results(box, source, destination, matrix):
    if source is None or destination is None:
        return [(box, 'indeterminate', [], False, 'unresolved-zone-or-stage')]
    matches = matrix[(*source, *destination)]
    fragments = [(box, frozenset())]
    requirements = {}
    for requirement, services in matches:
        identity = requirement['id']
        requirements[identity] = requirement
        for service in services:
            criterion_box = (*box[:3], *service)
            if not _intersection(box, criterion_box):
                continue
            next_fragments = []
            for fragment, matched in fragments:
                intersection = _intersection(fragment, criterion_box)
                if intersection is None or identity in matched:
                    next_fragments.append((fragment, matched))
                    continue
                next_fragments.extend((piece, matched) for piece in _subtract(fragment, criterion_box))
                next_fragments.append((intersection, matched | {identity}))
                if len(next_fragments) > _FRAGMENT_LIMIT:
                    return [(box, 'indeterminate', [], False, 'matrix-fragment-limit')]
            fragments = next_fragments
    results = []
    for fragment, matched in fragments:
        allowed = [requirements[identity] for identity in matched if requirements[identity]['decision'] == 'allow']
        denied = [identity for identity in matched if requirements[identity]['decision'] == 'deny']
        approved, reason = 'indeterminate', 'missing-matrix-coverage'
        if allowed and denied:
            reason = 'conflicting-matrix-requirements'
        elif denied:
            approved, reason = 'prohibited', 'explicit-matrix-prohibition'
        elif allowed:
            approved, reason = 'approved', 'approved-matrix-coverage'
        results.append((fragment, approved, sorted(matched),
                        approved == 'approved' and any(row['exception_ref'] for row in allowed), reason))
    return results


def _flow(box):
    family, source, destination, protocol, ports = box
    address = ipaddress.IPv4Address if family == 4 else ipaddress.IPv6Address
    return {'family': family,
            'source_start': str(address(source[0])), 'source_end': str(address(source[1])),
            'destination_start': str(address(destination[0])), 'destination_end': str(address(destination[1])),
            'protocol_start': protocol[0], 'protocol_end': protocol[1],
            'port_start': ports[0], 'port_end': ports[1]}


def _communication(rule, box, partitions, networks, matrix, traffic, stage_policy, findings, rows):
    key = rule['id']
    family = box[0]
    sources = partitions.partition(family, box[1])
    destinations = partitions.partition(family, box[2])
    if len(sources) * len(destinations) > _FRAGMENT_LIMIT:
        raise OverflowError('Network partition limit')
    for s_start, s_end, s_network, s_assignment in sources:
        for d_start, d_end, d_network, d_assignment in destinations:
            address_fragment = (family, (s_start, s_end), (d_start, d_end), *box[3:])
            for fragment, approved, refs, excepted, reason in _matrix_results(
                    address_fragment, s_assignment, d_assignment, matrix):
                observed_refs, actions = [], set()
                for observation, service in traffic[(s_network, d_network, rule['enforcement_point'])]:
                    # Network-granular counters cannot demonstrate traffic inside
                    # narrower address or service selectors.
                    observed_box = (family, _range(networks[s_network]), _range(networks[d_network]), *service)
                    if observation['count'] > 0 and _intersection(fragment, observed_box) == observed_box:
                        observed_refs.append(observation['id'])
                        actions.add(observation['action'])
                action = next(iter(actions)) if len(actions) == 1 else 'unknown'
                scope = [item for item in (s_network, d_network) if item]
                permitted = rule['action'] == 'allow'
                rows.append({'rule': key, 'source_network': s_network, 'destination_network': d_network,
                             'approved': approved, 'configured': 'configured' if permitted else 'denied',
                             'observed': 'observed' if observed_refs else 'indeterminate',
                             'observed_action': action, 'reachable': 'indeterminate',
                             'requirement_refs': refs, 'traffic_refs': sorted(observed_refs),
                             'flow': _flow(fragment)})
                if len(rows) > _FRAGMENT_LIMIT:
                    raise OverflowError('Network partition limit')
                status = {'approved': 'conforming', 'prohibited': 'deviation',
                          'indeterminate': 'indeterminate'}[approved]
                if not permitted:
                    if approved == 'approved':
                        status, reason = 'observation', 'approved-matrix-flow-configured-denied'
                    elif approved == 'prohibited':
                        status, reason = 'conforming', 'prohibited-matrix-flow-configured-denied'
                _finding(findings, 'matrix-conformance', status, key, reason, scope + refs)
                if permitted:
                    if s_assignment and d_assignment:
                        if s_assignment[1] != d_assignment[1]:
                            coverage, policy = stage_policy
                            status = 'indeterminate'
                            if approved == 'approved' and excepted:
                                status = 'conforming'
                            elif approved == 'prohibited' or (coverage == 'complete'
                                    and policy == 'explicit-exception-required'
                                    and reason not in ('conflicting-matrix-requirements', 'matrix-fragment-limit')):
                                status = 'deviation'
                            _finding(findings, 'stage-separation', status, key,
                                     'explicitly-approved-stage-exception' if status == 'conforming' else
                                     'cross-stage-communication-without-established-exception', scope + refs)
                        if s_assignment[0] == d_assignment[0]:
                            _finding(findings, 'lateral-movement', 'observation', key,
                                     'within-zone-configured-communication', scope)
                    else:
                        _finding(findings, 'stage-separation', 'indeterminate', key,
                                 'unresolved-zone-or-stage', scope)
                _finding(findings, 'reachability', 'indeterminate', key,
                         'end-to-end-route-nat-and-enforcement-not-evaluated', scope)


def _analyze_policy(policy, rules, objects, partitions, networks, matrix, traffic, stage_policy,
                    findings, communications, as_of, competing_policies):
    rules = sorted(rules, key=lambda rule: rule['order'])
    if len({rule['order'] for rule in rules}) != len(rules):
        raise ValueError('Ambiguous effective rule order')
    selections = [_resolve_rule(rule, policy, objects) for rule in rules]
    exact = (not competing_policies and policy['semantics'] == 'ordered-first-match-ip-service/v1'
             and policy['coverage'] == 'complete' and policy['semantic_review_ref']
             and not policy['limitations'] and policy['nat_status'] == 'not-applicable'
             and all(not selection[3] for rule, selection in zip(rules, selections) if rule['enabled']))
    coverage_reason = 'supported-ordered-configuration' if exact else 'incomplete-or-unsupported-policy-semantics'
    if competing_policies:
        coverage_reason = 'competing-effective-policy-models'
    _finding(findings, 'policy-coverage', 'conforming' if exact else 'indeterminate', policy['id'],
             coverage_reason, competing_policies)
    default = policy['default_action']
    status, reason = 'indeterminate', 'default-behavior-unresolved'
    if exact:
        if default == 'deny':
            status, reason = 'conforming', 'default-deny-evidenced'
        else:
            # A catch-all deny can establish a denying residual only when an
            # earlier rule has not already consumed the entire matching space.
            universe = [(family, (0, (1 << bits) - 1), (0, (1 << bits) - 1),
                         (0, 255), (0, 65535)) for family, bits in ((4, 32), (6, 128))
                        if family in policy.get('address_families', (4, 6))]
            for index, (rule, selection) in enumerate(zip(rules, selections)):
                if rule['enabled'] and rule['action'] == 'deny' and all(
                        any(_intersection(box, area) == area for box in selection[2]) for area in universe):
                    try:
                        residual = _subtract_all(universe, (
                            box for prior, prior_selection in zip(rules[:index], selections[:index])
                            if prior['enabled'] for box in prior_selection[2]))
                        if residual:
                            status, reason = 'conforming', 'explicit-universal-deny'
                        else:
                            reason = 'explicit-universal-deny-fully-shadowed'
                    except OverflowError:
                        reason = 'explicit-universal-deny-residual-unresolved'
                    break
            if reason == 'default-behavior-unresolved' and default == 'allow':
                try:
                    unmatched = _subtract_all(universe, (box for rule, selection in zip(rules, selections)
                                                         if rule['enabled'] for box in selection[2]))
                    if unmatched:
                        status, reason = 'deviation', 'allow-default-unmatched-traffic'
                except OverflowError:
                    pass
                if status == 'indeterminate':
                    reason = 'allow-default-configured-coverage-unresolved'
    _finding(findings, 'default-deny', status, policy['id'], reason)
    active = [index for index, rule in enumerate(rules) if rule['enabled'] and selections[index][2]]
    source_index = _PrefixIndex((index, selections[index][0]) for index in active)
    destination_index = _PrefixIndex((index, selections[index][1]) for index in active)
    service_index = _ServiceIndex((index, rules[index]['services']) for index in active)
    signatures = {}
    comparisons = 0
    for index, rule in enumerate(rules):
        key = rule['id']
        _check_rule(rule, findings, as_of)
        if not rule['enabled']:
            continue
        sources, destinations, boxes, unsupported = selections[index]
        if unsupported or not exact:
            _finding(findings, 'matrix-conformance', 'indeterminate', key,
                     'unsupported-or-incomplete-effective-policy')
            _finding(findings, 'stage-separation', 'indeterminate', key,
                     'unsupported-or-incomplete-effective-policy')
            _finding(findings, 'shadowing', 'indeterminate', key,
                     'unsupported-or-incomplete-effective-policy')
            _finding(findings, 'reachability', 'indeterminate', key,
                     'end-to-end-route-nat-and-enforcement-not-evaluated')
        if rule['action'] == 'allow':
            if any(net.prefixlen == 0 for net in (*sources, *destinations)):
                _finding(findings, 'broad-allow', 'observation', key, 'unrestricted-address-selector')
            if any(service['protocol'] == 'any' or (service['protocol'] in (6, 17)
                    and service['port_start'] == 0 and service['port_end'] == 65535)
                   for service in rule['services']):
                _finding(findings, 'broad-allow', 'observation', key, 'unrestricted-service-selector')
        if exact and not unsupported:
            signature = (rule['action'], tuple(sorted(set(boxes))))
            if signature in signatures:
                _finding(findings, 'duplicate-rule', 'observation', key,
                         'same-match-and-action', [signatures[signature]])
            signatures.setdefault(signature, key)
        dimensions = ((source_index, sources), (destination_index, destinations),
                      (service_index, rule['services']))
        selected_index, selectors = min(dimensions, key=lambda pair: pair[0].estimate(pair[1]))
        candidates = sorted(number for number in selected_index.overlap(selectors) if number < index)
        fragments = list(boxes)
        overlaps = []
        for offset, earlier in enumerate(candidates):
            if offset >= _CANDIDATE_LIMIT:
                _finding(findings, 'shadowing', 'indeterminate', key, 'candidate-comparison-limit')
                fragments = None
                break
            previous = rules[earlier]
            previous_boxes = selections[earlier][2]
            comparisons += 1
            if not any(_intersection(box, ancestor) for box in boxes for ancestor in previous_boxes):
                continue
            overlaps.append(previous['id'])
            if previous['action'] != rule['action']:
                _finding(findings, 'conflicting-overlap', 'observation' if exact else 'indeterminate',
                         key, 'ordered-opposite-actions' if exact else 'overlap-effect-unresolved',
                         [previous['id']])
            if exact:
                try:
                    fragments = _subtract_all(fragments, previous_boxes)
                except OverflowError:
                    _finding(findings, 'shadowing', 'indeterminate', key, 'symbolic-fragment-limit')
                    fragments = None
                    break
                if not fragments:
                    break
        if not exact or fragments is None:
            if fragments is None:
                _finding(findings, 'matrix-conformance', 'indeterminate', key,
                         'effective-fragment-coverage-unresolved')
                _finding(findings, 'stage-separation', 'indeterminate', key,
                         'effective-fragment-coverage-unresolved')
            continue
        if overlaps:
            _finding(findings, 'shadowing', 'observation', key,
                     'fully-shadowed' if not fragments else 'partially-shadowed', overlaps)
        # Default-deny evaluates fallback behavior; ordinary allow fragments
        # describe new-connection configuration at this exact enforcement point.
        try:
            local_rows, local_findings = [], {}
            for fragment in fragments:
                _communication(rule, fragment, partitions, networks, matrix, traffic, stage_policy,
                               local_findings, local_rows)
                if len(local_rows) > _FRAGMENT_LIMIT:
                    raise OverflowError('Network partition limit')
            communications.extend(local_rows)
            findings.update(local_findings)
        except OverflowError:
            _finding(findings, 'matrix-conformance', 'indeterminate', key, 'network-partition-limit')
    return len(active) if exact else 0, comparisons


def _method_binding(manifest_path):
    if manifest_path is None:
        relative = Path('skills/it-role-workflows/references/technical-security-evidence-methods.v1.json')
        module = Path(__file__).resolve()
        candidates = [module.parents[i] / relative for i in (1, 2)]
        manifest_path = next((candidate for candidate in candidates if candidate.is_file()), None)
        if manifest_path is None:
            raise ValueError('Specify the installed technical evidence method manifest')
    raw = Path(manifest_path).read_bytes()
    _strict_json(raw)
    manifest = load_method_manifest(raw)
    method = manifest.methods.get('network-segmentation')
    evidence_format = manifest.formats.get('network-segmentation-finding')
    if not method or method['revision'] != '1' or not evidence_format or evidence_format['revision'] != '1':
        raise ValueError('Unsupported network assessment method revision')
    mapping = {}
    for identity in method['criteria']:
        criterion = manifest.criteria[identity]
        if criterion['revision'] != '1' or 'network-segmentation-finding' not in criterion['formats']:
            raise ValueError('Unsupported network criterion revision or format')
        for check in criterion.get('check_ids', []):
            if check in mapping:
                raise ValueError('Ambiguous network criterion mapping')
            mapping[check] = {'id': identity, 'revision': criterion['revision']}
    if set(mapping) != set(_CHECKS):
        raise ValueError('Incomplete network criterion mapping')
    binding = {'id': method['id'], 'revision': method['revision'], 'manifest_revision': manifest.revision,
               'manifest_sha256': manifest.digest, 'criteria': mapping}
    from jsonschema import Draft202012Validator
    schema = json.loads((_SCHEMA_DIR / 'network-segmentation-findings-v1.schema.json').read_bytes())
    if not Draft202012Validator(schema['properties']['method']).is_valid(binding):
        raise ValueError('Unsupported network criterion mapping')
    return binding


def analyze(evidence, *, input_sha256=None, manifest_path=None):
    """Analyze normalized, supplied evidence under the declared local model.

    Args:
        evidence: Versioned, schema-conforming network evidence object.
        input_sha256: Optional digest of the original supplied file bytes.
        manifest_path: Optional exact installed technical evidence method manifest path.

    Returns:
        Private structured findings and communication comparison report.
    Raises:
        ValueError: Malformed schema, conflicting identity or invalid binding.
    """
    if input_sha256 is not None and (not isinstance(input_sha256, str)
                                    or not re.fullmatch(r'[0-9a-f]{64}', input_sha256)):
        raise ValueError('Invalid supplied evidence digest')
    _validate_schema(evidence, 'network-segmentation-evidence-v1.schema.json')
    method = _method_binding(manifest_path)
    findings, communications = {}, []
    indexes, objects, networks, approved = _intake(evidence, findings)
    as_of = _instant(evidence['as_of'])
    matrix = _prepare_matrix(indexes)
    traffic = _prepare_traffic(indexes, networks, as_of)
    _check_controls(indexes['enforcement_points'], findings)
    by_policy = defaultdict(list)
    for rule in indexes['rules'].values():
        _known(indexes['policies'], rule['policy'], 'rule policy')
        by_policy[rule['policy']].append(rule)
    by_policy_scope = defaultdict(list)
    for identity, policy in indexes['policies'].items():
        by_policy_scope[(policy['enforcement_point'], policy['scope'])].append(identity)
    covered_points = {policy['enforcement_point'] for policy in indexes['policies'].values()}
    for identity in set(indexes['enforcement_points']) - covered_points:
        _finding(findings, 'policy-coverage', 'indeterminate', identity, 'missing-enforcement-policy')
    for identity, path in indexes['paths'].items():
        if not path['enforcement_points'] or any(point not in covered_points for point in path['enforcement_points']):
            _finding(findings, 'policy-coverage', 'indeterminate', identity, 'path-enforcement-coverage-unresolved',
                     path['enforcement_points'])
        if (path['coverage'] != 'complete' or not path['route_refs'] or not path['endpoint_refs']
                or not path['nat_refs'] or (any(indexes['enforcement_points'][point]['vendor'] in ('azure-firewall', 'palo-alto-ngfw')
                    for point in path['enforcement_points']) and not path['cloud_control_refs'])):
            _finding(findings, 'reachability', 'indeterminate', identity,
                     'path-topology-or-control-evidence-incomplete')
        else:
            _finding(findings, 'reachability', 'indeterminate', identity,
                     'end-to-end-route-nat-and-enforcement-not-evaluated')
    partitions = _NetworkPartitions(networks, approved)
    exact_rules, comparisons = 0, 0
    stage_policy = evidence['matrix_coverage'], evidence['cross_stage_policy']
    for identity, policy in indexes['policies'].items():
        _validate_policy(policy, indexes['enforcement_points'])
        competing = [other for other in by_policy_scope[(policy['enforcement_point'], policy['scope'])]
                     if other != identity]
        count, checked = _analyze_policy(policy, by_policy[identity], objects, partitions, networks,
                                         matrix, traffic, stage_policy, findings, communications, as_of,
                                         competing)
        exact_rules += count
        comparisons += checked
    # Approved requirements and observed traffic have independent records even
    # when no definite configured candidate can be established.
    for requirement in indexes['communication_requirements'].values():
        communications.append({'rule': None, 'source_network': None, 'destination_network': None,
                               'approved': 'approved' if requirement['decision'] == 'allow' else 'prohibited',
                               'configured': 'indeterminate', 'observed': 'indeterminate',
                               'observed_action': 'unknown', 'reachable': 'indeterminate',
                               'requirement_refs': [requirement['id']], 'traffic_refs': [], 'flow': None})
    for observation in indexes['observed_traffic'].values():
        source, destination = observation['source_network'], observation['destination_network']
        src_net, dst_net = networks[source], networks[destination]
        refs, flow = [], None
        approval = 'indeterminate'
        if src_net.version == dst_net.version:
            box = (src_net.version, _range(src_net), _range(dst_net), *_service(observation['service']))
            assessments = _matrix_results(box, approved.get(source), approved.get(destination), matrix)
            outcomes = {assessment[1] for assessment in assessments}
            refs = sorted({ref for assessment in assessments for ref in assessment[2]})
            approval = next(iter(outcomes)) if len(outcomes) == 1 else 'indeterminate'
            flow = _flow(box)
        communications.append({'rule': None, 'source_network': source, 'destination_network': destination,
                               'approved': approval, 'configured': 'indeterminate',
                               'observed': 'observed' if observation['count'] > 0 else 'indeterminate',
                               'observed_action': observation['action'], 'reachable': 'indeterminate',
                               'requirement_refs': refs, 'traffic_refs': [observation['id']], 'flow': flow})
        if observation['count'] > 0:
            action = observation['action']
            scope = [source, destination, observation['enforcement_point'], *refs]
            if action == 'allow' and approval == 'prohibited':
                _finding(findings, 'matrix-conformance', 'observation', observation['id'],
                         'observed-permitted-traffic-differs-from-current-matrix', scope)
            elif action == 'deny':
                _finding(findings, 'matrix-conformance', 'observation', observation['id'],
                         'observed-denied-traffic-at-enforcement-point', scope)
            elif approval == 'indeterminate' or action == 'unknown':
                _finding(findings, 'matrix-conformance', 'indeterminate', observation['id'],
                         'observed-traffic-matrix-scope-unresolved', scope)
    counts = {check: {status: 0 for status in ('conforming', 'deviation', 'indeterminate', 'observation')}
              for check in _CHECKS}
    for finding in findings.values():
        counts[finding['check']][finding['status']] += 1
    result = {'schema': 'jai.network-segmentation-findings/v1',
              'assessment_id': evidence['assessment_id'], 'scope_ref': evidence['scope_ref'],
              'input_sha256': input_sha256 or _digest(evidence), 'method': method,
              'findings': list(findings.values()), 'communications': communications,
              'unmapped_networks': sorted(set(networks) - set(approved)),
              'coverage': {'rules': len(indexes['rules']),
                           'enabled_rules': sum(rule['enabled'] for rule in evidence['rules']),
                           'exact_policy_rules': exact_rules, 'candidate_comparisons': comparisons,
                           'checks': list(_CHECKS), 'findings_by_check': counts,
                           'policies_evaluated': len(indexes['policies']),
                           'configured_fragments': sum(row['rule'] is not None for row in communications),
                           'limitations': ['New connection policy scope only; no route, NAT, endpoint or end-to-end simulation.',
                                           'Control observations require attributable professional examination.',
                                           'Rule expiry, logging and breadth need client-policy interpretation.',
                                           'Fragment bounds retain indeterminate findings.']}}
    return result


def project_findings(report, selected_ids, permissions, *, recipient, now, key):
    """Project exact selected findings with current verified referral permissions.

    Args:
        report: Private local report emitted by analyze.
        selected_ids: Explicit selection of report finding identifiers.
        permissions: Permission rows verified by the governing authority mechanism.
        recipient: Exact authorized assessment receiving duty.
        now: Timezone-aware current datetime for referral checks.
        key: Secret bytes (at least 32) retained locally for stable pseudonyms.

    Returns:
        Strict field allowlist of compact pseudonymous technical findings.
    Raises:
        ValueError: Missing, expired, ambiguous or mismatched permissions.
    """
    _validate_schema(report, 'network-segmentation-findings-v1.schema.json')
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError('Projection requires a locally retained pseudonym key')
    selected_ids = list(selected_ids)
    permissions = list(permissions)
    if len(set(selected_ids)) != len(selected_ids):
        raise ValueError('Duplicate finding selection')
    indexed = _index(report['findings'], 'finding')
    report_digest = _digest(report)
    projected = []
    for identity in selected_ids:
        _known(indexed, identity, 'selected finding')
        row = indexed[identity]
        candidates = [permission for permission in permissions if permission.get('finding') == identity]
        if len(candidates) != 1:
            raise ValueError('Finding transfer held')
        referral = {'report_sha256': report_digest, 'finding': identity, 'recipient': recipient,
                    'scope': report['scope_ref'], 'purpose': 'security-assessment',
                    'permission': candidates[0]['id']}
        if evaluate_referral_precondition(referral, permissions, now=now) != 'eligible':
            raise ValueError('Finding transfer held')
        def pseudonym(value):
            return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()
        projected.append({'id': pseudonym(identity), 'subject': pseudonym(row['subject']),
                          'check': row['check'], 'status': row['status'], 'reason': row['reason'],
                          'criterion': report['method']['criteria'][row['check']],
                          'related_refs': [pseudonym(ref) for ref in row['related_refs']]})
    return {'schema': 'jai.network-segmentation-projection/v1',
            'report_ref': hmac.new(key, report_digest.encode(), hashlib.sha256).hexdigest(),
            'findings': projected}


def main(argv=None):
    """Read an explicit local JSON file and create a private report.

    Args:
        argv: Optional CLI evidence and fresh output paths.
    Returns:
        Zero after creating the report.
    Raises:
        SystemExit: Invalid evidence or an unavailable private output.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--manifest', type=Path)
    args = parser.parse_args(argv)
    try:
        raw = args.evidence.read_bytes()
        result = analyze(_strict_json(raw), input_sha256=hashlib.sha256(raw).hexdigest(),
                         manifest_path=args.manifest)
        descriptor = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'w', encoding='utf-8') as output:
            json.dump(result, output, indent=2)
            output.write('\n')
        return 0
    except (ValueError, OSError):
        parser.exit(2, 'Network assessment held: invalid evidence or unavailable private output.\n')


if __name__ == '__main__':
    raise SystemExit(main())
