#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Resolve local methodology data into exact, advisory engagement locks.

Only the enrollment boundary reads installed definitions. Replay uses captured
data and its enclosing lifecycle identity. A lock digest establishes integrity
within that capture and carries no decision authority.
"""
from __future__ import annotations

import argparse
import hashlib
from functools import lru_cache
import os
from pathlib import Path
import stat
import sys
from typing import Iterator

from jsonschema import Draft202012Validator

import lifecycle as lc

_ROOT = Path(__file__).resolve().parents[1]
_REGISTRY = _ROOT / 'frameworks'
_MAX_BYTES = 2 * 1024 * 1024


def load(path: str | Path):
    """Read one explicitly supplied local JSON file without following its final symlink.

    Args:
        path: Operator-selected local regular file, up to 2 MiB.
    Returns:
        NFC-normalized semantic JSON using the lifecycle integer-only format.
    Raises:
        ValueError: Invalid path, size, duplicate keys or malformed data.
        OSError: The local file could not be opened or read.
    """
    path = Path(path)
    if '..' in path.parts or str(path).startswith(('//', '\\\\')) or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError('Expected a local regular file without traversal or symlinks')
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    with os.fdopen(os.open(path, flags), 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('Expected a local regular file')
        raw = stream.read(_MAX_BYTES + 1)
    if len(raw) > _MAX_BYTES:
        raise ValueError('Framework input exceeds 2 MiB')
    try:
        return lc.loads(raw.decode('utf-8'))
    except RecursionError as exc:
        raise ValueError('Excessive framework input nesting') from exc


@lru_cache(maxsize=1)
def _registry_schema():
    """Load the v1 registry contract only for registry operations, never on import."""
    schema = load(_REGISTRY / 'registry.schema.json')
    validators = {
        name: Draft202012Validator({'$defs': schema['$defs'], '$ref': '#/$defs/' + name})
        for name in ('catalogue', 'selection', 'lock')
    }
    return digest(schema), validators


def digest(value) -> str:
    """Return SHA-256 of canonical semantic JSON for a descriptor, schema or lock body.

    Args:
        value: JSON data accepted by lifecycle.canonical, with ordered arrays.
    Returns:
        Lowercase hexadecimal identity. This is neither a signature nor an approval.
    Raises:
        ValueError: Unsupported semantic values or invalid Unicode.
    """
    return hashlib.sha256(lc.canonical(value)).hexdigest()


def _validate(name, value):
    try:
        value = lc.normal(value)
        if len(lc.canonical(value)) > _MAX_BYTES:
            raise ValueError(f'{name} exceeds 2 MiB')
        error = next(_registry_schema()[1][name].iter_errors(value), None)
    except RecursionError as exc:
        raise ValueError(f'Excessive {name} nesting') from exc
    if error:
        location = '/'.join(map(str, error.absolute_path))
        raise ValueError(f'{name}/{location}: {error.message[:240]}')
    return value


def _mapping_capability(module, mapping):
    capabilities = module['capabilities']
    capability = mapping.get('capability')
    if capability is None and len(capabilities) == 1:
        return capabilities[0]
    if capability not in capabilities:
        raise ValueError(f"{module['id']}: mapping needs an exact supported capability")
    return capability


def _catalogue(modules, *, captured=False):
    index = {}
    for module in _validate('catalogue', modules):
        ident = module['id']
        if ident in index:
            raise ValueError(f'Duplicate module: {ident}')
        index[ident] = module
        mapped = {_mapping_capability(module, item) for item in module['mappings']}
        if mapped != set(module['capabilities']):
            raise ValueError(f'{ident}: each capability needs a mapping')
        if len({item['concept'] for item in module['mappings']}) != len(module['mappings']):
            raise ValueError(f'{ident}: duplicate mapping concept')
        if set(module['requires']) & set(module['conflicts'] + module['excludes']):
            raise ValueError(f'{ident}: dependency is also excluded')
        if set(module['requires']) & set(module['optional']):
            raise ValueError(f'{ident}: dependency is both required and optional')
    visited = set()

    def visit(ident, stack):
        if ident in stack:
            raise ValueError(f'Module dependency cycle at {ident}')
        if ident in visited:
            return
        module = index[ident]
        for field in ('requires', 'optional', 'conflicts', 'excludes'):
            for other in module[field]:
                if other not in index:
                    if captured and field != 'requires':
                        continue
                    raise ValueError(f'{ident}: unknown {field} module {other}')
                if other == ident:
                    raise ValueError(f'{ident}: self-reference in {field}')
                if field in ('requires', 'optional'):
                    visit(other, stack | {ident})
        visited.add(ident)

    for ident in sorted(index):
        visit(ident, set())
    return index


def mappings(lock: dict, *, include_pending: bool = False) -> Iterator[tuple[dict, dict]]:
    """Iterate the applicable module contributions of a previously verified lock.

    Args:
        lock: Resolved or verified lock, treated as read-only by the caller.
        include_pending: Include pending mappings for diagnostic scoping only.
    Yields:
        Pairs of the captured descriptor and its mapping for selected capabilities.
    Raises:
        ValueError: An ambiguous or unsupported mapping capability is encountered.
    """
    states = {'applicable', 'pending'} if include_pending else {'applicable'}
    selected = {(item['id'], item['capability']) for item in lock['selection']['bindings']
                if item['applicability'] in states}
    for module in lock['modules']:
        for mapping in module['mappings']:
            if (module['id'], _mapping_capability(module, mapping)) in selected:
                yield module, mapping


def overlay_index(modules: list[dict]) -> dict:
    """Project exact references to proposed DCS contributions from canonical descriptors.

    Args:
        modules: Local module catalogue, validated before projection.
    Returns:
        Module-keyed registration with version, digest and unit bindings.
        Professional guidance and checks remain in the pinned source.
    Raises:
        ValueError: Invalid, ambiguous or cyclic catalogue.
    """
    return _overlay_index(_catalogue(modules))


def _overlay_index(index):
    return {
        ident: {
            'version': module['version'], 'digest': digest(module), 'status': 'proposed',
            'source_ref': 'frameworks/modules.json',
            'bindings': [
                {'capability': _mapping_capability(module, mapping), 'artifact': mapping['artifact'],
                 'unit': mapping['unit'], 'concept': mapping['concept']}
                for mapping in module['mappings']
            ]
        }
        for ident, module in sorted(index.items())
    }


def contracts(lock: dict, *, coordinate=None, role=None, artifact=None) -> dict:
    """Project the applicable captured units for an explicit delivery scope.

    Args:
        lock: Verified engagement lock.
        coordinate: Optional exact SABSA cell, such as L1.why.
        role: Optional exact role slug.
        artifact: Optional registered artifact or SABSA view identifier.
    Returns:
        Detached, artifact-keyed contract references with matching units only.
        Multiple supplied filters must all match the same mapping.
    Raises:
        ValueError: A captured contract or unit is missing.
    """
    selected = {}
    for _, mapping in mappings(lock):
        if coordinate is not None and coordinate not in mapping['cells']:
            continue
        if role is not None and role not in mapping['roles']:
            continue
        if artifact is not None and artifact != mapping['artifact']:
            continue
        selected.setdefault(mapping['artifact'], set()).add(mapping['unit'])
    result = {}
    for name, required in selected.items():
        contract = lock['contracts'].get(name, {})
        units = [item for item in contract.get('units', []) if item['id'] in required]
        if {item['id'] for item in units} != required:
            raise ValueError(f'Incomplete captured units for {name}')
        result[name] = lc.normal({**contract, 'units': units})
    return result


def _selection(selection, index):
    selection = _validate('selection', selection)
    bindings = selection['bindings']
    bindings.sort(key=lambda item: (item['capability'], item['id']))
    providers = {}
    selected = set()
    active = set()
    blockers = set(selection.get('conflicts', []))
    for binding in bindings:
        ident = binding['id']
        capability = binding['capability']
        module = index.get(ident)
        if module is None:
            raise ValueError(f'Unknown module {ident}. Inspect the local catalogue.')
        source = module['source']
        if (binding['version'], binding['edition'], binding['digest']) != (
                module['version'], source['edition'], digest(module)):
            raise ValueError(f'{ident}: version, edition or descriptor digest mismatch')
        if capability not in module['capabilities']:
            raise ValueError(f'{ident}: unsupported capability {capability}')
        if (ident, capability) in selected:
            raise ValueError(f'{ident}: duplicate binding for {capability}')
        selected.add((ident, capability))
        if binding['applicability'] == 'excluded':
            if source['basis'] in ('normative', 'policy'):
                raise ValueError(f'{ident}: binding obligation requires authority review before exclusion')
            if binding['config']:
                raise ValueError(f'{ident}: excluded capability cannot carry parameters')
            continue
        if module['support'] == 'candidate':
            raise ValueError(f'{ident}: reference-only module cannot supply {capability}')
        if capability in providers:
            raise ValueError(f'{capability}: choose one provider, {providers[capability]} or {ident}')
        providers[capability] = ident
        active.add(ident)
        for name in ('scope', 'jurisdiction'):
            allowed = module['applicability'][name + 's']
            if allowed and selection[name] not in allowed:
                raise ValueError(f'{ident}: outside declared {name}')
        if binding['applicability'] == 'pending':
            blockers.add(f'{ident}: {capability} applicability pending')
        if source['availability'] == 'unavailable' or (
                source['basis'] in ('normative', 'policy') and source['availability'] != 'available'):
            blockers.add(f'{ident}: required source unavailable')
    if not active:
        raise ValueError('Select at least one applicable or pending capability')
    for ident in sorted(active):
        module = index[ident]
        missing = set(module['requires']) - active
        if missing:
            raise ValueError(f'{ident}: explicitly bind required modules {sorted(missing)}')
        conflicts = active.intersection(module['conflicts'] + module['excludes'])
        if conflicts:
            raise ValueError(f'{ident}: conflicts with {sorted(conflicts)}. Review applicability and authority.')
    if 'conflicts' in selection:
        selection['conflicts'].sort()
    return {'schema': 'jai.lock/1', 'registry_schema_digest': _registry_schema()[0], 'selection': selection,
            'modules': [index[key] for key in sorted({item['id'] for item in bindings})],
            'blockers': sorted(blockers)}


def _method(lock, schemas, *, captured):
    modules = {item['id']: item for item in lock['modules']}
    bindings = [item for item in lock['selection']['bindings'] if item['applicability'] != 'excluded']
    methods = []
    for item in bindings:
        if modules[item['id']]['validator'] == 'jai.risk/1':
            methods.append(item)
        elif item['config']:
            raise ValueError('No enrolled validator for supplied parameters')
    if not methods:
        return {}
    from framework_risk import validate_bindings
    if schemas is None and not captured:
        from framework_risk import schemas as risk_schemas
        schemas = risk_schemas()
    validate_bindings(methods, schemas=schemas)
    if schemas is None:
        return None
    return {'jai.risk/1': {key: digest(schemas[key]) for key in ('criteria', 'report')}}


def _contracts(lock, content):
    """Bind the specific DCS and semantic references once, at enrollment."""
    if content is None:
        from content_spec import ContentSpec
        content = ContentSpec()
    roles = {role['slug'] for role in lc.loads((_ROOT / 'roles.json').read_bytes())['roles']}
    elements = lc.loads((_ROOT / 'sabsa/schema/elements.json').read_bytes())['element_types']
    types = {element['prefix'] for element in elements.values()}
    relations = {f'{name}.{key}' for name, element in elements.items() for key in element['links']}
    references = {}
    for module, item in mappings(lock, include_pending=True):
        for field, values in (('roles', roles), ('types', types), ('relations', relations)):
            unknown = set(item[field]) - values
            if unknown:
                raise ValueError(f"{module['id']}: unknown {field} {sorted(unknown)}")
        references.setdefault(item['artifact'], set()).add(item['unit'])
    applicable = {(item['artifact'], item['unit']) for _, item in mappings(lock)}
    result = {}
    for artifact, required in references.items():
        choices = [key for key in ('kind/' + artifact, 'sabsa/' + artifact) if key in content.entries]
        if len(choices) != 1:
            raise ValueError(f'Unknown or ambiguous DCS artifact {artifact}')
        compiled = content.compile(choices[0])
        units = {item['id']: item for item in compiled['blueprint']['semantic_units']}
        if required - units.keys():
            raise ValueError(f'{artifact}: unregistered units {sorted(required - units.keys())}')
        selected = [units[key] for key in sorted(required) if (artifact, key) in applicable]
        if selected:
            result[artifact] = {key: compiled[key] for key in ('spec_id', 'spec_version', 'compiled_spec_hash')}
            result[artifact]['units'] = selected
    return result


def resolve(selection: dict, modules: list[dict] | None = None, *, content=None, schemas=None) -> dict:
    """Resolve an explicit single-scope selection without writing or adopting anything.

    Args:
        selection: Closed jai.selection/1 input with exact capability bindings.
        modules: Explicit catalogue for isolated composition, or None for installed data.
        content: Optional trusted ContentSpec instance for a shared enrollment snapshot.
        schemas: Optional trusted risk schemas from the same enrollment snapshot.
    Returns:
        Detached jai.lock/1 object with exact module, DCS and validator identities.
        Pending applicability, unresolved conflicts and unavailable sources remain blockers.
    Raises:
        ValueError: Invalid data, identity, scope, dependency, composition or criteria.
        OSError: Required local registry or contract files are inaccessible.
    """
    installed = modules is None
    if installed:
        modules = load(_REGISTRY / 'modules.json')
    index = _catalogue(modules)
    lock = _selection(selection, index)
    lock['validators'] = _method(lock, schemas, captured=False)
    if installed:
        if content is None:
            from content_spec import ContentSpec
            content = ContentSpec()
        if content.registry.get('framework_overlays') != _overlay_index(index):
            raise ValueError('Framework registration differs from installed DCS overlay index')
    lock['contracts'] = _contracts(lock, content)
    lock['digest'] = digest(lock)
    return _validate('lock', lock)


def verify_lock(lock: dict, *, schemas=None) -> None:
    """Check a captured lock against its own identity without consulting current sources.

    Args:
        lock: Exact captured jai.lock/1 object from an immutable lifecycle record.
        schemas: Captured risk schemas for validating the pinned configuration, if available.
    Returns:
        None on success. Callers must also verify the enclosing lifecycle identity.
    Raises:
        ValueError: Inconsistent selection, hash, contract coverage or supplied schemas.
    """
    lock = _validate('lock', lock)
    identity = lock.pop('digest')
    if identity != digest(lock):
        raise ValueError('Methodology lock digest mismatch')
    expected = _selection(lock['selection'], _catalogue(lock['modules'], captured=True))
    if any(lock[key] != value for key, value in expected.items()):
        raise ValueError('Inconsistent methodology selection or blockers')
    validators = _method(lock, schemas, captured=True)
    if validators is None:
        if set(lock['validators']) != {'jai.risk/1'}:
            raise ValueError('Missing risk validator identity')
    elif validators != lock['validators']:
        raise ValueError('Validator identity mismatch')
    required = {}
    for _, mapping in mappings(lock):
        required.setdefault(mapping['artifact'], set()).add(mapping['unit'])
    actual = {name: [item['id'] for item in contract['units']] for name, contract in lock['contracts'].items()}
    if actual != {key: sorted(value) for key, value in required.items()}:
        raise ValueError('Captured DCS unit coverage mismatch')


def main(argv=None) -> int:
    """Inspect or resolve local data, emitting canonical JSON on stdout.

    Args:
        argv: CLI arguments, or None to use the process arguments.
    Returns:
        Zero for a valid result, two for invalid input or unresolved lint blockers.
    Raises:
        SystemExit: argparse handles usage and help requests.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('list')
    commands.add_parser('recommend')
    commands.add_parser('explain').add_argument('id')
    for action in ('lint', 'resolve'):
        commands.add_parser(action).add_argument('selection')
    args = parser.parse_args(argv)
    try:
        if args.command in ('list', 'explain', 'recommend'):
            modules = _catalogue(load(_REGISTRY / 'modules.json'))
        if args.command in ('list', 'explain'):
            if args.command == 'explain' and args.id not in modules:
                raise ValueError(f'Unknown module {args.id}')
            result = [{'module': module, 'digest': digest(module)} for ident, module in sorted(modules.items())
                      if args.command == 'list' or ident == args.id]
        elif args.command == 'recommend':
            result = {'status': 'advisory', 'options': [
                {'id': ident, 'capabilities': module['capabilities'], 'scope': module['source']['scope'],
                 'edition': module['source']['edition'], 'digest': digest(module)}
                for ident, module in sorted(modules.items()) if module['support'] != 'candidate'],
                'required': ['Scope, jurisdiction, applicability rationale and decision authority',
                             'For risk work, explicit criteria and tolerance from the responsible owner']}
        else:
            lock = resolve(load(args.selection))
            result = lock if args.command == 'resolve' else {'digest': lock['digest'], 'blockers': lock['blockers']}
        sys.stdout.buffer.write(lc.canonical(result) + b'\n')
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 2 if args.command == 'lint' and result['blockers'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
