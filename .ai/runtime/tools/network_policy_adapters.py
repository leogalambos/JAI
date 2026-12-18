# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Normalize approved local firewall evidence into the network assessment model."""

import argparse
import hashlib
import ipaddress
import json
import os
import re
from pathlib import Path

from network_segmentation import _digest, _index, _networks, _service, _strict_json, _validate_schema


_FORMATS = {
    'check-point-management-ranges/v2.2.1': 'check-point',
    'azure-firewall-arm-policy/v1': 'azure-firewall',
    'pan-os-reviewed-policy/v1': 'palo-alto-ngfw',
}
_ANY_SERVICE = {'protocol': 'any', 'port_start': 0, 'port_end': 65535}


def _require(condition, label):
    if not condition:
        raise ValueError(f'Invalid adapter field: {label}')


def _mapping(value, label):
    _require(isinstance(value, dict), label)
    return value


def _list(value, label):
    _require(isinstance(value, list), label)
    return value


def _string(value, label):
    _require(isinstance(value, str) and bool(value.strip()), label)
    return value


def _integer(value, label):
    _require(type(value) is int and value >= 0, label)
    return value


def _range_cidrs(start, end):
    first, last = ipaddress.ip_address(start), ipaddress.ip_address(end)
    return [str(net) for net in ipaddress.summarize_address_range(first, last)]


def _address(value):
    if '-' in value:
        return _range_cidrs(*value.split('-', 1))
    return [str(ipaddress.ip_network(value, strict=True))]


def _port(value):
    if value == '*':
        return 0, 65535
    parts = str(value).split('-')
    _require(len(parts) <= 2 and all(part.isdecimal() for part in parts), 'port')
    start, end = int(parts[0]), int(parts[-1])
    _require(0 <= start <= end <= 65535, 'port interval')
    return start, end


def _port_service(protocol, start, end):
    service = {'protocol': protocol, 'port_start': start, 'port_end': end}
    _service(service)
    return service


class _Builder:
    def __init__(self, envelope, digest):
        self.vendor = _FORMATS[envelope['format']]
        self.policy_id = 'policy-' + _digest([self.vendor, envelope['policy_id'], envelope['enforcement_point']])
        self.envelope = envelope
        self.digest = digest
        self.objects = {}
        self.rules = []
        self.limitations = set()

    def source(self, locator):
        return {'ref': self.envelope['source_ref'], 'revision': self.envelope['source_revision'],
                'sha256': self.digest, 'locator': locator}

    def address_object(self, identity, cidrs, locator):
        if not cidrs:
            return []
        canonical = tuple(str(net) for net in _networks(cidrs))
        key = 'address-' + _digest([self.policy_id, identity])
        record = {'id': key, 'cidrs': list(canonical), 'source': self.source(locator)}
        if key in self.objects:
            _require(self.objects[key]['cidrs'] == record['cidrs'], 'conflicting address identity')
        else:
            self.objects[key] = record
        return [key]

    def rule(self, identity, original_policy, hierarchy, priority, locator, *,
             sources, destinations, services, action, enabled, logging, unsupported,
             source_zones=(), destination_zones=(), nat_refs=()):
        key = 'rule-' + _digest([self.policy_id, original_policy, hierarchy, identity])
        if not sources or not destinations or not services:
            unsupported.append('incomplete-normalized-selectors')
        _require(isinstance(enabled, bool), 'enabled')
        self.rules.append({
            'id': key, 'vendor': self.vendor, 'policy': self.policy_id,
            'original_id': identity, 'original_policy_id': original_policy,
            'enforcement_point': self.envelope['enforcement_point'], 'scope': self.envelope['scope'],
            'order': len(self.rules) + 1, 'priority': list(priority), 'hierarchy': hierarchy,
            'source_selectors': sources, 'destination_selectors': destinations,
            'source_zones': list(source_zones), 'destination_zones': list(destination_zones),
            'services': services, 'action': action, 'enabled': enabled, 'logging': logging,
            'nat_refs': list(nat_refs), 'approval_ref': None, 'exception_ref': None,
            'expires_at': None, 'hit_observation': None,
            'unsupported_features': sorted(set(unsupported)), 'source': self.source(locator),
        })

    def finish(self, hierarchy, families=(4, 6)):
        _require(len({row['id'] for row in self.rules}) == len(self.rules), 'duplicate rule identity')
        if any(row['enabled'] and row['unsupported_features'] for row in self.rules):
            self.limitations.add('enabled-unsupported-rule-features')
        exact = not self.limitations and self.envelope['semantic_review_ref'] and self.envelope['nat_status'] == 'not-applicable'
        policy = {
            'id': self.policy_id, 'vendor': self.vendor,
            'original_id': self.envelope['policy_id'], 'enforcement_point': self.envelope['enforcement_point'],
            'scope': self.envelope['scope'], 'hierarchy': hierarchy,
            'semantics': 'ordered-first-match-ip-service/v1' if exact else 'unsupported',
            'coverage': 'complete' if exact else 'partial', 'address_families': list(families),
            'default_action': self.envelope['default_action'], 'nat_status': self.envelope['nat_status'],
            'limitations': sorted(self.limitations), 'source': self.source('payload'),
            'semantic_review_ref': self.envelope['semantic_review_ref'],
        }
        return {'schema': 'jai.network-policy-normalization/v1',
                'scope_ref': self.envelope['assessment_scope_ref'],
                'address_objects': list(self.objects.values()), 'policies': [policy],
                'rules': self.rules,
                'coverage': {'format': self.envelope['format'], 'rules': len(self.rules),
                             'complete': bool(exact), 'limitations': sorted(self.limitations)}}


