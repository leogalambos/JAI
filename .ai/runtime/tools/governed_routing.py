#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Validate immutable routing snapshots without ambient catalogues or overrides."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re

import lifecycle as lc
import model_router
import execution_profiles
from role_context_contract import INSTRUCTION_BYTES, SECTION_BYTES, alias_key

PROTOCOL = 'jai.role-routing/1'
WORKFLOW_PROTOCOL = 'jai.role-routing/2'
REFERENCE_PROTOCOL = 'jai.role-routing/3'
CONTEXT_PROTOCOL = 'jai.role-routing/4'
QUESTION_KNOWLEDGE_PREFIX = 'question-knowledge-scope:'
PROCEDURE_SCOPE_PROTOCOL = 'jai.procedure-workflow-scope/1'
AUTHORING_CONTRACT_PROTOCOL = 'jai.authoring-contract/1'
SABSA_PROFILE_KEY = 'native_delivery_profile'
SABSA_PROFILE = 'sabsa/2'
SABSA_PROFILES = {'sabsa/1', SABSA_PROFILE}
SABSA_BASELINE_KEY = 'sabsa_baseline_digest'
SABSA_PROJECTION_KEY = 'sabsa_baseline_projection_digest'
SABSA_SCOPE_KEY = 'sabsa_delivery_scope'
SABSA_PROFILE_PREFIX = 'native-sabsa-baseline:'
SABSA_ROW_MODES = ('deterministic', 'left-to-right')
RETIRED_LAYERED = ('General Layered was retired in JAI 26.12.0. Use the dedicated SABSA launcher for new SABSA work. '
                   'Existing journals remain available for audit and export.')
_SABSA_SECTIONS = ('assignment', 'inputs', 'deliverables', 'record_schema', 'review', 'method_discovery', 'engagement')
_RESPONSIBILITIES = {'setter', 'author', 'reviewer', 'integrator', 'integration_reviewer', 'receiver', 'measurement'}
_QUESTIONS = {'what', 'why', 'how', 'who', 'where', 'when'}
_AUTHORING_CELLS = {f'L{layer}.{question}' for layer in range(1, 7) for question in _QUESTIONS}
_TIERS = {'advise': {'read', 'propose'}, 'route': {'read', 'propose'},
          'research': {'read', 'propose'}, 'orchestrate': {'read', 'propose'},
          'author': {'read', 'propose', 'materialize'},
          'inspect': {'read', 'propose', 'measure'},
          'execute': {'read', 'propose', 'materialize', 'measure'}}