def _cp_flatten(rows, location, ancestors=()):
    for number, row in enumerate(_list(rows, 'Check Point rulebase')):
        _mapping(row, 'Check Point rule')
        uid = _string(row.get('uid'), 'Check Point UID')
        locator = f'{location}/{number}'
        if row.get('type') == 'access-section':
            yield from _cp_flatten(row.get('rulebase'), locator + '/rulebase', (*ancestors, uid))
        else:
            _require(row.get('type') == 'access-rule', 'Check Point rule type')
            yield row, locator, ancestors


def _cp_range_addresses(raw, unsupported):
    raw = _mapping(raw, 'Check Point address ranges')
    if set(raw) - {'ipv4', 'ipv6', 'others', 'excluded-others'}:
        unsupported.append('unknown-address-range-feature')
    if raw.get('others') or raw.get('excluded-others'):
        unsupported.append('unresolved-address-object')
    cidrs = []
    for family in ('ipv4', 'ipv6'):
        for entry in _list(raw.get(family, []), 'address ranges'):
            ranges = _range_cidrs(entry['start'], entry['end'])
            _require(all(ipaddress.ip_network(cidr).version == int(family[-1]) for cidr in ranges),
                     'address family')
            cidrs.extend(ranges)
    return cidrs


def _cp_name(dictionary, uid, kind=None):
    if isinstance(uid, dict):
        entry = uid
    else:
        entry = dictionary.get(uid, {})
    if kind and entry.get('type') != kind:
        return None
    return entry.get('name')


def _cp_services(raw, dictionary, unsupported):
    raw = _mapping(raw, 'Check Point service ranges')
    if set(raw) - {'tcp', 'udp', 'others', 'excluded-others'}:
        unsupported.append('unknown-service-range-feature')
    services = []
    for name, protocol in (('tcp', 6), ('udp', 17)):
        for entry in _list(raw.get(name, []), 'service ranges'):
            start, end = int(entry['start']), int(entry['end'])
            _require(0 <= start <= end <= 65535, 'service port')
            services.append(_port_service(protocol, start, end))
    for other in _list(raw.get('others', []), 'other services'):
        if _cp_name(dictionary, other, 'CpmiAnyObject') == 'Any':
            services.append(_ANY_SERVICE.copy())
        else:
            unsupported.append('unresolved-service-object')
    if raw.get('excluded-others'):
        unsupported.append('excluded-service-object')
    return services


def _check_point(builder, payload):
    package = _string(payload.get('package_uid'), 'Check Point package UID')
    layer = _string(payload.get('layer_uid'), 'Check Point layer UID')
    for flag in ('single_ordered_layer', 'implied_rules_resolved', 'target_scope_verified'):
        if payload.get(flag) is not True:
            builder.limitations.add('check-point-' + flag.replace('_', '-') + '-unverified')
    # Native ranges expand static objects, but they do not prove installed
    # package scope, implied-rule ordering or the semantics of another layer.
    pages = _list(payload.get('pages'), 'Check Point pages')
    dictionary = {}
    flat = []
    totals = set()
    for number, page in enumerate(pages):
        _require(page.get('uid') == layer, 'Check Point layer UID')
        totals.add(_integer(page.get('total'), 'Check Point total'))
        for obj in _list(page.get('objects-dictionary'), 'Check Point object dictionary'):
            uid = _string(obj.get('uid'), 'object UID')
            prior = dictionary.get(uid)
            _require(prior is None or prior == obj, 'conflicting object dictionary')
            dictionary[uid] = obj
        records = list(_cp_flatten(page.get('rulebase'), f'payload/pages/{number}/rulebase'))
        orders = [_integer(rule.get('rule-number'), 'Check Point rule number') for rule, _, _ in records]
        if orders and orders != list(range(page.get('from', -1), page.get('to', -1) + 1)):
            builder.limitations.add('check-point-page-range-incomplete')
        flat.extend(records)
    orders = [row['rule-number'] for row, _, _ in flat]
    _require(len(set(orders)) == len(orders), 'duplicate Check Point rule order')
    if len(totals) != 1 or sorted(orders) != list(range(1, next(iter(totals), 0) + 1)):
        builder.limitations.add('check-point-page-coverage-incomplete')
    targets = _list(payload.get('applicable_target_uids'), 'Check Point target UIDs')
    for row, locator, sections in sorted(flat, key=lambda entry: entry[0]['rule-number']):
        uid = row['uid']
        unsupported = []
        hierarchy = [package, layer, *sections]
        sources = builder.address_object(uid + ':source',
                                         _cp_range_addresses(row.get('source-ranges'), unsupported), locator)
        destinations = builder.address_object(uid + ':destination',
                                              _cp_range_addresses(row.get('destination-ranges'), unsupported), locator)
        services = _cp_services(row.get('service-ranges'), dictionary, unsupported)
        action_name = _cp_name(dictionary, row.get('action'), 'RulebaseAction')
        action = {'Accept': 'allow', 'Drop': 'deny', 'Reject': 'deny'}.get(action_name, 'unknown')
        if action == 'unknown':
            unsupported.append('unresolved-or-inline-action')
        for field in ('source-negate', 'destination-negate', 'service-negate', 'content-negate'):
            if row.get(field):
                unsupported.append('negated-selector')
        for field in ('vpn', 'content', 'time'):
            values = _list(row.get(field), 'Check Point ' + field)
            if not values or any(_cp_name(dictionary, value, 'CpmiAnyObject') != 'Any' for value in values):
                unsupported.append('conditional-' + field)
        settings = _mapping(row.get('action-settings', {}), 'Check Point action settings')
        if row.get('inline-layer') or settings.get('enable-identity-captive-portal'):
            unsupported.append('inline-layer-or-identity')
        if set(settings) - {'enable-identity-captive-portal'} or row.get('content-direction') != 'any':
            unsupported.append('unreviewed-action-or-content-setting')
        if not set(_list(row.get('install-on'), 'Check Point targets')) & set(targets):
            unsupported.append('unresolved-install-target')
        track = row.get('track', {})
        track_name = _cp_name(dictionary, track.get('type'), 'Track')
        logging = 'enabled' if track_name in ('Log', 'Detailed Log', 'Extended Log') else (
            'disabled' if track_name == 'None' else 'unknown')
        known_fields = {'uid', 'name', 'type', 'enabled', 'install-on', 'source-ranges', 'destination-ranges',
                        'service-ranges', 'vpn', 'action', 'action-settings', 'content', 'content-negate',
                        'content-direction', 'time', 'rule-number', 'track', 'domain', 'meta-info', 'comments',
                        'custom-fields', 'source-negate', 'destination-negate', 'service-negate', 'inline-layer'}
        if set(row) - known_fields:
            unsupported.append('unreviewed-native-fields')
        builder.rule(uid, layer, hierarchy, [row['rule-number']], locator,
                     sources=sources, destinations=destinations, services=services, action=action,
                     enabled=row.get('enabled'), logging=logging, unsupported=unsupported)
    return builder.finish([package, layer])