def _closed(value, fields):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise lc.ERROR('P_SCHEMA', 'Closed captured routing contract required')


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _parse_authoring_contract(raw):
    """Read trusted contract structure while retaining ordinary JSON in cell schemas."""
    def object_pairs(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError('Duplicate key in authoring contract')
        return result

    def finite_number(text):
        number = float(text)
        if not math.isfinite(number):
            raise ValueError('Nonfinite number in authoring contract')
        return number

    if not isinstance(raw, bytes):
        raise ValueError('Authoring contract requires exact UTF-8 bytes')
    contract = json.loads(raw.decode('utf-8'), object_pairs_hook=object_pairs,
                          parse_float=finite_number, parse_constant=finite_number)
    if (not isinstance(contract, dict) or set(contract) - {'methodology'} != {'protocol', 'version', 'cells'}
            or contract['protocol'] != AUTHORING_CONTRACT_PROTOCOL or not _text(contract['version'])
            or not isinstance(contract['cells'], dict) or set(contract['cells']) != _AUTHORING_CELLS
            or any(not isinstance(cell, dict) or not cell for cell in contract['cells'].values())):
        raise ValueError('Authoring contract requires a version and nonempty objects for all 36 cells')
    for cell in contract['cells'].values():
        if 'summary' in cell and (not _text(cell['summary']) or len(cell['summary']) > 512):
            raise ValueError('An authoring contract cell summary must be nonempty text up to 512 characters')
    return contract


def validate_sabsa_contract(raw):
    """Require the full versioned SABSA authoring contract at the new-run boundary.

    Args:
        raw: Exact UTF-8 bytes from the SABSA authoring contract compiler.
    Raises:
        ValueError: A cell is missing, misaddressed or lacks normative sections.
    """
    if raw is None:
        raise ValueError('SABSA requires --authoring-contract from sabsa.py compile-authoring-contract')
    contract = _parse_authoring_contract(raw)
    for layer in range(1, 7):
        for number, question in enumerate(lc.ROW_QUESTIONS, 1):
            coordinate = f'L{layer}.{question}'
            cell = contract['cells'][coordinate]
            if (cell.get('cell_id') != f'L{layer}.{number}' or cell.get('version') != contract['version']
                    or any(not _text(cell.get(key)) for key in _SABSA_SECTIONS)
                    or not isinstance(cell.get('common_schema'), dict) or not cell['common_schema']):
                raise ValueError(f'SABSA requires the compiled normative contract for {coordinate}')


def enroll_sabsa_contract(raw=None, *, framework_lock=None):
    """Capture the built-in baseline and optional local extension for a new run.

    The installed baseline applies at enrollment. Resume and historical replay
    use the captured bytes and never consult the current installed catalogue.

    Args:
        raw: Optional compiled engagement-specific contract bytes.
        framework_lock: Optional explicitly resolved methodology for this enrollment.
    Returns:
        Exact combined contract bytes for immutable enrollment.
    Raises:
        ValueError: The supplied extension or maintained baseline is invalid.
    """
    import sabsa_baseline

    extension = None
    if raw is not None:
        validate_sabsa_contract(raw)
        extension = _parse_authoring_contract(raw)
        if 'methodology' in extension or any('framework' in cell for cell in extension['cells'].values()):
            raise ValueError('Framework projections must come from explicit selection, not an extension')
    contract = (sabsa_baseline.compile_baseline() if extension is None
                else sabsa_baseline.merge_baseline(extension))
    if framework_lock is not None:
        import governed_framework
        governed_framework.enroll(contract, framework_lock)
    result = json.dumps(contract, ensure_ascii=False, sort_keys=True,
                        separators=(',', ':'), allow_nan=False).encode('utf-8')
    validate_sabsa_contract(result)
    baseline_digest(result)
    return result


def baseline_digest(raw):
    """Return the common exact baseline identity of a captured 36-cell contract.

    Args:
        raw: Exact compiled authoring contract bytes.
    Raises:
        ValueError: Cells are missing a consistent baseline identity.
    """
    contract = _parse_authoring_contract(raw)
    baselines = {coordinate: cell.get('baseline', {}) for coordinate, cell in contract['cells'].items()}
    digests = {cell.get('profile_digest') for cell in baselines.values()}
    if len(digests) != 1 or None in digests:
        raise ValueError('Every new SABSA cell must bind the same baseline profile')
    digest, = digests
    if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ValueError('Invalid baseline profile digest')
    header = next(iter(baselines.values())).get('profile_header')
    if not isinstance(header, dict) or any(cell.get('profile_header') != header
            or cell.get('coordinate') != coordinate or 'specification' not in cell
            or cell.get('profile_version') != str(header.get('profile_version'))
            for coordinate, cell in baselines.items()):
        raise ValueError('Baseline projection has inconsistent canonical metadata')
    profile = {**header, 'cells': {coordinate: cell['specification'] for coordinate, cell in baselines.items()}}
    if hashlib.sha256(lc.canonical(profile)).hexdigest() != digest:
        raise ValueError('Compiled baseline specifications differ from their canonical digest')
    return digest


def delivery_scope(raw, contract):
    """Validate an optional explicit engagement scope against enrolled cells.

    Args:
        raw: Exact UTF-8 JSON bytes supplied by the native parent, or None.
        contract: Parsed pinned authoring contract.
    Returns:
        The explicit scope interpretation, or None for a provisional scope.
    Raises:
        ValueError: The scope or mandatory cell obligation identifiers are invalid.
    """
    if raw is None:
        return None
    import sabsa_baseline

    value = lc.loads(raw)
    fields = {'format', 'scope', 'purpose', 'stage', 'required_types', 'subjects'}
    if (not isinstance(value, dict) or not fields <= value.keys() or not value.keys() <= fields | {'observed_inputs', 'minimum_delivery'}
            or value['format'] != 'jai.sabsa-engagement-scope/1'
            or not _text(value['scope']) or not _text(value['purpose']) or value['stage'] not in sabsa_baseline.STAGES
            or not isinstance(value['required_types'], dict) or not isinstance(value['subjects'], dict)
            or not (value['required_types'].keys() | value['subjects'].keys()) <= contract['cells'].keys()):
        raise ValueError('Invalid explicit SABSA engagement scope')
    minimum_delivery = value.get('minimum_delivery', {})
    if not isinstance(minimum_delivery, dict) or not minimum_delivery.keys() <= contract['cells'].keys():
        raise ValueError('Invalid explicit SABSA contractual delivery minimum')
    observed = value.get('observed_inputs', [])
    if (not isinstance(observed, list) or not all(isinstance(item, str) and item.startswith('project-input:')
            for item in observed) or len(observed) != len(set(observed))):
        raise ValueError('Observed external sources must name distinct supplied project inputs')
    for coordinate, cell in contract['cells'].items():
        types = sabsa_baseline._artefact_types(cell['baseline']['specification'])
        required = value['required_types'].get(coordinate, [])
        subjects = value['subjects'].get(coordinate, {})
        minimum = minimum_delivery.get(coordinate, {})
        if (not isinstance(required, list) or not all(isinstance(item, str) and item in types for item in required)
                or len(required) != len(set(required)) or not isinstance(minimum, dict)
                or not minimum.keys() <= set(required)
                or any(status not in ('partial', 'complete') for status in minimum.values())
                or not isinstance(subjects, dict)
                or any(not _text(identity) or not isinstance(concerns, list) or not concerns
                       or not all(isinstance(item, str) and item in types for item in concerns)
                       or len(concerns) != len(set(concerns)) for identity, concerns in subjects.items())):
            raise ValueError(f'Invalid explicit SABSA obligations or known subjects in {coordinate}')
    return value


def baseline_profile_id(models):
    """Derive the immutable engagement profile identity from enrolled semantics.

    Args:
        models: Captured routing model metadata, including exact contract and
            projection digests and any explicit scope.
    Returns:
        Profile identity bound to the contract and scope.
    Raises:
        ValueError: Required baseline enrollment metadata is absent or invalid.
    """
    if models.get(SABSA_PROFILE_KEY) != SABSA_PROFILE:
        raise ValueError('The current baseline enrollment marker is required')
    for key in (SABSA_BASELINE_KEY, SABSA_PROJECTION_KEY):
        if not isinstance(models.get(key), str) or not re.fullmatch(r'[0-9a-f]{64}', models[key]):
            raise ValueError('Exact baseline and projection digests are required')
    value = {key: models.get(key) for key in (SABSA_PROFILE_KEY, SABSA_BASELINE_KEY, SABSA_PROJECTION_KEY, SABSA_SCOPE_KEY)}
    return SABSA_PROFILE_PREFIX + hashlib.sha256(lc.canonical(value)).hexdigest()


def validate_baseline_binding(profile_id, models, *, new=False):
    """Require every routing policy to preserve the immutable enrollment.

    Args:
        profile_id: Immutable governed delivery profile identity.
        models: Captured current routing model metadata.
        new: True only for new live bootstrap, where historical markers may
            not create an engagement exempt from baseline requirements.
    Raises:
        ValueError: A new or revised policy would bypass the enrolled baseline.
    """
    marker = models.get(SABSA_PROFILE_KEY)
    if new and marker == 'sabsa/1':
        raise ValueError('Historical SABSA marker is limited to previously enrolled engagements')
    if (profile_id.startswith(SABSA_PROFILE_PREFIX) or marker == SABSA_PROFILE
            or any(key in models for key in (SABSA_BASELINE_KEY, SABSA_PROJECTION_KEY, SABSA_SCOPE_KEY))):
        if profile_id != baseline_profile_id(models):
            raise ValueError('Routing policy differs from the immutable SABSA baseline engagement profile')


def _projection_digest(descriptor, models):
    revision = descriptor.get('methodology_revision')
    return revision['projection_digest'] if revision else models[SABSA_PROJECTION_KEY]


def validate_baseline_policy_source(record, read, profile_id, *, new=False, observed_inputs=None,
                                    legacy_origin=None, state=None, live=True):
    """Validate the baseline binding before enrolling or replacing a routing source.

    Args:
        record: Actual attributable routing source with immutable materials.
        read: Existing exact material reader for live or historical validation.
        profile_id: Immutable delivery profile identity.
        new: True for live new enrollment.
        observed_inputs: Actual attributable input identities at new enrollment.
        legacy_origin: Optional lazy check of original historical enrollment
            when a newly proposed routing source advertises the old marker.
        state: Current Store projection for replacement ancestry and evidence.
        live: Resolve installed definitions only for new live proposals.
    Raises:
        ValueError: Invalid marker, missing contract, altered scope or projection.
    """
    pinned = profile_id.startswith(SABSA_PROFILE_PREFIX)
    try:
        descriptor = lc.loads(read(record['material'][0]))
        if descriptor['models_blob_id'] not in record['material']:
            raise ValueError('Routing model metadata must be declared source material')
        models = lc.loads(read(descriptor['models_blob_id']))
        if not isinstance(models, dict):
            raise ValueError('Routing model metadata must be an object')
    except (ValueError, KeyError, TypeError, IndexError):
        if pinned:
            raise
        # Preserve generic policy admission and its existing first-use checks.
        # A malformed generic source cannot advertise a usable SABSA marker.
        return
    validate_baseline_binding(profile_id, models, new=new)
    if models.get(SABSA_PROFILE_KEY) == 'sabsa/1' and legacy_origin is not None and not legacy_origin():
        raise ValueError('Historical SABSA marker must originate in the original enrollment')
    if pinned:
        identifier = descriptor.get('authoring_contract_blob_id')
        if identifier not in record['material']:
            raise ValueError('Enrolled baseline requires exact declared authoring contract material')
        raw = read(identifier)
        if (baseline_digest(raw) != models[SABSA_BASELINE_KEY]
                or hashlib.sha256(raw).hexdigest() != _projection_digest(descriptor, models)):
            raise ValueError('Routing source does not preserve the enrolled baseline contract')
        if 'methodology_revision' in descriptor:
            if state is None:
                raise ValueError('A methodology revision requires its enrolled predecessor')
            _validate_revision(state, record, descriptor, raw, read, models, live)
        if new:
            # Compare a new enrollment with the installed normative profile.
            # Historical replay and routing revisions use the immutable digest.
            import sabsa_baseline

            maintained = sabsa_baseline.compile_baseline()
            selected = _parse_authoring_contract(raw)
            validate_sabsa_contract(raw)
            scope = delivery_scope(lc.canonical(models[SABSA_SCOPE_KEY]), selected) if SABSA_SCOPE_KEY in models else None
            if 'methodology' in selected:
                import governed_framework
                governed_framework.validate_enrollment(selected, scope)
            if scope is not None and not set(scope.get('observed_inputs', [])) <= set(observed_inputs or ()):
                raise ValueError('Explicit observed evidence must name actual supplied project inputs')
            for coordinate, cell in selected['cells'].items():
                reference = maintained['cells'][coordinate]
                specification = cell['baseline']
                if ({key: value for key, value in specification.items() if key != 'envelope_schema'} != reference['baseline']
                        or specification.get('envelope_schema', cell['common_schema']) != reference['common_schema']):
                    raise ValueError('New enrollment must use the installed normative baseline projection')


def _obligations(contract):
    return {mapping['concept']: mapping for cell in contract['cells'].values()
            for mapping in cell['framework'].get('mappings', [])}


def _revision_basis(state, previous, old, updated, reason, evidence):
    """Describe the exact changed methodology and its conservative impact."""
    if 'methodology' not in old:
        raise ValueError('A prior methodology lock is required')
    before = old['methodology']['lock']
    after = updated['methodology']['lock']
    if before['digest'] == after['digest'] or before['selection']['scope'] != after['selection']['scope']:
        raise ValueError('Revision requires a distinct methodology in the same scope')
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 4096:
        raise ValueError('Revision requires a bounded rationale')
    if not isinstance(evidence, list) or not evidence or len(evidence) > 1024:
        raise ValueError('Revision requires current attributable evidence')
    for ref in evidence:
        if (state.sources.get(('default', ref['logical_id'])) != ref
                or state.resolve(ref, 'source')['source_role'] != 'input'
                or not state._governing_input(state._point(ref, 'default'), True)):
            raise ValueError('Revision evidence must be a current input')
    if len(set(map(lc.canonical, evidence))) != len(evidence):
        raise ValueError('Duplicate revision evidence')
    changed = sorted(key for key in before.keys() | after.keys() if before.get(key) != after.get(key))
    changed_cells = sorted(key for key in old['cells']
                           if old['cells'][key]['framework'] != updated['cells'][key]['framework'])
    prior, proposed = _obligations(old), _obligations(updated)
    concepts = sorted(key for key in prior.keys() | proposed.keys() if prior.get(key) != proposed.get(key))
    affected = state._affected([previous])
    return lc._detach_json({'previous': previous, 'before': before['digest'], 'after': after['digest'],
            'projection': lc.blob(lc.canonical(updated)),
            'projection_digest': hashlib.sha256(lc.canonical(updated)).hexdigest(), 'scope': after['selection']['scope'],
            'reason': reason, 'evidence': evidence, 'owner': state.resolve(previous, 'source')['owner'],
            'changed_lock_fields': changed, 'changed_obligations': concepts,
            'changed_projections': changed_cells, 'cells': sorted(updated['cells']),
            'affected': affected, 'head': state.head})


def _without_methodology(old):
    contract = copy.deepcopy(old)
    if 'methodology' not in contract:
        raise ValueError('A prior methodology lock is required')
    del contract['methodology']
    for cell in contract['cells'].values():
        del cell['framework']
    return contract


def _reproject(old, methodology):
    import governed_framework

    contract = _without_methodology(old)
    governed_framework.enroll(contract, methodology)
    return contract


def _revision_source(source, descriptor, revision, put):
    updated = {**descriptor, 'authoring_contract_blob_id': revision['projection'],
               'methodology_revision': revision}
    assets = [put(lc.canonical(updated)), *source['material'][1:]]
    assets[assets.index(descriptor['authoring_contract_blob_id'])] = revision['projection']
    return {**lc._detach_json(source), 'material': assets}


def propose_methodology(store, state, selection, reason, evidence):
    """Build a bounded replacement of the current role-routing source.

    Args:
        store: Existing journal and immutable material store.
        state: Current Store projection at the requested head.
        selection: Explicit selection bytes.
        reason: Operator rationale for the change.
        evidence: Exact current input references.
    Returns:
        Replacement source and its private impact record.
    Raises:
        ValueError: Invalid selection, scope, evidence or missing enrollment.
    """
    import governed_framework

    previous = state.sources['default', 'role-routing']
    source = state.resolve(previous, 'source')
    descriptor = lc.loads(store._blob(source['material'][0]))
    old = _parse_authoring_contract(store._blob(descriptor['authoring_contract_blob_id']))
    updated = _reproject(old, governed_framework.resolve_selection(selection))
    revision = _revision_basis(state, previous, old, updated, reason, evidence)
    store.put_blob(lc.canonical(updated))
    return _revision_source(source, descriptor, revision, store.put_blob), revision


def _validate_revision(state, record, descriptor, raw, read, models, live):
    """Reconstruct the only permitted policy delta from the current source."""
    revision = descriptor['methodology_revision']
    previous = state.sources['default', 'role-routing']
    source = state.resolve(previous, 'source')
    parent = lc.loads(read(source['material'][0]))
    old = _parse_authoring_contract(read(parent['authoring_contract_blob_id']))
    updated = _parse_authoring_contract(raw)
    if live:
        import governed_framework

        governed_framework.validate_enrollment(updated, models.get(SABSA_SCOPE_KEY))
        for ref in revision['evidence']:
            state._material(state.resolve(ref, 'source'), True)
    # Historical projections were checked at admission. Replay verifies the
    # captured delta and signed source identity without reading today's matrix.
    basis = _revision_basis(state, previous, old, updated, revision['reason'], revision['evidence'])
    if (_without_methodology(old) != _without_methodology(updated)
            or lc.canonical(updated) != raw or revision != basis
            or record != _revision_source(source, parent, basis, lc.blob)):
        raise ValueError('Revision must preserve the exact enrolled policy outside the selected methodology')


def require_sabsa_session(store, transport=None):
    """Accept only a journal with the SABSA profile pinned by new-run ingress.

    Args:
        store: Open governed Store with a replayed journal projection.
        transport: Exact provider requested by the dedicated launcher, or None
            for an operation independent of provider transport.
    Raises:
        ValueError: The journal lacks a dedicated SABSA enrollment or uses a
            different transport.
        OSError: An immutable asset is unavailable.
    """
    state = store.read()
    if not state.initialized:
        raise ValueError(RETIRED_LAYERED)
    original = state.transactions[0]['operations'][0]['data']['message']['payload']
    profile_id = original['profile']['record']['profile_id']
    reference = state.sources.get(('default', 'role-routing'))
    if reference is not None:
        source = state.resolve(reference, 'source')
        descriptor = lc.loads(store._blob(source['material'][0]))
        if 'authoring_contract_blob_id' in descriptor:
            models = lc.loads(store._blob(descriptor['models_blob_id']))
            if models.get(SABSA_PROFILE_KEY) in SABSA_PROFILES:
                validate_baseline_binding(profile_id, models)
                if models[SABSA_PROFILE_KEY] == SABSA_PROFILE:
                    raw = store._blob(descriptor['authoring_contract_blob_id'])
                    if (models.get(SABSA_BASELINE_KEY) != baseline_digest(raw)
                            or _projection_digest(descriptor, models) != hashlib.sha256(raw).hexdigest()):
                        raise ValueError('New SABSA enrollment lacks its exact baseline projection')
                else:
                    if not state._historical_sabsa_enrolled():
                        raise ValueError('Historical SABSA marker was absent from original enrollment')
                if transport is not None and descriptor['bootstrap']['provider'] != transport:
                    raise ValueError('Resume SABSA with the provider captured at enrollment')
                return
    raise ValueError(RETIRED_LAYERED)


def capture_policy(policy_id, catalogue_bytes, models_bytes, instructions, bootstrap, capabilities, put_blob, *,
                   workflow_policy=None, references=None, context_sections=None, authoring_contract=None):
    """Capture explicit host-resolved inputs as existing immutable source material.

    Args:
        policy_id: Profile-enrolled routing policy identifier.
        catalogue_bytes: Exact canonical role catalogue bytes selected by L0.
        models_bytes: Explicit resolved model registry bytes, including local mappings.
        instructions: Selected catalogue slug to exact instruction byte mapping.
        bootstrap: Explicit functional chooser provider, workload and model.
        capabilities: Global broker templates and finite resource ceilings.
        put_blob: Existing Store immutable blob writer; never an authority action.
        workflow_policy: Optional exact independently reviewed workflow routing policy
            bytes admitted by the host for a new version-two routing snapshot.
        references: Optional role-to-named-reference byte mapping for new snapshots.
        context_sections: Optional classified byte ranges for exact role instructions.
        authoring_contract: Optional explicit UTF-8 JSON cell contract to pin for this engagement.
    Returns:
        Source material identities, descriptor first followed by captured inputs.
    Raises:
        ValueError: Snapshot bytes or descriptor content are malformed.
    """
    if authoring_contract is not None:
        _parse_authoring_contract(authoring_contract)
    descriptor = {'protocol': PROTOCOL, 'policy_id': policy_id,
                  'catalogue_blob_id': put_blob(catalogue_bytes),
                  'instruction_blobs': {slug: put_blob(raw) for slug, raw in sorted(instructions.items())},
                  'models_blob_id': put_blob(models_bytes), 'bootstrap': copy.deepcopy(bootstrap),
                  'capabilities': copy.deepcopy(capabilities)}
    workflow_assets = []
    if workflow_policy is not None:
        descriptor['protocol'] = WORKFLOW_PROTOCOL
        descriptor['workflow_policy_blob_id'] = put_blob(workflow_policy)
        workflow_assets.append(descriptor['workflow_policy_blob_id'])
    reference_assets = []
    if references:
        descriptor['protocol'] = REFERENCE_PROTOCOL
        descriptor['reference_blobs'] = {
            slug: {name: put_blob(raw) for name, raw in sorted(items.items())}
            for slug, items in sorted(references.items())}
        reference_assets = [identifier for items in descriptor['reference_blobs'].values()
                            for identifier in items.values()]
    if context_sections:
        descriptor['protocol'] = CONTEXT_PROTOCOL
        descriptor.setdefault('reference_blobs', {})
        descriptor['context_sections'] = copy.deepcopy(context_sections)
    authoring_assets = []
    if authoring_contract is not None:
        descriptor['authoring_contract_blob_id'] = put_blob(authoring_contract)
        authoring_assets.append(descriptor['authoring_contract_blob_id'])
    descriptor_id = put_blob(lc.canonical(descriptor))
    material = [descriptor_id, descriptor['catalogue_blob_id'], descriptor['models_blob_id'],
                *descriptor['instruction_blobs'].values(), *workflow_assets, *reference_assets, *authoring_assets]
    return list(dict.fromkeys(material))


def load_policy(source, blob_reader, *, current_workflows=None, current_contracts=None, current_ancestry=None):
    """Resolve and validate a complete immutable captured routing snapshot.

    Args:
        source: Existing L0-owned policy source record with descriptor-first material.
        blob_reader: Exact immutable-byte reader for the journal's captured inputs.
        current_workflows: Canonical bindings for explicit new profile enrollment.
        current_contracts: Canonical artifact contracts for that enrollment.
        current_ancestry: Current composition ancestry for that enrollment.
    Returns:
        Parsed descriptor, catalogue, models, selected instruction identities and any pinned cell contract.
    Raises:
        ProtocolError: Missing, corrupt, unavailable or unsupported captured inputs.
    """
    if (source.get('source_role') != 'policy' or source['owner'].get('kind') != 'authority'
            or source['origin'] != source['owner'] or not source.get('material')):
        raise lc.ERROR('P_SCOPE', 'Routing requires an attributable L0 policy source')
    material = source['material']

    def read(identifier):
        if identifier not in material:
            raise lc.ERROR('P_CONTEXT', 'Routing snapshot is not contained in its exact source material')
        try:
            raw = blob_reader(identifier)
            if lc.blob(raw) != identifier:
                raise ValueError('identity')
            return raw
        except (OSError, ValueError) as error:
            raise lc.ERROR('P_CONTEXT', 'Required immutable routing snapshot is unavailable') from error

    descriptor = lc.loads(read(material[0]))
    fields = ('protocol', 'policy_id', 'catalogue_blob_id', 'instruction_blobs',
              'models_blob_id', 'bootstrap', 'capabilities')
    version = descriptor.get('protocol') if isinstance(descriptor, dict) else None
    scoped = version == CONTEXT_PROTOCOL
    has_references = version == REFERENCE_PROTOCOL or scoped
    workflow = version == WORKFLOW_PROTOCOL or (has_references and 'workflow_policy_blob_id' in descriptor)
    authoring = isinstance(descriptor, dict) and 'authoring_contract_blob_id' in descriptor
    _closed(descriptor, fields + (('workflow_policy_blob_id',) if workflow else ())
            + (('reference_blobs',) if has_references else ())
            + (('context_sections',) if scoped else ())
            + (('authoring_contract_blob_id',) if authoring else ())
            + (('methodology_revision',) if 'methodology_revision' in descriptor else ()))
    if version not in {PROTOCOL, WORKFLOW_PROTOCOL, REFERENCE_PROTOCOL, CONTEXT_PROTOCOL} or not _text(descriptor['policy_id']):
        raise lc.ERROR('P_SCHEMA', 'Unsupported routing policy descriptor')
    catalogue = lc.loads(read(descriptor['catalogue_blob_id']))
    models = lc.loads(read(descriptor['models_blob_id']))
    rows = catalogue.get('roles') if isinstance(catalogue, dict) else None
    if (not isinstance(rows, list) or not rows or catalogue.get('count') != len(rows)
            or any(not isinstance(row, dict) or not _text(row.get('slug'))
                   or row['slug'] in {'.', '..'} or '/' in row['slug'] or '\\' in row['slug'] for row in rows)
            or len({row['slug'] for row in rows}) != len(rows)):
        raise lc.ERROR('P_PROOF', 'Captured role catalogue identities and count must be exact')
    by_slug = {row['slug']: row for row in rows}
    mapping = descriptor['instruction_blobs']
    if not isinstance(mapping, dict) or set(mapping) != set(by_slug):
        raise lc.ERROR('P_PROOF', 'Instructions must identify existing captured catalogue specialties')
    expected = {material[0], descriptor['catalogue_blob_id'], descriptor['models_blob_id'], *mapping.values()}
    if workflow:
        expected.add(descriptor['workflow_policy_blob_id'])
    if authoring:
        identifier = descriptor['authoring_contract_blob_id']
        if not isinstance(identifier, str) or not re.fullmatch(r'[0-9a-f]{64}', identifier):
            raise lc.ERROR('P_SCHEMA', 'Invalid authoring contract identity')
        expected.add(identifier)
    if has_references:
        reference_blobs = descriptor['reference_blobs']
        if not isinstance(reference_blobs, dict) or (not scoped and not reference_blobs) or not reference_blobs.keys() <= by_slug.keys():
            raise lc.ERROR('P_PROOF', 'Deferred references require exact captured role slugs')
        for entries in reference_blobs.values():
            if not isinstance(entries, dict) or not entries:
                raise lc.ERROR('P_SCHEMA', 'Named deferred reference entries are required')
            for name, identifier in entries.items():
                if (not re.fullmatch(r'knowledge/(?:[a-z0-9][a-z0-9-]*/)+[a-z0-9][a-z0-9-]*\.md', name)
                        or not isinstance(identifier, str) or not re.fullmatch(r'[0-9a-f]{64}', identifier)):
                    raise lc.ERROR('P_SCHEMA', 'Invalid deferred reference identity')
                expected.add(identifier)
                try:
                    if not read(identifier).decode('utf-8').strip():
                        raise lc.ERROR('P_PROOF', 'Deferred reference is empty')
                except UnicodeError as error:
                    raise lc.ERROR('P_SCHEMA', 'Deferred references must be UTF-8') from error
    if len(material) != len(set(material)) or set(material) != expected:
        raise lc.ERROR('P_PROOF', 'Routing material must contain exactly its structural snapshot assets')
    instructions = {}
    for slug, identifier in mapping.items():
        try:
            text = read(identifier).decode('utf-8')
        except UnicodeError as error:
            raise lc.ERROR('P_SCHEMA', 'Captured specialty instructions must be UTF-8') from error
        if not text.strip():
            raise lc.ERROR('P_PROOF', 'Selected specialty instructions cannot be empty')
        if has_references and any(f'({name})' not in text for name in reference_blobs.get(slug, {})):
            raise lc.ERROR('P_PROOF', 'Deferred reference is absent from the captured role instructions')
        instructions[slug] = {'slug': slug, 'blob_id': identifier, 'text': text}
    if scoped:
        for row in rows:
            aliases = row.get('aliases')
            if (not isinstance(aliases, list) or any(not isinstance(alias, str) for alias in aliases)
                    or any(not key or key in by_slug and key != row['slug'] for key in map(alias_key, aliases))):
                raise lc.ERROR('P_PROOF', 'Scoped role aliases shadow an exact identity or lack lookup text')
            if len(instructions[row['slug']]['text'].encode('utf-8')) > INSTRUCTION_BYTES:
                raise lc.ERROR('P_BUDGET', 'Scoped role exceeds its exact instruction byte limit')
        _validate_context_sections(descriptor, instructions)
    problems = model_router.validate_registry(models)
    if problems:
        raise lc.ERROR('P_PROOF', 'Captured model registry is invalid: ' + '; '.join(problems))
    row_policy = models.get('sabsa_row_policy')
    if 'sabsa_row_policy' in models:
        lc._validate_row_policy(row_policy)
    _closed(descriptor['bootstrap'], ('provider', 'workload_class', 'model_selector'))
    _execution(models, descriptor['bootstrap'])
    capabilities = descriptor['capabilities']
    _closed(capabilities, ('effects', 'limits'))
    if not isinstance(capabilities['effects'], list) or not isinstance(capabilities['limits'], list):
        raise lc.ERROR('P_PROOF', 'Global finite capability templates are required')
    for effect in capabilities['effects']:
        _closed(effect, ('operation', 'tool_policy', 'destination_handle'))
        if effect['operation'] not in {'read', 'propose', 'materialize', 'measure'}:
            raise lc.ERROR('P_PROOF', 'Unknown global broker capability')
    units = set()
    for limit in capabilities['limits']:
        _closed(limit, ('metric', 'unit', 'ceiling'))
        if (not _text(limit['metric']) or not _text(limit['unit']) or type(limit['ceiling']) is not int
                or limit['ceiling'] <= 0 or (limit['metric'], limit['unit']) in units):
            raise lc.ERROR('P_PROOF', 'Global resource bounds must be finite and unambiguous')
        units.add((limit['metric'], limit['unit']))
    snapshot = {'descriptor': descriptor, 'catalogue': catalogue, 'models': models, 'instructions': instructions}
    if models.get(SABSA_PROFILE_KEY) == SABSA_PROFILE and (not authoring or SABSA_BASELINE_KEY not in models
            or SABSA_PROJECTION_KEY not in models):
        raise lc.ERROR('P_PROOF', 'New SABSA enrollment requires its exact baseline projection')
    if SABSA_BASELINE_KEY in models and not authoring:
        raise lc.ERROR('P_PROOF', 'Baseline enrollment requires its captured authoring contract')
    if authoring:
        raw = read(descriptor['authoring_contract_blob_id'])
        try:
            contract = _parse_authoring_contract(raw)
            if SABSA_BASELINE_KEY in models and (baseline_digest(raw) != models[SABSA_BASELINE_KEY]
                    or _projection_digest(descriptor, models) != hashlib.sha256(raw).hexdigest()):
                raise ValueError('Captured baseline identity differs from enrollment')
            snapshot['authoring_contract'] = {
                'version': contract['version'],
                **({'methodology': contract['methodology']} if 'methodology' in contract else {}),
                'summaries': {coordinate: cell['summary'] for coordinate, cell in contract['cells'].items()
                              if 'summary' in cell},
                'cells': {coordinate: json.dumps({
                    'protocol': contract['protocol'], 'version': contract['version'],
                    'coordinate': coordinate, 'cell': cell,
                }, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
                    for coordinate, cell in contract['cells'].items()},
            }
        except (ValueError, RecursionError) as error:
            raise lc.ERROR('P_PROOF', 'Captured authoring contract is invalid') from error
    if scoped:
        snapshot['knowledge_task_paths'] = sorted({
            path for sections in descriptor['context_sections'].values()
            for section in sections for path in section['scope'].get('task', ())
        })
    if workflow:
        import workflow_role_selection as selection
        policy = lc.loads(read(descriptor['workflow_policy_blob_id']))
        fields = ('catalogue', 'reviewed', 'ancestry', 'contract_versions')
        scoped_procedures = isinstance(policy, dict) and 'procedure_scope_protocol' in policy
        profiles = isinstance(policy, dict) and 'specialist_profiles' in policy
        _closed(policy, fields + (('procedure_scope_protocol',) if scoped_procedures else ())
                + (('specialist_profiles',) if profiles else ()))
        if scoped_procedures:
            if policy['procedure_scope_protocol'] != PROCEDURE_SCOPE_PROTOCOL:
                raise lc.ERROR('P_SCHEMA', 'Unsupported layered specialty scope protocol')
            snapshot['procedure_scope_protocol'] = PROCEDURE_SCOPE_PROTOCOL
        try:
            body = dict(policy['catalogue'])
            digest = body.pop('catalog_hash')
            from content_spec import canonical_hash
            if canonical_hash(body) != digest:
                raise ValueError('Workflow catalogue digest mismatch')
            if profiles:
                from workflow_specialist_profiles import verify_policy
                if current_ancestry is not None and any(current_ancestry.get(slug) != ancestors
                        for slug, ancestors in policy['ancestry'].items()):
                    raise ValueError('WORKFLOW_PROFILE_ANCESTRY_DRIFT')
                snapshot['workflow_roles'] = verify_policy(policy, by_slug, mapping,
                    catalogue=current_workflows, contracts=current_contracts)
            else:
                snapshot['workflow_roles'] = selection.compile_requirements(
                    policy['catalogue'], policy['reviewed'], by_slug, policy['ancestry'],
                    policy['contract_versions'])
        except (ValueError, TypeError, KeyError) as error:
            raise lc.ERROR('P_PROOF', 'Captured workflow role policy is invalid') from error
        snapshot['workflow_catalogue'] = policy['catalogue']
    return snapshot


def _execution(models, choice, responsibility=None):
    try:
        selector, model = model_router.resolve_snapshot(models, choice['provider'], choice['workload_class'])
        preference = models.get('execution_profile')
        if preference and responsibility and preference['provider'] == choice['provider']:
            _, model = execution_profiles.mapping(preference, responsibility, choice['workload_class'], models)
            selector = model['model_selector']
    except (ValueError, KeyError, TypeError) as error:
        raise lc.ERROR('P_PROOF', 'No exact globally available workload/model capability exists') from error
    if selector != choice['model_selector']:
        raise lc.ERROR('P_PROOF', 'Exact captured model choice required')
    if choice['provider'] in {'codex', 'claude'}:
        model['execution'] = {'provider': choice['provider'], 'transport': 'native-subagent'}
        return selector, model
    if choice['provider'] in model_router.DIRECT_API_PROVIDERS:
        model['execution'] = {'provider': choice['provider'], 'transport': 'direct-api'}
        return selector, model
    if choice['provider'] != 'json-process/1':
        raise lc.ERROR('P_PROOF', 'The captured provider has no implemented execution contract')
    execution = model.get('execution')
    _closed(execution, ('provider', 'argv', 'files'))
    if (execution['provider'] != 'json-process/1' or not isinstance(execution['argv'], list)
            or not execution['argv'] or any(not _text(value) for value in execution['argv'])
            or not execution['argv'][0].startswith('/') or not isinstance(execution['files'], list)):
        raise lc.ERROR('P_PROOF', 'Exact enrolled local process execution descriptor required')
    names = set()
    for asset in execution['files']:
        _closed(asset, ('name', 'sha256'))
        if (not _text(asset['name']) or asset['name'] in {'.', '..'} or '/' in asset['name'] or '\\' in asset['name']
                or asset['name'] in names or not isinstance(asset['sha256'], str) or len(asset['sha256']) != 64
                or any(character not in '0123456789abcdef' for character in asset['sha256'])):
            raise lc.ERROR('P_PROOF', 'Exact flat execution asset identities required')
        names.add(asset['name'])
    return selector, model


def validate_assignment(assignment, snapshot, policy_id, *, editable=True):
    """Validate global availability without selecting a layer's professionals.

    Args:
        assignment: Existing immutable local functional mandate.
        snapshot: Exact captured global capability snapshot.
        policy_id: Profile-enrolled global policy identity.
        editable: Copy the capability data for mutation. An immutable captured
            snapshot can provide shared capability data when this is false.
    Returns:
        Global bootstrap and capabilities; no staffing choice is made.
    Raises:
        ProtocolError: Identity, broker availability or resource ceilings disagree.
    """
    descriptor = snapshot['descriptor']
    workflow_scope = 'workflow_scope' in assignment['routing']
    _closed(assignment['routing'], ('policy', 'workflow_scope') if workflow_scope else ('policy',))
    if workflow_scope and 'workflow_roles' not in snapshot:
        raise lc.ERROR('P_SCOPE', 'Workflow role selection requires a captured workflow policy')
    if descriptor['policy_id'] != policy_id:
        raise lc.ERROR('P_SCOPE', 'Global capability policy differs from the governing profile')
    capabilities = descriptor['capabilities']
    if assignment['issued_under'] is None and capabilities['limits'] and not assignment['limits']:
        raise lc.ERROR('P_BUDGET', 'An explicit global capability cap cannot be omitted from its root mandate')
    for effect in assignment['effects']:
        template = {key: effect[key] for key in ('operation', 'tool_policy', 'destination_handle')}
        if template not in capabilities['effects']:
            raise lc.ERROR('P_SCOPE', 'Functional mandate exceeds global broker availability')
    for limit in assignment['limits']:
        bounds = [item['ceiling'] for item in capabilities['limits']
                  if item['metric'] == limit['metric'] and item['unit'] == limit['unit']]
        if capabilities['limits'] and (not bounds or limit['ceiling'] > min(bounds)):
            raise lc.ERROR('P_BUDGET', 'Functional mandate exceeds a genuine global resource ceiling')
    selector, model = _execution(snapshot['models'], descriptor['bootstrap'])
    return {'bootstrap': dict(descriptor['bootstrap']),
            'capabilities': lc._detach_json(capabilities) if editable else capabilities,
            'model_selector': selector, 'model': model}


def procedure_scope_id(owner):
    """Return the reserved source ID for one exact question owner.

    Args:
        owner: Existing canonical question owner record.
    Returns:
        An engagement-local source identifier with no embedded operator data.
    """
    return 'procedure-workflow-scope:' + hashlib.sha256(lc.canonical(owner)).hexdigest()


def question_knowledge_scope_id(owner):
    """Return the reserved standalone scope identity for the exact question owner.

    Args:
        owner: Existing canonical question owner record.
    Returns:
        The engagement-local logical ID of its scope source.
    """
    return QUESTION_KNOWLEDGE_PREFIX + hashlib.sha256(lc.canonical(owner)).hexdigest()


_KNOWLEDGE_DIMENSIONS = {'provider', 'method', 'product', 'activity'}
_DISCOVERY_HANDLE = 'role-knowledge:discover'
_TARGET_LIMIT = 16
_DISCOVERY_BYTES = 2048
_DISCOVERY_ENTRIES = 8
_EFFECT_ACTIVITIES = {
    'conditional-access-lockout-risk': 'conditional-access-recovery',
    'java-public-api-change': 'java-api-documentation',
    'android-release-bound-change': 'android-release',
}


def _knowledge_dimensions(value, product_scope, generic, *, target=False, task_paths=()):
    dimensions = _KNOWLEDGE_DIMENSIONS | ({'effects'} if target else set())
    if task_paths:
        dimensions = dimensions | {'task'}
    if (not isinstance(value, dict) or not value or not value.keys() <= dimensions
            or any(not isinstance(values, list) or not values
                   or any(not isinstance(item, str) or (
                       item not in task_paths if key == 'task' else not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', item)
                   ) for item in values)
                   or sorted(set(values)) != values for key, values in value.items())):
        raise lc.ERROR('P_SCOPE', 'Knowledge scope must declare exact normalized dimensions')
    if 'product' in value and (generic or product_scope is not None and (
            not isinstance(product_scope, dict) or value['product'] != [product_scope.get('product')])):
        raise lc.ERROR('P_SCOPE', 'Knowledge product scope contradicts the governing workflow scope')
    if any(len(value.get(key, ())) > 1 for key in ('product', 'provider', 'task')):
        raise lc.ERROR('P_SCOPE', 'Each knowledge target must identify one product and provider at most, with one task path')
    effects = value.get('effects', ())
    if set(effects) - _EFFECT_ACTIVITIES.keys():
        raise lc.ERROR('P_SCOPE', 'Knowledge target contains an unsupported observed effect')
    result = {key: list(items) for key, items in value.items() if key != 'effects'}
    if effects:
        result['activity'] = sorted(set(result.get('activity', ())) |
                                    {_EFFECT_ACTIVITIES[effect] for effect in effects})
        result['effects'] = list(effects)
    return result


def standalone_knowledge_scope(owner, scope, reference, snapshot):
    """Validate a standalone question scope previously attributed by the host.

    Args:
        owner: The exact assignment owner.
        scope: Decoded, versioned current source supplied by an authority.
        reference: Its exact input reference.
        snapshot: Captured role policy defining eligible knowledge task paths.
    Returns:
        Normalized target evidence used for reproducible context selection.
    Raises:
        ProtocolError: Owner, dimensions or discovery request is invalid.
    """
    discovery = isinstance(scope, dict) and 'discover_knowledge' in scope
    _closed(scope, ('owner', 'knowledge_targets') + (('discover_knowledge',) if discovery else ()))
    values = scope['knowledge_targets']
    if (owner != scope['owner'] or reference['logical_id'] != question_knowledge_scope_id(owner)
            or not isinstance(values, list) or not 1 <= len(values) <= _TARGET_LIMIT
            or discovery and scope['discover_knowledge'] is not True):
        raise lc.ERROR('P_SCOPE', 'Standalone knowledge scope must identify its exact assignment owner and targets')
    paths = snapshot.get('knowledge_task_paths', ())
    return {'scope_ref': dict(reference),
            'knowledge_targets': [_knowledge_dimensions(
                value, None, False, target=True, task_paths=paths) for value in values],
            'discover_knowledge': discovery}


def workflow_eligibility(assignment, snapshot, scope, scope_ref):
    """Evaluate the routing policy against an already admitted workflow scope.

    Args:
        assignment: Exact current functional assignment.
        snapshot: Validated immutable workflow-capable routing snapshot.
        scope: Typed facts resolved from a current attributable host input.
        scope_ref: Exact reference to that source in the assignment.
    Returns:
        Eligible exact slugs and the scope and mapping evidence for replay.
    Raises:
        ProtocolError: A scope is malformed or outside its pinned workflow policy.
    """
    import workflow_role_selection as selection

    fields = ('workflow_catalogue', 'work_item', 'handoff', 'path', 'endpoint', 'mode', 'product_scope')
    procedure_task = assignment.get('procedure_task')
    generic = 'generic_applicable' in scope
    scoped = snapshot['descriptor']['protocol'] == CONTEXT_PROTOCOL
    knowledge = 'knowledge_scope' in scope and scoped
    targets = 'knowledge_targets' in scope and scoped
    discovery = 'discover_knowledge' in scope and scoped
    if discovery and (scope['discover_knowledge'] is not True or not (knowledge or targets)):
        raise lc.ERROR('P_SCOPE', 'Discovery requires an explicit partially known knowledge scope')
    if knowledge and targets:
        raise lc.ERROR('P_SCOPE', 'Use one knowledge scope representation')
    _closed(scope, fields + (('procedure_owner',) if procedure_task is not None else ())
            + (('generic_applicable',) if generic else ())
            + (('knowledge_scope',) if knowledge else ())
            + (('knowledge_targets',) if targets else ())
            + (('discover_knowledge',) if discovery else ()))
    if generic and type(scope['generic_applicable']) is not bool:
        raise lc.ERROR('P_SCOPE', 'Generic applicability must be an exact admitted fact')
    if procedure_task is not None and (snapshot.get('procedure_scope_protocol') != PROCEDURE_SCOPE_PROTOCOL
            or scope['procedure_owner'] != assignment['owner']
            or scope_ref['logical_id'] != procedure_scope_id(assignment['owner'])):
        raise lc.ERROR('P_SCOPE', 'Workflow scope differs from the exact layered question owner')
    compiled = snapshot.get('workflow_roles')
    if (compiled is None or scope['workflow_catalogue'] != compiled['workflow_catalogue']
            or assignment['routing'].get('workflow_scope') != scope_ref
            or scope['work_item'] != assignment['owner']['work_item']):
        raise lc.ERROR('P_SCOPE', 'Workflow scope requires its exact captured routing policy')
    try:
        eligible, evidence = selection.eligible_roles(
            snapshot['workflow_catalogue'], compiled,
            handoff=scope['handoff'], path=scope['path'], endpoint=scope['endpoint'],
            responsibility=assignment['responsibility'], scope=scope['product_scope'],
            available=snapshot['instructions'],
            independent=scope['endpoint'] == 'producer' and assignment['responsibility'] == 'author',
            generic_applicable=scope.get('generic_applicable', False))
    except (ValueError, TypeError, KeyError) as error:
        raise lc.ERROR('P_SCOPE', 'Workflow scope does not resolve to an exact policy binding') from error
    if generic and 'profile' not in evidence:
        raise lc.ERROR('P_SCOPE', 'Generic applicability requires an exact compatibility profile')
    if scope['mode'] != evidence['mode']:
        raise lc.ERROR('P_SCOPE', 'Workflow scope requirements cannot fall back to an exact role')
    if knowledge:
        evidence['knowledge_scope'] = _knowledge_dimensions(
            scope['knowledge_scope'], scope['product_scope'], scope.get('generic_applicable'))
    if targets:
        values = scope['knowledge_targets']
        if not isinstance(values, list) or not values or len(values) > _TARGET_LIMIT:
            raise lc.ERROR('P_SCOPE', 'Knowledge targets require one to sixteen exact scopes')
        evidence['knowledge_targets'] = [
            _knowledge_dimensions(value, scope['product_scope'], scope.get('generic_applicable'), target=True)
            for value in values
        ]
    if discovery:
        evidence['discover_knowledge'] = True
    return {'eligible': eligible, 'scope_ref': dict(scope_ref), 'binding': evidence}


def _validate_context_sections(descriptor, instructions):
    roles = descriptor['context_sections']
    if not isinstance(roles, dict) or not roles or not roles.keys() <= instructions.keys():
        raise lc.ERROR('P_PROOF', 'Scoped sections must identify captured roles')
    for slug, sections in roles.items():
        if not isinstance(sections, list) or not sections:
            raise lc.ERROR('P_SCHEMA', 'Scoped sections require ordered ranges')
        previous = 0
        recorded = set()
        instruction = instructions[slug]['text'].encode('utf-8')
        references = descriptor['reference_blobs'].get(slug, {})
        for section in sections:
            _closed(section, ('id', 'scope', 'reference', 'start', 'end', 'sha256'))
            start, end = section['start'], section['end']
            scope, identity, reference = section['scope'], section['id'], section['reference']
            if (type(start) is not int or type(end) is not int
                    or not previous <= start < end <= len(instruction) or end - start > SECTION_BYTES
                    or hashlib.sha256(instruction[start:end]).hexdigest() != section['sha256']
                    or not _text(identity) or identity in recorded
                    or reference is not None and (not isinstance(reference, str) or reference not in references
                                                  or f'({reference})'.encode() not in instruction[start:end])
                    or not isinstance(scope, dict) or not scope.keys() <=
                    {'provider', 'product', 'method', 'responsibility', 'task', 'activity'}
                    or any(not isinstance(values, list) or not values
                           or any(not _text(value) for value in values) for values in scope.values())):
                raise lc.ERROR('P_PROOF', 'Invalid scoped role section or reference binding')
            if any(boundary < len(instruction) and instruction[boundary] & 0xc0 == 0x80
                   for boundary in (start, end)):
                raise lc.ERROR('P_PROOF', 'Scoped section splits UTF-8')
            previous = end
            recorded.add(identity)


def _project_instructions(snapshot, specialties, assignment, workflow_selection, knowledge_scope):
    binding = knowledge_scope or (workflow_selection or {}).get('binding', {})
    common = {'responsibility': [assignment['responsibility']]}
    if binding.get('path') is not None:
        common['task'] = [binding['path']]
    product = (binding.get('scope') or {}).get('product')
    if product is not None:
        common['product'] = [product]
    targets = binding.get('knowledge_targets', [binding.get('knowledge_scope', {})])
    candidates = [{**target, **common} for target in targets]
    sections_by_role = snapshot['descriptor'].get('context_sections', {})
    instructions, excluded, discovery = [], {}, {}
    for slug in specialties:
        instruction = dict(snapshot['instructions'][slug])
        sections = sections_by_role.get(slug)
        if not sections:
            instructions.append(instruction)
            continue
        raw = instruction['text'].encode('utf-8')
        blocked = []
        admitted = set()
        chunks = []
        cursor = 0
        for section in sections:
            reference = section['reference']
            if any(all(set(dimensions.get(key, ())).intersection(values)
                       for key, values in section['scope'].items()) for dimensions in candidates):
                if reference:
                    admitted.add(reference)
                continue
            if reference and binding.get('discover_knowledge') and any(
                section['scope'].keys() & (target.keys() | ({'product'} if product else set()))
                and all(dimensions.get(key) in (None, [None])
                        or set(dimensions[key]).intersection(values)
                        for key, values in section['scope'].items())
                for target, dimensions in zip(targets, candidates)
            ):
                discovery[f'role-reference:{slug}:{reference}'] = {
                    'section': section['id'], 'scope': section['scope'],
                }
            chunks.append(raw[cursor:section['start']])
            cursor = section['end']
            if reference:
                blocked.append(reference)
        if chunks:
            projected = b''.join([*chunks, raw[cursor:]])
            instruction.update(text=projected.decode('utf-8'), blob_id=lc.blob(projected))
        instructions.append(instruction)
        if blocked:
            excluded[slug] = sorted(set(blocked) - admitted)
    entries = []
    for handle, entry in sorted(discovery.items()):
        slug, reference = handle.split(':', 2)[1:]
        if reference not in excluded.get(slug, ()):
            continue
        candidate = {'handle': handle, **entry}
        if len(entries) == _DISCOVERY_ENTRIES or len(lc.canonical({'references': [*entries, candidate]})) > _DISCOVERY_BYTES:
            break
        entries.append(candidate)
    return instructions, excluded, entries


def execution_route_allowed(provider, active):
    """Return whether a selected provider stays within an enrolled execution route.

    Args:
        provider: Candidate provider from the captured model registry.
        active: Provider pinned at bootstrap.
    Returns:
        Whether the candidate preserves exact direct API enrollment or the
        established native/process selection semantics.
    """
    if provider in model_router.DIRECT_API_PROVIDERS or active in model_router.DIRECT_API_PROVIDERS:
        return provider == active
    return True


def select_execution(assignment, snapshot, choice, *, workflow_selection=None, knowledge_scope=None):
    """Validate an entity's captured local professional choice, never a neighbor's.

    Args:
        assignment: Exact current functional mandate whose entity made the choice.
        snapshot: Verified global catalogue/model/capability snapshot.
        choice: Existing select_execution decision payload from that entity's return.
        knowledge_scope: Host-validated standalone scope linked to this exact assignment.
        workflow_selection: Host-evaluated exact workflow eligibility when the
            assignment cites a current attributable workflow-scope source.
    Returns:
        Selected professionals, model, exact execution descriptor and broker intersection.
    Raises:
        ProtocolError: Unknown staff, model, duties or execution capability fails closed.
    """
    _closed(choice, ('action', 'assignment', 'specialties', 'provider', 'workload_class', 'model_selector', 'reason', 'authority_proof', 'previous'))
    if choice['action'] != 'select_execution' or choice['authority_proof'] is not None or not _text(choice['reason']):
        raise lc.ERROR('P_SCOPE', 'Only an explicit local professional choice is supported')
    active = snapshot['descriptor']['bootstrap']['provider']
    if not execution_route_allowed(choice['provider'], active):
        raise lc.ERROR('P_SCOPE', 'Direct API execution requires the explicitly enrolled API route')
    specialties = choice['specialties']
    if (not isinstance(specialties, list) or not specialties or any(not _text(slug) for slug in specialties)
            or len(set(specialties)) != len(specialties)
            or any(slug not in snapshot['instructions'] for slug in specialties)):
        raise lc.ERROR('P_PROOF', 'Selected professionals must exist in the complete global catalogue')
    if 'workflow_scope' in assignment['routing']:
        if (workflow_selection is None or len(specialties) != 1
                or specialties[0] not in workflow_selection['eligible']):
            raise lc.ERROR('P_SCOPE', 'One eligible role is required for this exact workflow assignment')
    elif workflow_selection is not None:
        raise lc.ERROR('P_SCOPE', 'Workflow selection requires an explicit assignment scope')
    if knowledge_scope is not None and (workflow_selection is not None
            or snapshot['descriptor']['protocol'] != CONTEXT_PROTOCOL
            or knowledge_scope['scope_ref']['logical_id'] != question_knowledge_scope_id(assignment['owner'])):
        raise lc.ERROR('P_SCOPE', 'Standalone knowledge scope requires its exact validated input')
    roles = {row['slug']: row for row in snapshot['catalogue']['roles']}
    allowed = {'read', 'propose', 'materialize', 'measure'}
    for slug in specialties:
        tier = roles[slug].get('tool_tier')
        if tier not in _TIERS:
            raise lc.ERROR('P_PROOF', 'Selected professional has no supported tool tier')
        allowed &= _TIERS[tier]
    if assignment['responsibility'] in {'reviewer', 'integration_reviewer', 'receiver', 'measurement'}:
        allowed.discard('materialize')
    if assignment['responsibility'] == 'measurement' and 'measure' not in allowed:
        raise lc.ERROR('P_PROOF', 'Measurement work requires a measurement-capable professional')
    selector, model = _execution(snapshot['models'], choice, assignment['responsibility'])
    instructions, excluded, discovery = _project_instructions(snapshot, specialties, assignment, workflow_selection, knowledge_scope)
    result = {'specialties': list(specialties), 'model_selector': selector, 'model': model,
            'instructions': instructions,
            'allowed_operations': sorted(allowed)}
    if excluded:
        result['excluded_references'] = excluded
    if discovery and 'read' in allowed:
        result['knowledge_discovery'] = discovery
    if workflow_selection is not None:
        result['workflow_selection'] = lc._detach_json(workflow_selection)
    return result


def deferred_reference_handles(execution):
    """Return scoped read handles for exact selected work, using only captured bytes."""
    if execution['phase'] != 'work' or 'read' not in execution['allowed_operations']:
        return {}
    entries = execution['snapshot']['descriptor'].get('reference_blobs', {})
    return {'role-reference:' + slug + ':' + name: identifier
            for slug in execution['specialties'] for name, identifier in entries.get(slug, {}).items()
            if name not in execution.get('excluded_references', {}).get(slug, ())}


def discovered_knowledge_handles(execution):
    """Return the optional captured lookup page and exact eligible reference handles.

    Args:
        execution: Validated work selection and its immutable routing snapshot.
    Returns:
        A mapping of lookup or reference handles to content IDs and the lookup
        bytes to persist, or empty results when discovery was not requested.
    """
    entries = execution.get('knowledge_discovery', ())
    if not entries:
        return {}, None
    payload = lc.canonical({'references': entries})
    references = execution['snapshot']['descriptor']['reference_blobs']
    handles = {_DISCOVERY_HANDLE: lc.blob(payload)}
    for entry in entries:
        handle = entry['handle']
        slug, name = handle.split(':', 2)[1:]
        handles[handle] = references[slug][name]
    return handles, payload


def instruction_handles(execution, put_blob):
    """Return broker handles for the captured phase and effective instructions.

    Args:
        execution: Validated context execution with its immutable routing snapshot.
        put_blob: Immutable blob writer for the exact projected instruction bytes.
    Returns:
        Handle-to-blob map for the phase.
    Raises:
        OSError: An effective instruction blob cannot be stored.
    """
    descriptor = execution['snapshot']['descriptor']
    if execution['phase'] == 'work' and descriptor['protocol'] == CONTEXT_PROTOCOL:
        return {'instruction:' + item['slug']: put_blob(item['text'].encode('utf-8'))
                for item in execution['instructions']}
    return {'catalogue': descriptor['catalogue_blob_id'],
            **{'instruction:' + slug: identifier
               for slug, identifier in descriptor['instruction_blobs'].items()}}