def _azure_addresses(builder, row, field, ipgroups, identity, locator, unsupported):
    selectors = _list(row.get(field + 'Addresses', []), 'Azure addresses')
    cidrs = []
    for selector in selectors:
        try:
            cidrs.extend(['0.0.0.0/0'] if selector == '*' else _address(selector))
        except (ValueError, TypeError):
            unsupported.append('unresolved-service-tag-or-address')
    for group in _list(row.get(field + 'IpGroups', []), 'Azure IP group refs'):
        if group not in ipgroups:
            unsupported.append('unresolved-ip-group')
        else:
            cidrs.extend(ipgroups[group])
    if any(ipaddress.ip_network(cidr).version != 4 for cidr in cidrs):
        unsupported.append('unsupported-ipv6-scope')
    return builder.address_object(identity + ':' + field, cidrs, locator)


def _azure_services(row, unsupported):
    protocols = _list(row.get('ipProtocols', []), 'Azure IP protocols')
    ports = [_port(value) for value in _list(row.get('destinationPorts', []), 'Azure ports')]
    services = []
    for protocol in protocols:
        if protocol == 'Any':
            if row.get('destinationPorts') == ['*']:
                services.append(_ANY_SERVICE.copy())
            else:
                services.extend(_port_service(p, *interval) for p in (6, 17) for interval in ports)
        elif protocol in ('TCP', 'UDP'):
            services.extend(_port_service(6 if protocol == 'TCP' else 17, *interval) for interval in ports)
        elif protocol == 'ICMP' and ports == [(0, 65535)]:
            services.append(_port_service(1, 0, 65535))
        else:
            unsupported.append('unsupported-ip-protocol')
    return services


def _azure(builder, payload):
    for flag in ('hierarchy_complete', 'platform_filters_resolved', 'ip_only_scope_verified'):
        if payload.get(flag) is not True:
            builder.limitations.add('azure-' + flag.replace('_', '-') + '-unverified')
    ipgroups = {}
    for group in _list(payload.get('ip_groups', []), 'Azure IP groups'):
        uid = _string(group.get('id'), 'Azure IP group identity')
        _require(uid not in ipgroups, 'duplicate Azure IP group')
        ipgroups[uid] = [cidr for value in _list(group.get('properties', {}).get('ipAddresses'), 'IP group addresses')
                         for cidr in _address(value)]
    chain = _list(payload.get('policy_chain'), 'Azure policy chain')
    hierarchy, groups, identities = [], [], set()
    _require(builder.envelope['default_action'] in ('deny', 'unknown'), 'Azure documented default action')
    if builder.envelope['default_action'] == 'unknown':
        builder.limitations.add('azure-default-deny-scope-unresolved')
    type_rank = {'NatRule': 0, 'NetworkRule': 1, 'ApplicationRule': 2}
    for depth, node in enumerate(chain):
        policy = _mapping(node.get('policy'), 'Azure ARM policy')
        identity = _string(policy.get('id'), 'Azure policy identity')
        _require(identity not in identities, 'duplicate Azure policy')
        identities.add(identity)
        parent = policy.get('properties', {}).get('basePolicy') or {}
        if parent.get('id') != (hierarchy[-1] if hierarchy else None):
            builder.limitations.add('azure-parent-policy-unresolved')
        hierarchy.append(identity)
        group_priorities = set()
        for group in _list(node.get('rule_collection_groups'), 'Azure rule collection groups'):
            group_id = _string(group.get('id'), 'Azure rule collection group identity')
            _require(group_id.casefold().startswith(identity.casefold() + '/rulecollectiongroups/'),
                     'Azure rule collection group parent')
            props = _mapping(group.get('properties'), 'Azure rule collection group properties')
            priority = _integer(props.get('priority'), 'Azure group priority')
            _require(100 <= priority <= 65000 and priority not in group_priorities, 'Azure group priority')
            group_priorities.add(priority)
            collection_priorities = set()
            for collection in _list(props.get('ruleCollections'), 'Azure rule collections'):
                name = _string(collection.get('name'), 'Azure collection name')
                cp = _integer(collection.get('priority'), 'Azure collection priority')
                _require(100 <= cp <= 65000 and cp not in collection_priorities, 'Azure collection priority')
                collection_priorities.add(cp)
                rows = _list(collection.get('rules'), 'Azure rules')
                types = {row.get('ruleType') for row in rows}
                _require(len(types) <= 1, 'mixed Azure rule collection types')
                if not rows:
                    continue
                rank = type_rank.get(next(iter(types)), 3)
                for offset, row in enumerate(rows):
                    groups.append(((rank, depth, priority, cp, offset), identity, group_id, name, collection, row))
    _require(hierarchy and hierarchy[-1] == builder.envelope['policy_id'], 'Azure selected policy identity')
    for priority, identity, group, name, collection, row in sorted(groups, key=lambda entry: entry[0]):
        rule_name = _string(row.get('name'), 'Azure rule name')
        locator = f'{group}/{name}/{rule_name}'
        rule_identity = f'{group}/{name}/{rule_name}'
        unsupported = []
        rule_type = row.get('ruleType')
        if rule_type != 'NetworkRule' or collection.get('ruleCollectionType') != 'FirewallPolicyFilterRuleCollection':
            unsupported.append('unsupported-collection-or-rule-type')
        action = {'Allow': 'allow', 'Deny': 'deny'}.get(collection.get('action', {}).get('type'), 'unknown')
        if action == 'unknown':
            unsupported.append('non-filter-action')
        sources = _azure_addresses(builder, row, 'source', ipgroups, rule_identity, locator, unsupported)
        destinations = _azure_addresses(builder, row, 'destination', ipgroups, rule_identity, locator, unsupported)
        services = _azure_services(row, unsupported)
        supported_fields = {'name', 'description', 'ruleType', 'sourceAddresses', 'destinationAddresses',
                            'sourceIpGroups', 'destinationIpGroups', 'ipProtocols', 'destinationPorts'}
        if any(value for field, value in row.items() if field not in supported_fields):
            unsupported.append('unreviewed-native-fields')
        builder.rule(rule_identity, identity, [identity, group, name], priority, locator,
                     sources=sources, destinations=destinations, services=services, action=action,
                     enabled=True, logging='unknown', unsupported=unsupported,
                     nat_refs=[rule_identity] if rule_type == 'NatRule' else [])
    return builder.finish(hierarchy, families=(4,))


def _palo(builder, payload):
    # This format is a reviewed normalized extract, not a guessed XML/REST
    # response. Vendor order is reconstructed from the documented hierarchy.
    for flag in ('hierarchy_complete', 'zone_scope_resolved', 'defaults_resolved', 'conditional_controls_resolved'):
        if payload.get(flag) is not True:
            builder.limitations.add('pan-os-' + flag.replace('_', '-') + '-unverified')
    chain = [_string(item, 'PAN-OS context') for item in _list(payload.get('device_group_chain'), 'PAN-OS group chain')]
    _require(chain and chain[0] == 'shared' and len(chain) == len(set(chain)), 'PAN-OS group chain')
    addresses = {}
    for number, obj in enumerate(_list(payload.get('address_objects'), 'PAN-OS address objects')):
        identity = _string(obj.get('id'), 'PAN-OS address identity')
        _require(identity not in addresses, 'duplicate PAN-OS object')
        addresses[identity] = ([_string(cidr, 'PAN-OS CIDR') for cidr in _list(obj.get('cidrs'), 'PAN-OS CIDRs')],
                               f'payload/address_objects/{number}')
    blocks = {}
    for block in _list(payload.get('blocks'), 'PAN-OS rule blocks'):
        context, kind = block.get('context'), block.get('kind')
        _require((context in chain and kind in ('pre', 'post')) or
                 (context == builder.envelope['policy_id'] and kind in ('local', 'default')),
                 'PAN-OS rule block')
        _require((context, kind) not in blocks, 'duplicate PAN-OS rule block')
        blocks[(context, kind)] = _list(block.get('rules'), 'PAN-OS rules')
    expected = ([(context, 'pre') for context in chain] +
                [(builder.envelope['policy_id'], 'local')] +
                [(context, 'post') for context in reversed(chain)] +
                [(builder.envelope['policy_id'], 'default')])
    if set(expected) != set(blocks):
        builder.limitations.add('pan-os-missing-rule-block')
    for rank, (context, kind) in enumerate(expected):
        for offset, row in enumerate(blocks.get((context, kind), [])):
            name = _string(row.get('name'), 'PAN-OS rule identity')
            locator = f'payload/{context}/{kind}/{name}'
            unsupported = []
            selectors = []
            for field in ('source', 'destination'):
                resolved = []
                for item in _list(row.get(field), 'PAN-OS selector'):
                    if item == 'any':
                        resolved.append('*')
                    elif item in addresses:
                        cidrs, object_locator = addresses[item]
                        resolved.extend(builder.address_object(item, cidrs, object_locator))
                    else:
                        unsupported.append('unresolved-address-object')
                selectors.append(resolved)
            zones = [_list(row.get(field), 'PAN-OS security zones') for field in ('from_zones', 'to_zones')]
            # Even an approved operator review cannot silently erase a zone
            # match. Only a genuine universal zone selector is implemented.
            if any(zone != ['any'] for zone in zones):
                unsupported.append('zone-constrained-rule')
            services = _list(row.get('services'), 'PAN-OS services')
            for service in services:
                _service(service)
            if row.get('applications') != ['any'] or row.get('users') != ['any']:
                unsupported.append('app-id-or-user-id-selector')
            if row.get('conditional_features'):
                unsupported.append('conditional-policy-feature')
            if row.get('negate_source') is not False or row.get('negate_destination') is not False:
                unsupported.append('negated-selector')
            action = {'allow': 'allow', 'deny': 'deny', 'drop': 'deny'}.get(row.get('action'), 'unknown')
            if action == 'unknown':
                unsupported.append('unsupported-policy-action')
            logging = 'enabled' if row.get('log_start') is True or row.get('log_end') is True else (
                'disabled' if row.get('log_start') is False and row.get('log_end') is False else 'unknown')
            known = {'name', 'source', 'destination', 'from_zones', 'to_zones', 'services', 'applications',
                     'users', 'conditional_features', 'negate_source', 'negate_destination', 'action',
                     'enabled', 'log_start', 'log_end'}
            if set(row) - known:
                unsupported.append('unreviewed-normalized-fields')
            builder.rule(name, context, [context, kind], [rank, offset], locator,
                         sources=selectors[0], destinations=selectors[1], services=services,
                         action=action, enabled=row.get('enabled'), logging=logging, unsupported=unsupported,
                         source_zones=zones[0], destination_zones=zones[1])
    return builder.finish([*chain, builder.envelope['policy_id']])


def normalize_export(envelope, *, input_sha256=None):
    """Normalize a supplied vendor-specific policy export without network access.

    Args:
        envelope: Strict versioned wrapper carrying exact product export and
            review context. Supported formats are documented in the method guide.
        input_sha256: Optional SHA-256 of exact file bytes for local attribution.
    Returns:
        Canonical address objects, policies, rules, and explicit coverage.
    Raises:
        ValueError: Invalid format, ambiguous identities or malformed records.
    """
    required = {'schema', 'format', 'policy_id', 'enforcement_point', 'scope', 'source_ref',
                'source_revision', 'semantic_review_ref', 'default_action', 'nat_status', 'payload',
                'assessment_scope_ref'}
    try:
        _require(isinstance(envelope, dict) and set(envelope) == required, 'export envelope')
        _require(envelope['schema'] == 'jai.network-policy-export/v1', 'export schema')
        _require(envelope['format'] in _FORMATS, 'export format')
        for key in ('policy_id', 'enforcement_point', 'scope', 'source_ref', 'source_revision', 'assessment_scope_ref'):
            _string(envelope[key], key)
        if envelope['semantic_review_ref'] is not None:
            _string(envelope['semantic_review_ref'], 'semantic review reference')
        _require(envelope['default_action'] in ('allow', 'deny', 'unknown'), 'default action')
        _require(envelope['nat_status'] in ('not-applicable', 'known', 'unknown'), 'NAT status')
        _require(input_sha256 is None or (isinstance(input_sha256, str)
                 and re.fullmatch(r'[0-9a-f]{64}', input_sha256)), 'source digest')
        builder = _Builder(envelope, input_sha256 or _digest(envelope))
        if not envelope['semantic_review_ref']:
            builder.limitations.add('missing-semantic-review')
        if envelope['nat_status'] != 'not-applicable':
            builder.limitations.add('nat-semantics-not-evaluated')
        payload = _mapping(envelope['payload'], 'export payload')
        allowed_fields = {
            'check-point': {'package_uid', 'layer_uid', 'single_ordered_layer', 'implied_rules_resolved',
                            'target_scope_verified', 'applicable_target_uids', 'pages'},
            'azure-firewall': {'hierarchy_complete', 'platform_filters_resolved', 'ip_only_scope_verified',
                               'policy_chain', 'ip_groups'},
            'palo-alto-ngfw': {'hierarchy_complete', 'zone_scope_resolved', 'defaults_resolved',
                               'conditional_controls_resolved', 'device_group_chain', 'address_objects', 'blocks'},
        }
        if set(payload) - allowed_fields[builder.vendor]:
            builder.limitations.add('unreviewed-payload-fields')
        adapters = {'check-point': _check_point, 'azure-firewall': _azure, 'palo-alto-ngfw': _palo}
        return adapters[builder.vendor](builder, payload)
    except (AttributeError, KeyError, TypeError, IndexError, ValueError):
        # The diagnostic never includes native content, addresses or filenames.
        raise ValueError('Invalid or ambiguous supplied firewall export') from None


def assemble_evidence(baseline, normalized):
    """Combine exact supplied baseline and normalized exports for local analysis.

    Args:
        baseline: Canonical network evidence with assessment scope and inventory.
        normalized: Iterable of adapter outputs for that exact assessment scope.
    Returns:
        New canonical evidence object with merged objects, policies and rules.
    Raises:
        ValueError: Invalid contract, cross-scope output, unresolved enforcement
            point or conflicting identity.
    """
    _validate_schema(baseline, 'network-segmentation-evidence-v1.schema.json')
    result = {**baseline}
    fields = ('address_objects', 'policies', 'rules')
    for field in fields:
        result[field] = list(baseline[field])
    for document in normalized:
        _require(isinstance(document, dict) and set(document) == {
            'schema', 'scope_ref', *fields, 'coverage'}, 'normalization')
        _require(document['schema'] == 'jai.network-policy-normalization/v1'
                 and document['scope_ref'] == baseline['scope_ref'], 'assessment scope')
        for field in fields:
            result[field].extend(_list(document[field], field))
    _validate_schema(result, 'network-segmentation-evidence-v1.schema.json')
    points = _index(result['enforcement_points'], 'enforcement point')
    policies = _index(result['policies'], 'policy')
    objects = _index(result['address_objects'], 'address object')
    _require(not (set(objects) & {network['id'] for network in result['networks']}), 'address identity')
    _index(result['rules'], 'rule')
    for policy in policies.values():
        point = points.get(policy['enforcement_point'])
        _require(point is not None and point['vendor'] == policy['vendor'], 'enforcement point')
    for rule in result['rules']:
        policy = policies.get(rule['policy'])
        _require(policy is not None and all(rule[field] == policy[field]
                 for field in ('vendor', 'scope', 'enforcement_point')), 'rule policy scope')
    return result


def main(argv=None):
    """Normalize a local export into a new private JSON file.

    Args:
        argv: Optional CLI export and fresh output paths.
    Returns:
        Zero on successful normalization, including scoped partial results.
    Raises:
        SystemExit: Malformed export or unavailable output path.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    operations = parser.add_subparsers(dest='operation', required=True)
    normalize = operations.add_parser('normalize')
    normalize.add_argument('export', type=Path)
    normalize.add_argument('output', type=Path)
    assemble = operations.add_parser('assemble')
    assemble.add_argument('baseline', type=Path)
    assemble.add_argument('output', type=Path)
    assemble.add_argument('normalized', type=Path, nargs='+')
    args = parser.parse_args(argv)
    try:
        if args.operation == 'normalize':
            raw = args.export.read_bytes()
            result = normalize_export(_strict_json(raw), input_sha256=hashlib.sha256(raw).hexdigest())
        else:
            result = assemble_evidence(_strict_json(args.baseline.read_bytes()),
                                       [_strict_json(path.read_bytes()) for path in args.normalized])
        descriptor = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'w', encoding='utf-8') as output:
            json.dump(result, output, indent=2)
            output.write('\n')
        return 0
    except (ValueError, OSError):
        parser.exit(2, 'Normalization held: invalid evidence or unavailable private output.\n')


if __name__ == '__main__':
    raise SystemExit(main())
