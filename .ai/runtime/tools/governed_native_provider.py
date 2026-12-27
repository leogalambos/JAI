#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Prepare existing native agents over the sole governed Store, never invoke LLMs.

The trusted active-session parent executes returned native invocation intent and
records actual handles/results through NativeSession. Input attribution records
the operator's supplied request; it is neither enrollment nor an L0 decision.
"""
from __future__ import annotations

import base64
import copy
import json
from jsonschema import Draft202012Validator, Draft7Validator
import hashlib
import json
import time
import uuid
from pathlib import Path

import agent_runtime
import governed_delivery as wire
import governed_routing as routing
from governed_structured_output import ASSIGNED_REVIEWED_ANSWERS
from governed_telemetry import observe
import lifecycle as lc
import model_router
import execution_profiles
import provider_projection

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ('what', 'why', 'how', 'who', 'where', 'when')


def _task_intent(task_bytes, result_spec, entry_question):
    """Unpack the trusted parent's task and resolve its declared result centrally."""
    try:
        intent = lc.loads(task_bytes)
    except ValueError:
        return task_bytes, result_spec
    if not isinstance(intent, dict) or intent.get('protocol') != 'jai.layered-task/1':
        return task_bytes, result_spec
    if (set(intent) != {'protocol', 'task', 'result'} or not isinstance(intent['task'], str)
            or not intent['task'].strip() or result_spec is not None):
        raise ValueError('Invalid or conflicting native Layered task intent')
    result = intent['result']
    if result is None:
        return intent['task'].encode(), None
    if (entry_question is not None or not isinstance(result, dict) or set(result) != {'contract_id', 'context'}
            or not isinstance(result['contract_id'], str) or not isinstance(result['context'], dict)):
        raise ValueError('A terminal Layered result requires a registered contract and context')
    import content_spec
    return intent['task'].encode(), content_spec.ContentSpec(ROOT).resolve(result['contract_id'], result['context'])


_COMMON_INSTRUCTIONS = (
    'Use only exact delivered references and their use scopes.',
    'Preserve inherited L0 requirements; request changes from their owner.',
    'Local entities choose their own specialties and models; reviewers never fix or self-approve.',
    'Return actual work; do not invent evidence, verdicts, native handles or human authority.',
    'Request resources with existing read(handle); the parent relays actual bytes when native Read is absent.',
    'When Codex exposes no dedicated Read tool, semantic Read may use its read-only execution wrapper '
    'solely to retrieve exact delivered paths. This grants no general shell, mutation, model or '
    'client subprocess, network, or unrelated files authority.',
    'Return the actual semantic envelope or an entitled member broker request; the host encodes structural metadata.',
    'Only the actual tool ceiling and L0 sandbox apply; no Bash or Write permission is inferred.',
)


def _task_name(invocation):
    """Map an exact opaque invocation to a deterministic native-safe correlation name."""
    return 'jai_' + hashlib.sha256(invocation.encode('utf-8')).hexdigest()[:24]


def _reference(store, logical_id, family, record):
    value = lc.record_manifest(store.engagement, 'default', logical_id, family, record)
    return {'engagement': store.engagement, 'scope': 'default',
            'logical_id': logical_id, 'version_id': lc.version_id(value)}


def _profile(controller, work_item, request_ttl_ms, limits, deadline_ms, local_budget):
    obligations = []
    for layer in range(1, 7):
        for question in QUESTIONS:
            owner = {'layer': layer, 'work_kind': 'question', 'question': question,
                     'work_item': work_item}
            for role, family in (('input', 'source'), ('answer', 'product'),
                                 ('professional_review', 'assessment')):
                obligations.append({'slot_id': f'L{layer}:{work_item}:{question}-{role}',
                    'owner': owner, 'subject_kind': 'answer', 'role': role,
                    'required_kind': family, 'minimum': 1, 'maximum': 1,
                    'allow_exclusion': False, 'exclusion_owner': None})
        owner = {'layer': layer, 'work_kind': 'integration', 'question': None,
                 'work_item': work_item}
        for role, subject in (('integration_review', 'bundle'), ('receiving_acceptance', 'handoff')):
            obligations.append({'slot_id': f'L{layer}:{work_item}:integration-{role}',
                'owner': owner, 'subject_kind': subject, 'role': role,
                'required_kind': 'assessment', 'minimum': 1, 'maximum': 1,
                'allow_exclusion': False, 'exclusion_owner': None})
    return {'owner': controller, 'profile_id': 'native-layered', 'protocol': wire.PROTOCOL,
            'source_profiles': [], 'obligations': obligations, 'max_clock_skew_ms': 5000,
            'max_request_duration_ms': request_ttl_ms, 'local_budget': copy.deepcopy(local_budget),
            'authority_policy_id': 'host-authority', 'routing_policy_id': 'host-routing',
            'content_profile': None, 'scheduling': {'collection_window_ms': min(60000, request_ttl_ms),
                'control_limits': copy.deepcopy(limits), 'initial_deadline_ms': deadline_ms, 'max_search_steps': None,
                'max_escalation_rounds': 10}}


def _packaged_role_context(runtime, skills, rows, instructions):
    """Load references and section ranges from the same exact role projection."""
    manifest = runtime / 'role-composition.json'
    index, sections = {}, {}
    if manifest.exists():
        composition = lc.loads(manifest.read_bytes())
        if composition.get('schema_version') != 1 or set(composition['roles']) != set(instructions):
            raise ValueError('Packaged composition differs from the exact role catalogue')
        inventory = composition.get('knowledge_sections', {})
        if any(not item.get('classified') for item in inventory.values()):
            raise ValueError('Packaged composition contains unclassified role knowledge')
        for row in rows:
            slug = row['slug']
            role = composition['roles'][slug]
            if hashlib.sha256(instructions[slug]).hexdigest() != role['instruction_sha256']:
                raise ValueError('Packaged role instructions differ from composition: ' + slug)
            if role.get('context_sections'):
                sections[slug] = role['context_sections']
            prefix = '.ai/skills/' + row['skill'] + '/references/'
            for module in role['modules']:
                for section in module['sections']:
                    if section['delivery'] == 'optional':
                        projection = section['projection_path']
                        if not projection.startswith(prefix + 'knowledge/'):
                            raise ValueError('Deferred reference is outside its packaged skill: ' + projection)
                        index.setdefault(slug, {})[projection.removeprefix(prefix)] = section['reference_sha256']
    else:
        source = runtime / 'knowledge/infrastructure-role-guidance.json'
        if not source.exists():
            return {}, {}
        guidance = lc.loads(source.read_bytes())
        if guidance.get('schema_version') != 1 or not isinstance(guidance.get('roles'), dict):
            raise ValueError('Invalid packaged infrastructure guidance')
        for row in rows:
            overlay = guidance['roles'].get(row['path'])
            if overlay is None:
                continue
            slug = row['slug']
            suffix = overlay['supplement'].encode('utf-8')
            instruction = instructions[slug]
            if (not suffix or not instruction.endswith(suffix)
                    or hashlib.sha256(instruction[:-len(suffix)]).hexdigest() != overlay['baseline']):
                # The source checkout retains the unmodified professional input
                # to the composer. Only installed exact role projections carry
                # the deferred attachments.
                if hashlib.sha256(instruction).hexdigest() != overlay['baseline']:
                    raise ValueError('Packaged role guidance does not match: ' + slug)
                continue
            index[slug] = overlay['references']
            if overlay.get('context_sections'):
                sections[slug] = overlay['context_sections']
    result = {}
    for row in rows:
        slug = row['slug']
        base = (skills / row['skill'] / 'references').resolve()
        for name, digest in index.get(slug, {}).items():
            path = (base / name).resolve()
            if (not name.startswith('knowledge/') or not path.is_relative_to(base)
                    or b'(' + name.encode() + b')' not in instructions[slug]):
                raise ValueError('Deferred reference is outside its effective instructions: ' + name)
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError('Deferred reference differs from packaged composition: ' + name)
            result.setdefault(slug, {})[name] = raw
    return result, sections

def bootstrap(store, task_bytes, criteria_bytes, provider, work_item, limits,
              deadline_ms, model_config=None, *, human_id='L0-operator',
              destinations=(), tools=(), packet_bytes=2097152, total_bytes=8388608, local_budget=None,
              project=None, execution_profile=None, execution_context_policy=None, sabsa_row_policy=None,
              workflow_policy=None, workflow_scopes=(), knowledge_scopes=(), project_inputs=None, authoring_contract=None,
              entry_question=None, result_spec=None, sabsa=False, sabsa_scope=None, framework_lock=None):
    """Start a new-format engagement from the actual operator's explicit inputs.

    Args:
        store: Sole empty engagement Store; existing history is never replaced.
        task_bytes: Exact nonempty UTF-8 user request bytes.
        criteria_bytes: Exact nonempty UTF-8 operator acceptance criteria bytes.
        provider: Explicit native or direct API route; no client is launched.
        work_item: Stable explicit outcome identity, not a staffing choice.
        limits: Optional aggregate elapsed_ms/ms bounds; [] imposes no task cap.
        deadline_ms: Explicit future aggregate stop, or None for no global deadline.
        model_config: Optional existing model-registry override path, captured once.
        project: Project root for optional execution preferences, otherwise cwd.
        execution_profile: Explicit new-run profile selection, never a resume override.
        sabsa_row_policy: Validated immutable scheduling mode and exact row prerequisite maps.
        workflow_policy: Exact reviewed policy bytes explicitly supplied for this new enrollment.
        authoring_contract: Optional exact contract bytes explicitly supplied at new enrollment.
        workflow_scopes: Exact attributable workflow question-scope bytes supplied by the host.
        project_inputs: Optional mapping of exact relative project names to source bytes.
        entry_question: Optional exact L1 question for a bounded author and review.
        result_spec: Optional compiled registered content specification for the L6 artifact.
        sabsa: Pin the dedicated SABSA profile in the immutable routing snapshot.
        sabsa_scope: Optional exact JSON scope, lifecycle stage and mandatory
            identified subjects or artefacts supplied by the native parent.
        framework_lock: Optional resolved SABSA methodology for this enrollment only.
        knowledge_scopes: Exact standalone question-scope input bytes supplied by the host.
        execution_context_policy: Explicit context from a current session selection;
            captured once at new-run entry, never applied on resume.
        human_id: Attribution of the current input supplier, not a verified signer.
        destinations: Existing explicit host destination enrollments, if needed.
        tools: Existing explicit measurement enrollments, if needed.
        packet_bytes: Existing per-packet byte ceiling.
        total_bytes: Existing per-run logical transfer ceiling.
        local_budget: Optional exact iteration_ms/max_reworks configuration; defaults
            to 600000 milliseconds per local iteration and three actual reworks.
    Returns:
        Bootstrap receipt, exact source/profile references and default host config.
    Raises:
        ValueError, ProtocolError, OSError: Invalid input, unavailable resources,
            existing engagement, or rejection by the unchanged bootstrap boundary.
    """
    now = int(time.time() * 1000)
    if (provider not in {'codex', 'claude', 'openai-api', 'anthropic-api'} or not work_item or not human_id
            or deadline_ms is not None and (type(deadline_ms) is not int or deadline_ms <= now)):
        raise ValueError('Explicit active provider, identities and future deadline required')
    for raw in (task_bytes, criteria_bytes):
        if not isinstance(raw, bytes) or not raw.decode('utf-8').strip():
            raise ValueError('Exact nonempty UTF-8 task and criteria bytes required')
    if any(set(item) != {'metric', 'unit', 'ceiling'}
            or item['metric'] != 'elapsed_ms' or item['unit'] != 'ms'
            or type(item['ceiling']) is not int or item['ceiling'] <= 0 for item in limits):
        raise ValueError('Native accounting requires finite elapsed_ms/ms limits')
    local_budget = {'iteration_ms': 600000, 'max_reworks': 3} if local_budget is None else copy.deepcopy(local_budget)
    if (set(local_budget) != {'iteration_ms', 'max_reworks'} or type(local_budget['iteration_ms']) is not int
            or local_budget['iteration_ms'] <= 0 or type(local_budget['max_reworks']) is not int
            or local_budget['max_reworks'] < 0):
        raise ValueError('Local budgets require positive iteration_ms and a nonnegative max_reworks')
    if store.read().initialized:
        raise ValueError('Native bootstrap requires an empty engagement')
    if entry_question is not None and entry_question not in QUESTIONS:
        raise ValueError('Native entry question must be one of the six registered questions')
    if sabsa:
        if entry_question is not None:
            raise ValueError('SABSA requires assessment of the full matrix')
        authoring_contract = routing.enroll_sabsa_contract(authoring_contract, framework_lock=framework_lock)
        scoped_delivery = routing.delivery_scope(sabsa_scope, routing._parse_authoring_contract(authoring_contract))
        if framework_lock is not None and scoped_delivery is not None:
            if scoped_delivery['scope'] != framework_lock['lock']['selection']['scope']:
                raise ValueError('Delivery scope differs from the selected methodology scope')
        if scoped_delivery is not None and not set(scoped_delivery.get('observed_inputs', [])) <= {
                'project-input:' + name for name in (project_inputs or {})}:
            raise ValueError('Explicit observed evidence must name actual supplied project inputs')
    elif sabsa_scope is not None or framework_lock is not None:
        raise ValueError('Explicit SABSA scope requires dedicated SABSA enrollment')
    if result_spec is not None:
        import content_spec
        if (entry_question is not None or not isinstance(result_spec, dict)
                or not isinstance(result_spec.get('artifact_id'), str)
                or content_spec.ContentSpec(ROOT).resolve(
                    result_spec['artifact_id'], result_spec.get('context', {})) != result_spec):
            raise ValueError('Result specification must match the installed registered contract for this layered run')
    original_task = task_bytes
    task_bytes, result_spec = _task_intent(task_bytes, result_spec, entry_question)
    if criteria_bytes == original_task:
        criteria_bytes = task_bytes
    controller = {'kind': 'controller', 'id': 'native-controller'}
    human = {'kind': 'authority', 'id': human_id}
    task = {'owner': human, 'source_role': 'input', 'origin': human,
            'material': [store.put_blob(task_bytes)], 'criteria': [], 'inherited': []}
    task_ref = _reference(store, 'request', 'source', task)
    criteria = {'owner': human, 'source_role': 'criteria', 'origin': human,
        'material': [store.put_blob(criteria_bytes)], 'criteria': [{'id': 'operator-criteria',
            'requirement': task_ref, 'statement': criteria_bytes.decode('utf-8'),
            'evidence_slots': []}], 'inherited': [task_ref]}
    models, _ = model_router.effective_registry(model_config)
    models['execution_profile'] = execution_profiles.resolve(
        Path.cwd() if project is None else project, models, provider, execution_profile,
        context_policy=execution_context_policy)
    models.pop('sabsa_row_policy', None)
    models.pop(routing.SABSA_PROFILE_KEY, None)
    models.pop(routing.SABSA_BASELINE_KEY, None)
    models.pop(routing.SABSA_PROJECTION_KEY, None)
    models.pop(routing.SABSA_SCOPE_KEY, None)
    if sabsa_row_policy is not None:
        models['sabsa_row_policy'] = sabsa_row_policy
    if sabsa:
        models[routing.SABSA_PROFILE_KEY] = routing.SABSA_PROFILE
        models[routing.SABSA_BASELINE_KEY] = routing.baseline_digest(authoring_contract)
        models[routing.SABSA_PROJECTION_KEY] = hashlib.sha256(authoring_contract).hexdigest()
        if scoped_delivery is not None:
            models[routing.SABSA_SCOPE_KEY] = scoped_delivery
    selector, _ = model_router.resolve_snapshot(models, provider, 'light')
    catalogue = (ROOT / 'roles.json').read_bytes()
    rows = lc.loads(catalogue)['roles']
    skills = ROOT.parent / 'skills' if (ROOT.parent / 'skills').is_dir() else ROOT / 'skills'
    instructions = {row['slug']: (skills / row['skill'] / 'references' /
                    (row['slug'] + '.md')).read_bytes() for row in rows}
    capabilities = {'effects': [
        {'operation': operation, 'tool_policy': None, 'destination_handle': None}
        for operation in ('read', 'propose')], 'limits': copy.deepcopy(limits)}
    capabilities['effects'].extend({'operation': 'materialize', 'tool_policy': None,
        'destination_handle': item['handle']} for item in destinations)
    capabilities['effects'].extend({'operation': 'measure', 'tool_policy': item['policy'],
        'destination_handle': None} for item in tools)
    references, sections = _packaged_role_context(ROOT, skills, rows, instructions)
    policy = {'owner': human, 'source_role': 'policy', 'origin': human,
        'material': routing.capture_policy('host-routing', catalogue, lc.canonical(models),
            instructions, {'provider': provider, 'workload_class': 'light',
                           'model_selector': selector}, capabilities, store.put_blob,
            workflow_policy=workflow_policy, references=references, context_sections=sections,
            authoring_contract=authoring_contract),
        'criteria': [], 'inherited': []}
    inputs = [('request', task), ('criteria', criteria), ('role-routing', policy)]
    if sabsa_scope is not None:
        inputs.append(('sabsa-delivery-scope', {'owner': human, 'source_role': 'input', 'origin': human,
            'material': [store.put_blob(sabsa_scope)], 'criteria': [], 'inherited': [task_ref]}))
    if entry_question is not None:
        inputs.append(('native-entry-question', {'owner': human, 'source_role': 'input', 'origin': human,
            'material': [store.put_blob(entry_question.encode('utf-8'))], 'criteria': [], 'inherited': []}))
    if result_spec is not None:
        requirement = {'contract_id': result_spec['artifact_id'],
                       'compiled_spec_hash': result_spec['compiled_spec_hash'],
                       'context': result_spec['context']}
        inputs.append(('native-result-contract', {'owner': human, 'source_role': 'input', 'origin': human,
            'material': [store.put_blob(lc.canonical(requirement)),
                         store.put_blob(lc.canonical(result_spec))], 'criteria': [], 'inherited': []}))
    for name, raw in sorted((project_inputs or {}).items()):
        inputs.append(('project-input:' + name, {'owner': human, 'source_role': 'input', 'origin': human,
            'material': [store.put_blob(raw)], 'criteria': [], 'inherited': []}))
    if workflow_scopes and workflow_policy is None:
        raise ValueError('Question workflow scopes require an explicitly enrolled workflow policy')
    if workflow_policy is not None:
        checked = {}
        decoded = lc.loads(workflow_policy)
        profiled = isinstance(decoded, dict) and 'specialist_profiles' in decoded
        if workflow_scopes and not profiled:
            raise ValueError('New native question scopes require a checked specialist profile policy')
        if profiled:
            import content_workflow

            contracts = lc.loads((ROOT / 'artifacts/contracts/role-deliverables.v3.json').read_bytes())['contracts']
            ancestry = lc.loads((ROOT / 'role-composition.json').read_bytes())['roles']
            checked = {'current_workflows': content_workflow.load_bindings(ROOT),
                       'current_contracts': {item['id']: item for item in contracts},
                       'current_ancestry': {slug: item['ancestry'] for slug, item in ancestry.items()}}
        snapshot = routing.load_policy(policy, store._blob, **checked)
        for raw in workflow_scopes:
            scope = lc.loads(raw)
            owner = scope.get('procedure_owner') if isinstance(scope, dict) else None
            if (not wire.validator('common.schema.json', 'ownership').is_valid(owner)
                    or owner['work_kind'] != 'question' or owner['work_item'] != work_item):
                raise ValueError('Workflow scope must identify an exact question in this work item')
            logical_id = routing.procedure_scope_id(owner)
            record = {'owner': human, 'source_role': 'input', 'origin': human,
                      'material': [store.put_blob(raw)], 'criteria': [], 'inherited': []}
            reference = _reference(store, logical_id, 'source', record)
            routing.workflow_eligibility({'owner': owner, 'responsibility': 'author',
                'procedure_task': True, 'routing': {'workflow_scope': reference}}, snapshot, scope, reference)
            inputs.append((logical_id, record))
    if knowledge_scopes and not sections:
        raise ValueError('Standalone knowledge scopes require a classified role projection')
    if knowledge_scopes and workflow_policy is None:
        snapshot = routing.load_policy(policy, store._blob)
    for raw in knowledge_scopes:
        scope = lc.loads(raw)
        owner = scope.get('owner') if isinstance(scope, dict) else None
        if (not wire.validator('common.schema.json', 'ownership').is_valid(owner)
                or owner['work_kind'] != 'question' or owner['work_item'] != work_item):
            raise ValueError('Knowledge scope must identify an exact question in this work item')
        identifier = routing.question_knowledge_scope_id(owner)
        workflow_id = routing.procedure_scope_id(owner)
        if any(name in {identifier, workflow_id} for name, _ in inputs):
            raise ValueError('One attributable knowledge scope representation is allowed per question')
        record = {'owner': human, 'source_role': 'input', 'origin': human,
                  'material': [store.put_blob(raw)], 'criteria': [], 'inherited': []}
        reference = _reference(store, identifier, 'source', record)
        routing.standalone_knowledge_scope(owner, scope, reference, snapshot)
        inputs.append((identifier, record))
    request_ttl_ms = local_budget['iteration_ms']
    profile = _profile(controller, work_item, request_ttl_ms, limits, deadline_ms, local_budget)
    if sabsa:
        profile['profile_id'] = routing.baseline_profile_id(models)
    bootstrap_expiry = now + request_ttl_ms
    if deadline_ms is not None:
        bootstrap_expiry = min(bootstrap_expiry, deadline_ms)
    message = {'protocol': wire.PROTOCOL, 'message_type': 'bootstrap', 'message_id': '0' * 64,
        'request_id': str(uuid.uuid4()), 'correlation_id': work_item,
        'engagement': store.engagement, 'scope': 'default', 'sender': controller,
        'recipient': controller, 'context': None, 'profile': None,
        'expected_head': lc.ZERO, 'issued_at_ms': now, 'expires_at_ms': bootstrap_expiry,
        'causes': [], 'attachments': [], 'payload': {'controller_id': controller['id'],
            'use_scopes': ['default'], 'profile': {'logical_id': 'profile', 'record': profile},
            'l0_inputs': [{'logical_id': name, 'record': record} for name, record in inputs]}}
    message['message_id'] = wire.message_id(message)
    config = {'protocol': 'jai.host-dispatch/1', 'workers': [],
              'destinations': list(destinations), 'tools': list(tools),
              'limits': {'packet_bytes': packet_bytes, 'total_bytes': total_bytes}}
    # Validate host assets before committing initial state, using its existing gate.
    import governed_dispatch
    governed_dispatch.Dispatcher(store, config)
    response = store.submit(lc.canonical(message))
    if response['status'] != 'committed':
        raise lc.ERROR(response['error']['code'], response['error']['message'])
    return {'receipt': response['receipt'], 'profile': _reference(store, 'profile', 'profile', profile),
            'sources': {name: _reference(store, name, 'source', record) for name, record in inputs},
            'config': config}


def assigned_reviewed_answers(assignment):
    """Return the six exact input refs for an ordinary layered integrator, or None.

    Args:
        assignment: The actual pinned structural assignment.
    """
    if (assignment['responsibility'] != 'integrator'
            or (assignment.get('procedure_task') or {}).get('path') != '/integration_task'):
        return None
    refs = [ref for binding in assignment['inputs'] if binding['slot_id'] == 'reviewed_answers'
            for ref in binding['refs']]
    return refs if len(refs) == 6 and len({ref['version_id'] for ref in refs}) == 6 else None


def _response_contract(packet, assignment, profile):
    """Describe actual role semantics without asking a model to author wire metadata."""
    role = 'selection' if packet['execution']['phase'] == 'selection' else assignment['responsibility']
    purposes = {
        'selection': 'Choose actual catalogue specialties and an available model for your own professional mandate.',
        'setter': 'Formulate actual local requirements and a closed question or layer procedure. On discretionary returns make an explicit ordinary owner_action; never invent a review. Criterion evidence_slots names additional separately qualified observation prerequisites. Use [] for ordinary candidate-content review. The answer slot, assessed subject and review/proof slots are not observation bindings; do not list them as evidence_slots.',
        'author': 'Produce the actual answer, chosen evidence and limitations against your exact local mandate.',
        'reviewer': 'Independently assess the actual assigned candidate. Supply your explicit verdict, rationale, findings and conditions; never fix it.',
        'integration_reviewer': 'Independently assess the actual integration bundle with an explicit verdict, rationale, findings and conditions.',
        'receiver': 'Independently assess the exact adjacent handoff. Explicit acceptance is a professional verdict, not a release or human authority.',
        'integrator': 'Integrate actual assigned answers, preserving chosen answer relationships and limitations. Do not fabricate approval.',
        'measurement': 'Report actual observations, evidence and unavailable or failed measurements honestly.'}
    if role in {'author', 'measurement', 'reviewer', 'integration_reviewer', 'receiver'}:
        purposes[role] += (' Evidence references denote additional observation products qualified before use, '
                           'not request, criteria, assignment or source citations. Use [] when none are needed; '
                           'the host already binds input and criteria provenance. Keep source citations in actual material.')
    if role == 'integrator':
        purposes[role] += (' Use the declared answers and related relationships; do not add an evidence field. '
                           'The host binds input and criteria provenance. Keep source citations in actual material.')
    owners = [item for item in profile['obligations'] if item['owner'] == assignment['owner']
              or (role == 'setter' and assignment['owner']['work_kind'] == 'integration'
                  and item['owner']['layer'] == assignment['owner']['layer']
                  and item['owner']['work_item'] == assignment['owner']['work_item'])]
    return {'purpose': purposes[role], 'mandate': purposes[assignment['responsibility']],
        'recipient': profile['owner'], 'profile_obligations': owners,
        'semantic_kind': role,
        'mechanics': ('Return exactly {format,results} using format jai.semantic-return/1. '
            'Complete the issued member/kind skeleton with specialties, provider, workload_class, '
            'model_selector and your actual reason. specialties are exact catalogue row.slug values, '
            'never display labels. Match the model selector to its provider/workload availability entry.'
            if role == 'selection' else
            'Return jai.semantic-return/1 with one actual role result per issued member. '
            'Use only declared aliases in reference fields. Domain materials and business identifiers '
            'remain your actual content. The host fills exact structural metadata; do not calculate '
            'hashes, construct wire records, copy context fields or invent a verdict.')}


def _operator_projections(execution, responsibility, provider, models, workload):
    """Preserve each selected specialty's canonical operator under common ceilings."""
    models = copy.deepcopy(models)
    # Projections must describe the exact validated selection, including effort.
    selected = copy.deepcopy(execution['model'])
    selected.pop('execution', None)
    models['providers'][provider]['classes'][workload] = selected
    groups = {}
    if execution['phase'] == 'selection':
        groups['role-router'] = []
    else:
        rows = {row['slug']: row for row in execution['snapshot']['catalogue']['roles']}
        for slug in execution['specialties']:
            groups.setdefault(rows[slug]['operator_agent'], []).append(slug)
    contracts = agent_runtime.contracts()
    operators, ceilings, sources = [], [], {}
    for name in groups:
        source = model_router.agent_root() / (name + '.md')
        frontmatter, _ = provider_projection.split_frontmatter(source.read_text(encoding='utf-8'))
        ceiling = {tool.strip() for tool in frontmatter.get('tools', '').split(',') if tool.strip()}
        if responsibility in {'reviewer', 'integration_reviewer', 'receiver', 'measurement'}:
            ceiling -= {'Write', 'Edit'}
        ceilings.append(ceiling)
        sources[name] = source, ceiling
    common_tools = set.intersection(*ceilings)
    if provider in {'openai-api', 'anthropic-api'}:
        common_tools &= {'Read', 'Grep', 'Glob'}
    for name, specialties in groups.items():
        source, tools = sources[name]
        contract = copy.deepcopy(contracts.get(name))
        if contract is not None:
            contract['workload_class'] = workload
        if provider in {'openai-api', 'anthropic-api'}:
            _, instructions = provider_projection.split_frontmatter(source.read_text(encoding='utf-8'))
            projection = instructions.encode('utf-8')
            provider_config = None
        else:
            projection = (provider_projection.render_codex_skill(source, 'agent', name, models, workload_class=workload, tool_ceiling=common_tools)
                          if provider == 'codex' else provider_projection.render_claude_agent(source, models, workload_class=workload, tool_ceiling=common_tools))
            provider_config = (agent_runtime.provider_config(contract, provider, registry=models, tool_ceiling=common_tools)
                               if contract is not None else None)
        operators.append({'agent': name, 'specialties': specialties,
            'source_tools': sorted(tools), 'projection': projection.decode('utf-8'),
            'provider_config': provider_config,
            'contract_status': 'registered-contract' if contract is not None else 'canonical-source-only'})
    operations = set(execution.get('allowed_operations', ['read', 'propose']))
    if responsibility in {'reviewer', 'integration_reviewer', 'receiver', 'measurement'}:
        operations.discard('materialize')
    return operators, sorted(common_tools), sorted(operations)


def _project_schema(definition, documents, document='semantic-return.schema.json'):
    """Copy only the referenced definitions required by one actual semantic role."""
    definitions = {}
    def project(value, current):
        if isinstance(value, list):
            return [project(item, current) for item in value]
        if not isinstance(value, dict):
            return value
        result = {}
        for key, child in value.items():
            if key != '$ref':
                result[key] = project(child, current)
                continue
            filename, _, fragment = child.partition('#')
            filename = filename or current
            parts = fragment.lstrip('/').split('/')
            if len(parts) != 2 or parts[0] != '$defs' or filename not in documents:
                raise ValueError('Only maintained exact semantic schema definitions may be projected')
            name = filename.removesuffix('.schema.json').replace('-', '_') + '__' + parts[1]
            if name not in definitions:
                definitions[name] = {}
                definitions[name] = project(documents[filename]['$defs'][parts[1]], filename)
            result[key] = '#/$defs/' + name
        return result
    selected = project(definition, document)
    return {'$schema': 'https://json-schema.org/draft/2020-12/schema', **selected, '$defs': definitions}


def _assessment_schema(documents, assignment, packet):
    """Narrow new findings to one exact ID from the assigned criteria source."""
    semantic = documents['semantic-return.schema.json']
    criteria = next(item['record']['criteria'] for item in packet['manifest']
                    if item['ref'] == assignment['criteria'])
    finding = semantic['$defs']['finding']
    finding['properties'].pop('criterion')
    finding['properties']['criterion_id'] = {
        'type': 'string', 'enum': sorted({row['id'] for row in criteria}),
        'description': 'One exact assigned criterion ID. Split multi-criterion findings into separate items.'}
    finding['required'][finding['required'].index('criterion')] = 'criterion_id'
    if not criteria:
        # A carried reference may still be assessed by the ordinary Store.
        for kind in ('reviewer', 'integration_reviewer', 'receiver'):
            semantic['$defs'][kind]['properties']['findings']['items'] = {'$ref': '#/$defs/reference'}


def _owner_action_schemas(decisions):
    """Return the exact ordinary decision clauses with host-owned proof omitted."""
    ordinary = {'rework', 'reformulate', 'select', 'invalidate', 'reinstate', 'terminate', 'resolve_escalation'}
    actions = []
    for clause in decisions['oneOf']:
        if clause.get('properties', {}).get('action', {}).get('const') not in ordinary:
            continue
        body = copy.deepcopy(clause)
        body['properties'].pop('authority_proof', None)
        body['required'] = [name for name in body['required'] if name != 'authority_proof']
        actions.append(body)
    return actions


def _semantic_owner_refs(value):
    """Use the same declared reference aliases that the semantic codec accepts."""
    if isinstance(value, list):
        return [_semantic_owner_refs(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {key: _semantic_owner_refs(child) for key, child in value.items()}
    target = result.get('$ref', '')
    if target == 'common.schema.json#/$defs/reference':
        result['$ref'] = '#/$defs/reference'
    elif target.startswith('#/'):
        result['$ref'] = 'decision.schema.json' + target
    return result


def member_output_schemas(view, read_blob):
    """Read the pinned output schemas in member order.

    Args:
        view: Exact prepared physical model view.
        read_blob: Reader for the immutable resource identified by its digest.
    Returns:
        Mapping from issued member key to its closed output schema.
    Raises:
        ValueError, OSError: The pinned schema cannot be decoded or retrieved.
    """
    schemas = {}
    for member in view['members']:
        resource = member['resources']['member_semantic_contract']
        if isinstance(resource, int):
            resource = view['resource_descriptors'][resource]
        schemas[member['member']] = lc.loads(read_blob(resource['handle'].removeprefix('resource:')))
    return schemas


def _output_schema(session, view):
    """Restore the exact prepared member schemas and bind their batch positions."""
    schemas = list(member_output_schemas(view, session.store._blob).values())
    if len(schemas) == 1:
        return schemas[0]
    definitions, items = {}, []
    for index, schema in enumerate(schemas):
        prefix = f'member_{index}_'
        def rename(value):
            if isinstance(value, list):
                return [rename(item) for item in value]
            if isinstance(value, dict):
                return {key: '#/$defs/' + prefix + child.removeprefix('#/$defs/')
                        if key == '$ref' else rename(child) for key, child in value.items()}
            return value
        definitions.update({prefix + name: rename(body) for name, body in schema['$defs'].items()})
        items.append(rename(schema['properties']['results']['items']))
    result = copy.deepcopy(schemas[0])
    result['$defs'] = definitions
    result['properties']['results'] = {
        'type': 'array', 'minItems': len(items), 'maxItems': len(items),
        'prefixItems': items, 'items': False}
    return result


STRUCTURED_OUTPUT = 'jai.semantic-return/1'


def _bind_content_materials(result, view):
    """Attach only host-owned technical provenance to actual scoped domain material."""
    member, = view['members']
    binding = member.get('material_binding')
    if not binding:
        return
    manifest = binding['context_manifest']

    def bind(body, fields):
        if not isinstance(body, dict) or any(key in body and body[key] != value for key, value in fields.items()):
            raise ValueError('The supplied material provenance differs from the exact host binding')
        body.update(fields)

    contract_ids = binding.get('contracts', [])
    for material in result.get('materials', []):
        value = material.get('json')
        if not isinstance(value, dict):
            continue
        contract = value.get('contract_id')
        if not isinstance(contract, str) or contract not in contract_ids:
            continue
        token = {'context': manifest['context'], 'logical_id': result['logical_id'], 'contract_id': contract}
        bind(value.setdefault('producer', {}), {'context_manifest': manifest, 'attestation': token})

    reviewed = binding.get('reviewed_semantic_hashes', [])
    for finding in result.get('findings', ()):
        for material in finding.get('materials', []):
            value = material.get('json')
            if not isinstance(value, dict):
                continue
            body = value.get('data', value)
            if (not isinstance(body, dict) or not {'unit_reviews', 'compiled_spec_hash', 'context_hash', 'findings'} <= body.keys()
                    or body.get('semantic_hash') not in reviewed):
                continue
            bind(body, {'context_manifest': manifest,
                        'attestation': {'context': manifest['context'], 'logical_id': finding['logical_id']}})


def bind_worker_content(value, invocation, capture, view, schemas):
    """Bind new scoped worker content to its exact issued semantic envelope.

    Args:
        value: Parsed untouched provider response.
        invocation: Immutable physical identity and exact singleton membership.
        capture: Trusted carrier observation containing the actual wire schema digest.
        view: Pinned prepared model view.
        schemas: Exact canonical member schemas from the prepared delivery.
    Returns:
        Canonical-shaped output with system identity supplied by the host. A
        legacy capture is returned unchanged.
    Raises:
        ValueError: A projection, structure or professional block prevents admission.
    """
    from governed_structured_output import (ANTHROPIC_WIRE_CONTENT, ANTHROPIC_WORKER_CONTENT, CLAUDE_SCOPED_CONTENT,
        CLAUDE_WORKER_CONTENT, CODEX_SCOPED_CONTENT, HOST_SELECTION_PROJECTIONS, OPENAI_SCOPED_CONTENT,
        OPENAI_WORKER_CONTENT, WORKER_CONTENT, anthropic_grammar, claude_content_schema, claude_draft7_schema,
        normalize_codex_return)

    projection = view.get('return', {}).get('worker_projection')
    observed = capture.get('structured_projection') if isinstance(capture, dict) else None
    if projection is None and observed not in {WORKER_CONTENT, CLAUDE_WORKER_CONTENT, OPENAI_WORKER_CONTENT,
                                                ANTHROPIC_WORKER_CONTENT, *HOST_SELECTION_PROJECTIONS}:
        return value

    def reject(rule, diagnostic):
        raise ValueError(STRUCTURED_ERROR + lc.canonical({
            'path': '/work', 'rule': rule, 'allowed': [], 'diagnostic': diagnostic}).decode())

    role = 'selection' if invocation['phase'] == 'selection' else invocation['responsibility']
    expected = {'codex': {WORKER_CONTENT} if role in {'author', 'reviewer'} else {CODEX_SCOPED_CONTENT},
                'claude': {CLAUDE_WORKER_CONTENT, CLAUDE_SCOPED_CONTENT},
                'openai-api': {OPENAI_WORKER_CONTENT, OPENAI_SCOPED_CONTENT} if role not in {'author', 'reviewer'} else {OPENAI_WORKER_CONTENT},
                'anthropic-api': {ANTHROPIC_WORKER_CONTENT, ANTHROPIC_WIRE_CONTENT}}.get(invocation['provider'], set())
    if (projection not in expected or observed != projection
            or capture.get('structured_output') != STRUCTURED_OUTPUT
            or len(invocation['members']) != 1):
        reject('projection-mismatch', 'The capture must use its exact prepared scoped worker projection.')
    member, = invocation['members']
    key = member['member_key']
    canonical = schemas[key]
    bind_selection = projection in HOST_SELECTION_PROJECTIONS and role == 'selection'
    schema = claude_content_schema(canonical, role, bind_selection_receipt=bind_selection,
                                   bind_assigned_answers=projection in HOST_SELECTION_PROJECTIONS)
    if projection == CLAUDE_SCOPED_CONTENT:
        schema = claude_draft7_schema(schema)
    if capture.get('output_schema_sha256') != hashlib.sha256(lc.canonical(schema)).hexdigest():
        reject('projection-mismatch', 'The captured provider schema differs from the issued worker contract.')
    if projection == ANTHROPIC_WIRE_CONTENT and capture.get('provider_schema_sha256') != hashlib.sha256(
            lc.canonical(anthropic_grammar(schema))).hexdigest():
        reject('projection-mismatch', 'The captured Messages grammar differs from the issued worker projection.')
    validator = Draft7Validator if projection == CLAUDE_SCOPED_CONTENT else Draft202012Validator
    if not validator(schema).is_valid(value):
        reject('worker-content-schema', 'The provider response does not match the issued worker content schema.')
    work = normalize_codex_return(value, canonical)['work']
    if 'blocked_reason' in work:
        reject('owner-blocked', work['blocked_on'] + ': ' + work['blocked_reason'])

    result_id = 'worker-result:' + hashlib.sha256(lc.canonical([
        invocation['invocation_id'], member['assignment'], member['context'], key])).hexdigest()
    if role not in {'author', 'reviewer'}:
        result = {**work, 'member': key}
        if role == 'selection':
            result['kind'] = 'selection'
            if bind_selection and selection_receipt_required(canonical):
                # The native journal checks the complete preparation digest,
                # exact role set and every successful instruction read. A
                # repeated model copy of its prefix adds no further proof.
                preparation = capture.get('selection_preparation')
                receipt = preparation.get('receipt') if isinstance(preparation, dict) else None
                if not isinstance(receipt, str):
                    reject('selection-receipt-missing', 'Prepare the complete set of specialties before returning the choice.')
                result['selection_receipt'] = receipt[:selection_receipt_length(canonical)]
        definition = canonical['properties']['results']['items']
        shapes = [definition] if definition.get('type') == 'object' else definition['anyOf']
        shape, = [arm for arm in shapes if arm['properties']['kind'].get('const') == result['kind']]
        if (projection in HOST_SELECTION_PROJECTIONS and result['kind'] == 'integrator'
                and shape['properties'].get('answers', {}).get('const') == ASSIGNED_REVIEWED_ANSWERS):
            result['answers'] = ASSIGNED_REVIEWED_ANSWERS
        if 'logical_id' in shape['properties']:
            result['logical_id'] = result_id
        if 'criteria_source' in result:
            result['criteria_source']['logical_id'] = result_id + ':criteria'
        for index, finding in enumerate(result.get('findings', ())):
            if 'criterion_id' in finding:
                finding['logical_id'] = result_id + ':finding:' + str(index)
        _bind_content_materials(result, view)
        return {'format': STRUCTURED_OUTPUT, 'results': [result]}
    result = {**work, 'member': key, 'kind': role, 'logical_id': result_id}
    if role == 'author':
        for field in ('evidence', 'limitations'):
            if result[field] is None:
                result[field] = []
    else:
        for field in ('findings', 'conditions'):
            if result[field] is None:
                result[field] = []
        result['findings'] = [
            {**finding, 'logical_id': result_id + ':finding:' + str(index),
             'evidence': [] if finding['evidence'] is None else finding['evidence'],
             'limitations': [] if finding['limitations'] is None else finding['limitations']}
            if 'criterion_id' in finding else finding
            for index, finding in enumerate(result['findings'])
        ]
    _bind_content_materials(result, view)
    return {'format': STRUCTURED_OUTPUT, 'results': [result]}


def _worker_content_view(session, view, role, provider):
    from governed_structured_output import (ANTHROPIC_WIRE_CONTENT, CLAUDE_SCOPED_CONTENT,
        CODEX_SCOPED_CONTENT, HOST_SELECTION_PROJECTIONS, OPENAI_SCOPED_CONTENT, OPENAI_WORKER_CONTENT,
        WORKER_CONTENT, worker_content_schema)
    member, = view['members']
    worker_projection = {'claude': CLAUDE_SCOPED_CONTENT,
                         'openai-api': OPENAI_SCOPED_CONTENT if role not in {'author', 'reviewer'} else OPENAI_WORKER_CONTENT,
                         'anthropic-api': ANTHROPIC_WIRE_CONTENT,
                         'codex': WORKER_CONTENT if role in {'author', 'reviewer'} else CODEX_SCOPED_CONTENT}[provider]
    if role not in {'author', 'reviewer'}:
        member['mandatory'] = [rule.replace(' and the actual role semantic contract', '') for rule in member['mandatory']
                               if 'Return the actual semantic envelope' not in rule]
        view['return'] = {'worker_projection': worker_projection,
            'rule': 'Return one work object matching the exact issued output schema. '
                    'For work, choose an allowed kind for the actual professional outcome. '
                    'The host supplies the member, logical identifiers and canonical envelope. '
                    'Do not invent missing work, evidence or authority.'
                    + (' Prepare the complete selected specialty set and return the actual choice; '
                       'the host binds the observed selection receipt.' if worker_projection in HOST_SELECTION_PROJECTIONS and role == 'selection' else '')
                    + (' Include your concise conclusion and the actual material under review.' if role == 'integrator' else '')
                    + (' If only the selected integration review is missing, return information_required and one '
                       'finding marked missing_evidence: integration_review. Other findings remain unmarked.'
                       if role == 'receiver' else '')}
        return
    example = ({'materials': [{'text': 'Your professional answer.'}], 'display_summary': 'Your conclusion.',
                'evidence': None, 'limitations': None} if role == 'author' else
               {'verdict': 'supported', 'rationale': 'Your assessment of the assigned subject.',
                'findings': None, 'conditions': None})
    wire_example = {'work': example}
    schema = worker_content_schema(_output_schema(session, view), role)
    Draft202012Validator(schema).validate(wire_example)
    blocker_example = {'work': {'blocked_on': 'missing_input', 'blocked_reason': 'Identify the missing source.'}}
    Draft202012Validator(schema).validate(blocker_example)
    member['mandatory'] = [
        'Read the selected professional instructions. Use the issued worker content schema for your return.'
        if 'role semantic contract before work' in rule else rule
        for rule in member['mandatory']
        if 'return_format_blocked' not in rule and 'Return the actual semantic envelope' not in rule
        and not ('work_essentials' in member['resources'] and 'role semantic contract before work' in rule)
    ]
    view['return'] = {
        'worker_projection': worker_projection, 'example': wire_example, 'blocker_example': blocker_example,
        'rule': 'Return one work object containing your actual professional content. '
                'The example illustrates shape only. Never copy its answer or verdict. '
                'Use null for an empty collection. The host supplies the member, role, logical identifiers '
                'and canonical envelope. Follow the provider output schema. The member_semantic_contract '
                'resource is used by the host; reading it is unnecessary. '
                'For a genuine professional inability to proceed, state blocked_on and blocked_reason.',
    }


def _essential_work(store, packet, assignment, resources, instructions, mandate, material_index,
                    workforce, workforce_body, constraints, inputs, run):
    """Build bounded progressive work context from existing entitled resources.

    All included text is exact. Large or non-text material remains available
    through its original descriptor. The source manifest and underlying
    broker permissions are unchanged.
    """
    limit = min(48_000, run.packet_limit // 2)
    body = {'mandate': mandate, 'assignment_criteria': assignment['criteria'],
            'inherited': assignment['inherited'],
            'profile_constraints': constraints, 'workforce': workforce,
            'professional_references': {key: workforce_body[key] for key in
                ('selected_specialties', 'deferred_reference_rule', 'deferred_references', 'knowledge_lookup')
                if key in workforce_body},
            'discovery': inputs, 'records': [], 'material': [],
            'selected_instructions': [{'slug': slug, **descriptor} for slug, descriptor in instructions.items()],
            'assessment_basis': packet.get('assessment_basis')}
    remaining = limit - len(lc.canonical(body))
    if remaining < 0:
        return None

    def inline(descriptor, available):
        resource = resources[descriptor['handle']]
        if resource['byte_length'] > available:
            return descriptor
        raw = store._blob(resource['blob_id'])
        try:
            exact = raw.decode('utf-8')
        except UnicodeDecodeError:
            return descriptor
        candidate = {**descriptor, 'text': exact}
        if len(lc.canonical(candidate)) - len(lc.canonical(descriptor)) > available:
            return descriptor
        return candidate

    for key in ('mandate', 'profile_constraints'):
        descriptor = body[key]
        if descriptor:
            body[key] = inline(descriptor, remaining)
            remaining -= len(lc.canonical(body[key])) - len(lc.canonical(descriptor))
    for row in packet['manifest']:
        record = row['record']
        if row['ref'] == assignment['routing']['policy']:
            continue
        fields = {key: record[key] for key in ('criteria', 'inherited', 'display_summary',
                  'limitations', 'evidence', 'material') if key in record}
        if fields:
            item = {'ref': row['ref'], 'use_scope': row['use_scope'],
                    'handle': row['handle'], **fields}
            cost = len(lc.canonical(item)) + 1
            if cost <= remaining:
                body['records'].append(item)
                remaining -= cost
    for item in material_index:
        original_cost = len(lc.canonical(item)) + 1
        if original_cost > remaining:
            return None
        entry = {**item, 'resource': inline(item['resource'], remaining - original_cost)}
        remaining -= len(lc.canonical(entry)) + 1
        body['material'].append(entry)
    if len(lc.canonical(body)) > limit:
        return None
    return body
STRUCTURED_ERROR = 'Structured output rejected: '


def selection_role_choices(execution):
    """Resolve the enrolled professional role IDs from the pinned execution.

    A workflow-scoped execution supplies the mandate's eligible subset.
    """
    enrolled = execution['snapshot']['descriptor']['instruction_blobs']
    scoped = execution.get('workflow_selection')
    return scoped['eligible'] if scoped is not None else enrolled


def selection_receipt(invocation, member, assignment, request_id, roles):
    """Bind the invocation, member, assignment, request_id and exact roles."""
    return lc._hash({'invocation': invocation, 'member': member, 'assignment': assignment,
                     'request_id': request_id, 'roles': sorted(roles)})


def selection_receipt_required(schema):
    """Recognize the proof field in a selection schema pinned before dispatch."""
    fields = schema.get('properties', {}).get('results', {}).get('items', {})
    return 'selection_receipt' in fields.get('required', ())



def selection_receipt_length(schema):
    """Return the confirmation length declared by a pinned selection envelope.

    Args:
        schema: Exact canonical output schema for one native member.
    Returns:
        The declared model-facing length, or None without a receipt contract.
    """
    fields = schema.get('properties', {}).get('results', {}).get('items', {})
    if 'selection_receipt' not in fields.get('required', ()):
        return None
    return fields['properties']['selection_receipt']['minLength']


def validate_selection_receipt(state, context, details, member, value, preparation, live, *, length=64):
    """Require confirmation of an eligible choice delivered by the current Codex broker.

    Args:
        state: Store projection verifying exact broker reads.
        context: Issued member context and assignment reference.
        details: Durable run details, including broker acknowledgements.
        member: Opaque issued member key.
        value: Actual attributed semantic return.
        preparation: Exact terminal carrier observation of the broker preparation.
        live: Whether verification may use live Store reads.
        length: Confirmation length from the exact pinned canonical schema.
    Raises:
        ValueError: An attributed selection lacks its matching successful preparation.
    """
    result = next((item for item in (value or {}).get('results', []) if item['member'] == member), None)
    if result is None or result.get('kind') != 'selection':
        return  # The pinned schema reports attribution and semantic role errors.
    roles = result.get('specialties')
    if not isinstance(roles, list) or not roles or any(not isinstance(role, str) for role in roles):
        return  # The pinned schema reports malformed specialties.

    def reject(path, rule, message):
        raise ValueError(STRUCTURED_ERROR + lc.canonical({
            'path': '/results/0/' + path, 'rule': rule, 'allowed': [], 'diagnostic': message}).decode())

    execution = state._context_execution(context, live)
    choices = set(selection_role_choices(execution))
    for index, role in enumerate(roles):
        if role not in choices:
            reject(f'specialties/{index}', 'selection-role-ineligible',
                   'Choose an eligible professional role slug from the pinned catalogue. '
                   'Infrastructure agent identifiers cannot be used as role slugs.')
    if 'selection_receipt' not in result:
        reject('selection_receipt', 'selection-receipt-missing',
               'Call prepare_selection for all intended specialties and confirm its receipt.')
    if (not isinstance(preparation, dict) or set(preparation) != {'request_id', 'roles', 'receipt'}
            or not isinstance(preparation['roles'], list)
            or not isinstance(preparation['request_id'], str)
            or not all(isinstance(role, str) for role in preparation['roles'])):
        reject('selection_receipt', 'selection-receipt-invalid',
               'Only a receipt from a successful preparation in this exact turn is accepted.')
    prepared_roles = preparation['roles']
    expected = selection_receipt(details['invocation_id'], member, context['assignment'],
                                 preparation['request_id'], prepared_roles)
    if result['selection_receipt'] != expected[:length] or preparation['receipt'] != expected:
        reject('selection_receipt', 'selection-receipt-invalid',
               'Confirm the receipt for the exact current invocation and member.')
    if sorted(roles) != sorted(prepared_roles):
        reject('specialties', 'selection-receipt-mismatch',
               'Prepare the revised complete set of specialties before confirming it.')
    # Preparation records reuse the ordinary broker's immutable request and acknowledgement.
    for index, role in enumerate(prepared_roles):
        identifier = f"{preparation['request_id']}:{index}"
        entry = details.get('broker_requests', {}).get(identifier, {})
        if entry.get('status') == 'ack' and entry['operation'] == 'read':
            request, _ = state._broker_request(entry['request_blob_id'], live)
            if request['handle'] == 'instruction:' + role:
                response = lc.loads(state._validation_bytes(entry['result_blob_id'], live))
                if response['ok'] is True:
                    continue
        reject('selection_receipt', 'selection-read-unverified',
               'Every specialty requires its exact successful instruction read in this preparation.')


def validate_member_output(value, member, schema, *, codex_projection=False):
    """Reject invalid attributed output with a stable field diagnostic.

    Args:
        value: Parsed physical envelope, or None for invalid attribution.
        member: The exact issued member key to validate independently.
        schema: The prepared schema for that member.
        codex_projection: Check the strict provider shape and decode its JSON
            materials before validating the pinned canonical member schema.
    Returns:
        The validated semantic envelope, with only provider transport encoding decoded.
    Raises:
        ValueError: The result violates its prepared schema.
    """
    if value is None:
        raise ValueError(STRUCTURED_ERROR + lc.canonical({
            'path': '/', 'rule': 'attribution', 'allowed': []}).decode())
    if codex_projection:
        from governed_structured_output import normalize_codex_return, project_codex_schema
        validate_member_output(value, member, project_codex_schema(schema))
        try:
            value = normalize_codex_return(value, schema)
        except ValueError as error:
            raise ValueError(STRUCTURED_ERROR + lc.canonical({
                'path': getattr(error, 'path', '/'), 'rule': 'json-text',
                'allowed': ['A string containing one valid JSON value without duplicate keys'],
                'diagnostic': str(error)}).decode()) from None
    subset = {**value, 'results': [item for item in value['results'] if item['member'] == member]}

    def leaves(error):
        if not error.context:
            yield error
        for child in error.context:
            yield from leaves(child)

    errors = [leaf for error in Draft202012Validator(schema).iter_errors(subset) for leaf in leaves(error)]
    if not errors:
        return value
    error = max(errors, key=lambda item: (len(item.absolute_path), item.validator == 'enum',
                                          len(set(item.schema.get('properties', ())) & set(item.instance))
                                          if isinstance(item.schema, dict) and isinstance(item.instance, dict) else 0,
                                          item.validator == 'required',
                                          tuple(str(part) for part in item.absolute_path),
                                          str(item.validator)))
    path = '/' + '/'.join(str(part).replace('~', '~0').replace('/', '~1')
                          for part in error.absolute_path)
    if error.validator == 'required':
        missing = sorted(set(error.validator_value) - set(error.instance))
        path = path.rstrip('/') + '/' + missing[0].replace('~', '~0').replace('/', '~1')
    permitted = (error.validator_value if error.validator == 'enum' else
                 [error.validator_value] if error.validator in {'const', 'type'} else [])
    if error.validator == 'additionalProperties' and not error.schema.get('patternProperties'):
        permitted = sorted(error.schema.get('properties', {}))
        unexpected = sorted(set(error.instance) - set(permitted))
        if unexpected:
            path = path.rstrip('/') + '/' + unexpected[0].replace('~', '~0').replace('/', '~1')
    raise ValueError(STRUCTURED_ERROR + lc.canonical({
        'path': path, 'rule': error.validator, 'allowed': permitted}).decode())


def _delivery_resources(session, run, assignment, profile, response_contract, operators,
                        tools, operations, *, state=None, worker_content=False, content_return=False):
    """Snapshot exact navigable delivery resources without enlarging domain rights."""
    store, packet = session.store, run.packet
    snapshot = run.execution['snapshot']
    owner = assignment['owner']
    dedicated_sabsa = snapshot['models'].get(routing.SABSA_PROFILE_KEY) in routing.SABSA_PROFILES
    authoring_contract = snapshot.get('authoring_contract')
    resources = {}
    def add(label, value, sources=(), procedure=False):
        raw = value if isinstance(value, bytes) else lc.canonical(value)
        identifier = store.put_blob(raw)
        handle = 'resource:' + identifier
        item = {'handle': handle, 'blob_id': identifier, 'label': label,
            'kind': 'procedure' if procedure else 'data', 'source_handles': list(sources),
            'runtime': 'jai.governed-native' if procedure else None,
            'path': str(store.material / identifier), 'byte_length': len(raw)}
        prior = resources.get(handle)
        if prior is None:
            resources[handle] = item
        elif prior['kind'] != item['kind'] or prior['source_handles'] != item['source_handles']:
            # Identical presentation bytes can originate from several entitled
            # records; the manifest retains every actual provenance source.
            prior['source_handles'] = sorted(set(prior['source_handles']) | set(item['source_handles']))
            if prior['kind'] != item['kind']:
                raise ValueError('Presentation resource has conflicting procedural/domain provenance')
        return {'handle': handle, 'path': item['path'], 'byte_length': len(raw)}

    selection = packet['execution']['phase'] == 'selection'
    specialties = set(packet['execution'].get('specialties', []))
    scoped = packet['execution'].get('workflow_selection')
    visible = (None if scoped is None else set(scoped['eligible'])) if selection else specialties
    instructions, categories = {}, {}
    projected = {item['slug']: item for item in packet['execution']['instructions']}
    for row in run.execution['snapshot']['catalogue']['roles']:
        slug = row['slug']
        if visible is not None and slug not in visible:
            continue
        detail = run.execution['snapshot']['instructions'][slug] if selection else projected[slug]
        instructions[slug] = add('Exact professional instruction: ' + slug,
            detail['text'].encode('utf-8'), ['instruction:' + slug])
        if selection:
            detail = add('Complete catalogue record: ' + slug, row, ['catalogue'])
            entry = {key: copy.deepcopy(row[key]) for key in
                     ('slug', 'name', 'aliases', 'tool_tier', 'operator_agent')}
            entry.update(details=detail, instruction_handle='instruction:' + slug, instruction=instructions[slug])
            categories.setdefault(row['category'], []).append(entry)
    catalogue = None
    if selection:
        navigation = []
        for category, rows in categories.items():
            pages = [add(category + ' page ' + str(index // 6 + 1),
                         {'category': category, 'roles': rows[index:index + 6]}, ['catalogue'])
                     for index in range(0, len(rows), 6)]
            category_ref = add(category, {'category': category, 'count': len(rows), 'pages': pages}, ['catalogue'])
            navigation.append({'category': category, 'count': len(rows), **category_ref})
        label = 'Complete catalogue navigation' if visible is None else 'Eligible catalogue navigation'
        catalogue = add(label, {
            'count': len(instructions), 'categories': navigation,
            'meaning': 'Discovery navigation. Read candidate professional instructions before selection.'}, ['catalogue'])
        catalogue['description'] = (
            'Role catalogue. Read the relevant category and role page, then the candidate instruction. '
            'Copy the exact slug from that role entry.')
    record_index, machine_index, business_material = [], [], set()
    for item in packet['manifest']:
        parts = {key: add(item['ref']['logical_id'] + ' /' + key, value, [item['handle']])
                 for key, value in item['record'].items()}
        parts_ref = add(item['ref']['logical_id'] + ' parts', parts, [item['handle']])
        entry = {'handle': item['handle'], 'ref': item['ref'],
            'use_scope': item['use_scope'], 'parts': parts_ref,
            **({'source_role': item['record']['source_role']} if 'source_role' in item['record'] else {})}
        record = item['record']
        business = (('source_role' in record and item['ref'] != assignment['routing']['policy'])
                    or 'product_kind' in record or 'assessment_kind' in record)
        (record_index if business else machine_index).append(entry)
        if business:
            business_material.update(record.get('material', []))
    actual_sources = [item['handle'] for item in packet['manifest']]
    optional_machine = add('Optional exact machine records', {'records': machine_index}, actual_sources)
    material_index = [{**item, 'resource': add('Exact entitled material: ' + item['handle'],
                       store._blob(item['blob_id']), [item['handle']])}
                      for item in packet['attachments'] if item['blob_id'] in business_material]
    def with_material_files(value):
        if isinstance(value, list):
            return [with_material_files(item) for item in value]
        if not isinstance(value, dict):
            return value
        result = {key: with_material_files(child) for key, child in value.items()}
        if value.get('status') == 'available' and 'blob_id' in value:
            result['resource'] = add('Exact entitled returned material', store._blob(value['blob_id']), actual_sources)
        return result
    task = assignment.get('procedure_task')
    mandate = None
    parent_scope = None
    if task is not None:
        owner_record = next((item for item in packet['manifest'] if item['ref'] == task['procedure']), None)
        if owner_record is None:
            raise ValueError('Actual owner task requires its exact entitled procedure record')
        try:
            text = owner_record['record']['message']['payload']['specification']
            for part in task['path'].lstrip('/').split('/'):
                text = text[part.replace('~1', '/').replace('~0', '~')]
        except (KeyError, TypeError):
            raise ValueError('Actual owner task does not resolve in its exact entitled procedure') from None
        if not isinstance(text, str) or not text.strip():
            raise ValueError('Actual owner task must resolve to nonempty authored text')
        mandate = add('Exact owner-authored local task', text.encode('utf-8'), [owner_record['handle']])
    if (dedicated_sabsa and owner['work_kind'] == 'question' and assignment['responsibility'] == 'setter'
            and not assignment.get('handling')):
        parent_scope = mandate
        coordinate = f"L{owner['layer']}.{owner['question']}"
        cell = json.loads(authoring_contract['cells'][coordinate])['cell']
        policy_handle = next(item['handle'] for item in packet['manifest']
                             if item['ref'] == assignment['routing']['policy'])
        mandate = add('Exact normative SABSA assignment: ' + coordinate,
                      cell['assignment'].encode('utf-8'), [policy_handle])
    basis = packet.get('repair_basis')
    feedback = packet.get('historical_feedback', [])
    if basis:
        feedback = [{**revision, 'findings': [{'ref': item['ref']} for item in revision['findings']]}
                    for revision in feedback]
    reviewed_answers = []
    if not selection and assignment['responsibility'] in {'integrator', 'integration_reviewer'}:
        answer_ids = {ref['version_id'] for binding in assignment['inputs']
                      if binding['slot_id'] == 'reviewed_answers' for ref in binding['refs']}
        material_by_id = {item['blob_id']: item['resource'] for item in material_index}
        for item in packet['manifest']:
            record = item['record']
            if item['ref']['version_id'] in answer_ids and record.get('product_kind') == 'answer':
                reviewed_answers.append({'ref': item['ref'], 'question': record['owner']['question'],
                    'material': [material_by_id[identifier] for identifier in record['material']
                                 if identifier in material_by_id]})
    inputs = add('Exact delivered inputs and parts', {
        'records': record_index, 'material': material_index, 'mandate': mandate,
        **({'parent_scope': parent_scope} if parent_scope is not None else {}),
        **({'reviewed_answers': reviewed_answers} if reviewed_answers else {}),
        'owned_returns': [add('Actual owned return ' + str(index), with_material_files(value), actual_sources)
                          for index, value in enumerate(packet.get('owned_returns', []))],
        'current_slots': [add('Actual current slot ' + str(index), value, actual_sources)
                          for index, value in enumerate(packet.get('current_slots', []))],
        'historical_feedback': add('Historical feedback', feedback, actual_sources),
        'handling': add('Actual handling basis', with_material_files(packet.get('handling')), actual_sources),
        'assessment_basis': add('Exact assessment subject and closure', packet.get('assessment_basis'), actual_sources),
        'rule': 'All already-entitled neighboring parts are available across question labels. '
                'The local producer chooses its dependencies; navigation grants no additional read rights.'}, actual_sources)
    repair = None
    if basis:
        def historical_part(item):
            record = item['record']
            return {'ref': item['ref'], 'historical': True,
                    'material': with_material_files(item['material']),
                    **{key: record[key] for key in ('related', 'display_summary', 'limitations')
                       if key in record}}

        def current_part(reference):
            entry = next(item for item in [*record_index, *machine_index]
                         if item['ref'] == reference)
            record = next(item['record'] for item in packet['manifest']
                          if item['handle'] == entry['handle'])
            return {**entry, 'material': [item for item in material_index
                                          if item['blob_id'] in record.get('material', [])]}

        assessment = packet.get('assessment_basis')
        repair = add('Exact scoped repair context', {
            'mandate': mandate, 'criteria': current_part(assignment['criteria']),
            'assessment_basis': assessment,
            **({'reviewed_answers': reviewed_answers} if reviewed_answers else {}),
            **({'current_subject': current_part(assessment['subject'])} if assessment else {}),
            'historical_candidates': [historical_part(item) for item in basis['candidates']],
            'historical_reviews': basis['reviews'],
            'historical_findings': [historical_part(item) for item in basis['findings']],
            'discovery': inputs,
            'rule': 'Start with the current task, criteria, and located findings. Compare the current criteria '
                    'reference with each historical review’s criteria. Use the exact predecessor material '
                    'to identify changes and affected criteria, including dependencies between criteria. '
                    'As author or integrator, address each prior finding and condition together or explain '
                    'why it remains open or no longer applies. In the returned material, briefly identify '
                    'the locations changed and the affected criteria; preserve unaffected content. '
                    'As reviewer, independently confirm that change scope against the exact replacement. '
                    'Check the prior findings and conditions, the affected criteria, and any new or changed '
                    'criteria. If the scope cannot be established, assess the whole replacement. Base the '
                    'verdict on all current criteria and account for any unaffected criteria in the rationale. '
                    'The discovery index retains all other entitled inputs on demand. Historical evidence does not '
                    'qualify the replacement or substitute for independent review.'}, actual_sources)
    scoped_profile = {'obligations': copy.deepcopy(response_contract['profile_obligations'])}
    constraints = add('Applicable profile constraints', scoped_profile,
        [item['handle'] for item in packet['manifest'] if item['ref'] == assignment['profile']])
    semantic = lc.loads((wire.PACKAGE / 'semantic-return.schema.json').read_bytes())
    decisions = lc.loads((wire.PACKAGE / 'decision.schema.json').read_bytes())
    common = lc.loads((wire.PACKAGE / 'common.schema.json').read_bytes())
    documents = {'semantic-return.schema.json': semantic,
                 'decision.schema.json': decisions, 'common.schema.json': common}
    kind = response_contract['semantic_kind']
    aliases = {}
    if kind != 'selection':
        aliases = {'assignment': packet['assignment'], 'context': packet['context'],
                   'profile': assignment['profile'], 'criteria': assignment['criteria'],
                   **({'subject': packet['assessment_basis']['subject']} if packet.get('assessment_basis') else {}),
                   **{item['handle']: item['ref'] for item in packet['manifest']}}
    if kind in {'reviewer', 'integration_reviewer', 'receiver'}:
        if kind != 'receiver':
            semantic['$defs']['finding']['properties'].pop('missing_evidence')
        _assessment_schema(documents, assignment, packet)
    definition = copy.deepcopy(semantic['$defs'][kind])
    member_identity = {'const': packet['member_key']}
    definition['properties']['member'] = member_identity
    bound_answers = kind == 'integrator' and assigned_reviewed_answers(assignment) is not None
    if bound_answers:
        definition['properties']['answers'] = {
            'const': ASSIGNED_REVIEWED_ANSWERS,
            'description': 'Use the exact reviewed answers assigned to this integration.',
        }
        relationships = copy.deepcopy(semantic['$defs']['relationships'])
        relationships['items']['properties']['slot_id'].update(
            pattern=r'^(?!answers$)',
            description='Name an additional relationship. JAI reserves answers for the assigned versions.',
        )
        definition['properties']['related'] = relationships
    if kind == 'selection':
        availability = packet['execution']['availability']
        if (getattr(session, '_worker_content_enabled', False)
                or run.execution['model']['execution']['provider'] in {'openai-api', 'anthropic-api'}):
            active = run.execution['model']['execution']['provider']
            choices = []
            for entry in availability:
                if entry['provider'] != active or not entry['supported']:
                    continue
                selector, mapping = model_router.resolve_snapshot(snapshot['models'], active, entry['workload_class'])
                if (entry['model_selector'] == selector and entry['reasoning_effort'] == mapping.get('reasoning_effort')
                        and selector != 'inherit' and (active != 'claude' or selector.startswith('claude-'))):
                    choices.append(entry)
            availability = choices
            if not availability:
                raise lc.ERROR('P_SCOPE', 'The scoped native carrier requires an explicitly configured eligible primary model')
        properties = definition['properties']
        properties.pop('previous', None)
        choices = properties['specialties']
        codex = (run.execution['model']['execution']['provider'] == 'codex'
                 or (run.execution['model']['execution']['provider'] in {'claude', 'openai-api', 'anthropic-api'}
                     and (getattr(session, '_worker_content_enabled', False)
                          or run.execution['model']['execution']['provider'] in {'openai-api', 'anthropic-api'})))
        if scoped is not None:
            choices['items'] = {'enum': sorted(instructions)} if instructions else False
            choices['maxItems'] = 1
        elif codex:
            # One definition keeps the exact catalogue shared across all model alternatives.
            semantic['$defs']['eligible_specialty'] = {'type': 'string', 'enum': sorted(instructions)}
            choices['items'] = {'$ref': '#/$defs/eligible_specialty'}
        else:
            choices['items']['description'] = 'Exact role slug from the member’s catalogue resource.'
        if codex:
            properties['selection_receipt'] = {
                'type': 'string', 'minLength': 16, 'maxLength': 16,
                'description': 'Copy the confirmation returned by prepare_selection for these exact roles.'}
            definition['required'].append('selection_receipt')
        model_fields = ('provider', 'workload_class', 'model_selector')
        definition['anyOf'] = [
            {'properties': {key: {'const': entry[key]} for key in model_fields}}
            for entry in availability if entry['supported']
        ]
    elif kind == 'setter':
        current = store.read() if state is None else state
        available = current.criteria_requirement_versions(assignment)
        eligible = sorted(alias for alias, ref in aliases.items() if ref['version_id'] in available)
        criterion_fields = definition['properties']['criteria']['items']['properties']
        requirement = criterion_fields['requirement']
        requirement['description'] = (
            'Choose an allowed alias for an inherited requirement or a reference supported by the assigned input basis. '
            'Use an exact reference only when it belongs to that basis.')
        if eligible:
            requirement['oneOf'][1]['properties']['alias'] = {'type': 'string', 'enum': eligible}
        else:
            requirement['oneOf'].pop()
        procedure_kind = 'question' if assignment['owner']['work_kind'] == 'question' else 'layer'
        procedure_schema = definition['properties']['procedure']
        procedure_schema['properties'].pop('previous', None)
        procedure_schema['properties']['kind'] = {'const': procedure_kind}
        procedure_schema['properties']['specification'] = {
            '$ref': 'decision.schema.json#/$defs/' + procedure_kind + '_procedure'}
        procedure_schema.pop('allOf', None)
    result_definition = definition
    scoped_question_setter = (kind == 'setter' and assignment['owner']['work_kind'] == 'question'
                              and assignment.get('procedure_task') and not assignment.get('handling'))
    if kind == 'setter':
        owner_schema = copy.deepcopy(semantic['$defs']['owner_action'])
        owner_schema['properties']['member'] = member_identity
        owner_actions = _owner_action_schemas(decisions)
        variants = [definition, owner_schema]
        if scoped_question_setter:
            variants.append({'type': 'object', 'properties': {
                'member': member_identity, 'kind': {'const': 'owner_blocked'},
                'reason': {'type': 'string', 'pattern': r'\S', 'maxLength': 4000}},
                'required': ['member', 'kind', 'reason'], 'additionalProperties': False})
        if (packet.get('handling') or {}).get('operational_relay') is not None:
            owner_actions = [action for action in owner_actions
                             if action['properties']['action']['const'] == 'resolve_escalation']
            relay = copy.deepcopy(semantic['$defs']['owner_relay'])
            relay['properties']['member'] = member_identity
            relay['properties']['kind']['description'] = (
                'Use only if this operational decision needs the next higher owner.')
            variants = [owner_schema, relay]
        owner_schema['properties']['decision'] = {'anyOf': _semantic_owner_refs(owner_actions)}
        result_definition = {'anyOf': variants}
    if kind != 'selection':
        format_blocked = {'type': 'object', 'properties': {
            'member': member_identity, 'kind': {'const': 'return_format_blocked'},
            'reason': {'type': 'string', 'pattern': r'\S', 'maxLength': 4000}},
            'required': ['member', 'kind', 'reason'], 'additionalProperties': False}
        result_definition = {'anyOf': [*result_definition.get('anyOf', [result_definition]), format_blocked]}
    envelope = {'type': 'object', 'properties': {'format': {'const': 'jai.semantic-return/1'},
        'results': {'type': 'array', 'minItems': 1, 'maxItems': 1, 'items': result_definition}},
        'required': ['format', 'results'], 'additionalProperties': False}
    declarations = add('Closed actual role semantic envelope', _project_schema(envelope, documents), procedure=True)
    procedure_body = {'purpose': response_contract['purpose'], 'mechanics': response_contract['mechanics'],
        'semantic_contract': declarations,
        'required_result_fields': definition['required'],
        'operators': [add('Canonical operator: ' + item['agent'], item['projection'].encode(), procedure=True)
                      for item in operators]}
    if worker_content or content_return:
        procedure_body['mechanics'] = ('Use only the issued worker content schema for your return. '
                                       'The host constructs and validates the canonical result.')
        del procedure_body['semantic_contract']
        del procedure_body['required_result_fields']
    result_contract = next((item for item in packet['manifest']
                            if item['ref']['logical_id'] == 'native-result-contract'), None)
    if result_contract is not None and kind != 'selection':
        requirement, specification = result_contract['record']['material']
        procedure_body['required_l6_result'] = {
            'identity': lc.loads(store._blob(requirement)),
            'compiled_specification': 'resource:' + specification,
            'rule': ('Plan and preserve the specified concrete semantic artifact across the layers. '
                     'L6 integration must return one real JSON material with this identity and substantive '
                     'semantic units. Use materials.json. The carrier binds the actual producer. '
                     'Its independent review must assess the actual artifact.'),
        }
    if kind != 'selection':
        procedure_body.update(aliases=aliases,
            rule='Aliases resolve only in declared reference fields. Free text and JSON material stay unchanged.')
        bounded_entry = any(item['ref']['logical_id'] == 'native-entry-question'
                            for item in packet['manifest'])
        result_review = (result_contract is not None and kind == 'integration_reviewer'
                         and assignment['owner']['layer'] == 6)
        if (bounded_entry and kind in {'author', 'reviewer'}) or result_review:
            procedure_body['context_manifest'] = {'context': packet['context'],
                                                  'manifest_hash': packet['manifest_hash']}
        if (bounded_entry and kind == 'reviewer') or result_review:
            import content_spec
            subject = packet['assessment_basis']['subject']
            record = next(item['record'] for item in packet['manifest'] if item['ref'] == subject)
            hashes = {}
            for identifier in record['material']:
                try:
                    model = json.loads(store._blob(identifier))
                    if isinstance(model, dict) and 'contract_id' in model and 'semantic_units' in model:
                        hashes[identifier] = content_spec.canonical_hash(model)
                except (ValueError, UnicodeError):
                    continue
            if hashes:
                procedure_body['reviewed_semantic_hashes'] = hashes
                if result_review:
                    procedure_body['result_review_rule'] = (
                        'Return the independent DCS review in a JSON material on a finding under an assigned criterion. '
                        'Use the exact reviewed semantic hash and the compiled specification and context hashes. '
                        'Include unit_reviews with unit_id, verdict, rationale and evidence, and findings for remaining gaps. '
                        + ('The host binds the reviewer context manifest and finding attestation. ' if content_return else
                           'Set context_manifest to this reviewer work manifest and attestation to its context and the finding logical_id. ')
                        + 'Only support the bundle if the actual submitted artifact satisfies the requirements.')
                current = store.read() if state is None else state
                provenance = current.provenance[subject['version_id']]
                producer_context = provenance.get('context')
                if producer_context is not None:
                    producer_run = current.resolve(producer_context, 'context')['run_id']
                    details = current.run_details.get(producer_run, {})
                    native = details.get('native')
                    if native and current.run_states[producer_run] == 'returned':
                        procedure_body['subject_producer'] = {
                            'logical_id': subject['logical_id'],
                            'context_manifest': {'context': producer_context,
                                                 'manifest_hash': native['manifest_hash']},
                        }
        if kind == 'setter':
            previous = packet.get('current_procedure')
            if previous is not None and current._procedure_criteria_need_repair(assignment, previous):
                procedure_body['criteria_repair'] = (
                    'The previous procedure contains criteria requirements outside the assigned input basis. '
                    'Return a replacement setter procedure using allowed requirement aliases for those criteria. '
                    'Preserve unaffected criteria and tasks and address the actual review findings.')
            procedure_body['exceptional_owner_action'] = add('Actual ordinary owner decisions', {
                'result_contract': _project_schema(owner_schema, documents),
                'ordinary_decisions': [_project_schema(body, documents, 'decision.schema.json') for body in owner_actions],
                'rule': 'Use only for an actual permitted owner decision. The same exact member may use kind owner_action; core authority checks remain decisive.'}, procedure=True)
    authoring_rule = None
    if authoring_contract is not None and owner['work_kind'] == 'question' and kind in {'setter', 'author', 'reviewer'}:
        coordinate = f"L{owner['layer']}.{owner['question']}"
        policy = next(item['handle'] for item in packet['manifest']
                      if item['ref'] == assignment['routing']['policy'])
        authoring_rule = {
            'setter': 'Derive the exact scoped criteria and author/reviewer tasks from this cell. '
                      'State the required artefacts and fields, authoritative input records and material gaps, '
                      'and the verification needed for each claim. Resolve applicability from the actual mandate.',
            'author': 'Use this cell and the scoped task to produce each applicable artefact with its required fields. '
                      'Trace statements to exact supplied sources. Explain applicable omissions and identify missing evidence.',
            'reviewer': 'Independently check the actual returned artefacts for the applicable fields, source trace, '
                        'justified dispositions and review criteria in this cell. Report exact failed fields or checks.',
        }[kind]
        if dedicated_sabsa and kind == 'setter':
            authoring_rule += (' The selected cell defines the assignment. If inputs.parent_scope is present, '
                               'use it only to contextualize the assignment within the actual project evidence.')
        procedure_body['authoring_contract'] = add(
            'Scoped authoring contract: ' + coordinate, authoring_contract['cells'][coordinate], [policy])
        if 'methodology' in authoring_contract:
            projection = json.loads(authoring_contract['cells'][coordinate])['cell']['framework']
            if projection['mode'] == 'direct':
                authoring_rule += {
                    'setter': ' Preserve the exact framework.criterion fields in one criterion. Use the actual '
                              'assigned requirement reference and include the mapped checks in your tasks.',
                    'author': ' Include one additional JSON material conforming to framework.schema. Link each '
                              'mapped concept to actual baseline artefacts, typed records and exact evidence. '
                              'For L6.why also follow framework.report_rule and framework.report_schema.',
                    'reviewer': ' Independently verify the scoped framework criterion, actual materials and '
                                'the host assessment. Explain deficiencies and unsupported source claims.',
                }[kind]
                if kind == 'reviewer':
                    current = store.read() if state is None else state
                    subject = packet['assessment_basis']['subject']['version_id']
                    assessment = current._baseline_deliveries[subject]['framework']
                    procedure_body['framework_assessment'] = add(
                        'Exact framework checks for the reviewed answer', assessment, actual_sources)
                if projection.get('upstream_targets'):
                    import governed_sabsa_baseline
                    current = store.read() if state is None else state
                    prior = governed_sabsa_baseline._upstream_risks(
                        current, packet['context'], assignment['use_scope'], True)
                    registers = {version: [{'artefact': entry['artefact'], 'refs': entry['refs']}
                                           for entry in answer['framework'].get('contributions', {}).values()
                                           if entry['status'] == 'supported' and 'RO' in entry['refs']]
                                 for version, answer in prior.items()}
                    procedure_body['framework_upstream'] = add(
                        'Current inherited contextual risk register references', registers, actual_sources)
                    authoring_rule += ' Read framework_upstream for exact inherited register identities.'
            elif projection['mode'] == 'dependent':
                authoring_rule += ' Consider the linked framework contributions when present in the entitled inputs.'
        if routing.SABSA_BASELINE_KEY in snapshot['models']:
            current_state = store.read() if state is None else state
            request_id = current_state.sources[('default', 'request')]['version_id']
            scope_body = {'request_version_id': request_id,
                          'explicit_scope': snapshot['models'].get(routing.SABSA_SCOPE_KEY)}
            procedure_body['baseline_scope'] = add('Exact shared SABSA scope basis', scope_body, [policy])
            authoring_rule += {
                'setter': ' Apply the built-in baseline throughout the actual agreed scope. '
                          'Identify explicit project requirements, the assessed subjects, stage and intended use. '
                          'Preserve obligations and record uncertainty without making up facts.',
                'author': ' Include one JSON material conforming to the baseline delivery envelope in the cell resource. '
                          'Use exact delivered version or blob identities for sources. Assess every relevant artefact type, '
                          'represent useful partial results and explicitly describe material gaps.',
                'reviewer': ' Assess the exact structured baseline envelope and its supporting content independently. '
                            'Challenge unsupported exclusions, implied completeness, omitted identifiable subjects, '
                            'unjustified proposals, evidence and fitness for the requested stage.',
            }[kind]
            authoring_rule += (' Read baseline_scope in the procedure. Include request_version_id in scope_source_refs. '
                               'When an explicit scope is enrolled, use its exact scope, purpose, stage, identified '
                               'subjects, mandatory artefact types and exact contracted minimum_delivery for this coordinate. '
                               'Without an explicitly enrolled partial minimum, mandatory delivery defaults to complete. Otherwise preserve the '
                               'same agreed or provisional scope and intended use across cells and handoffs. '
                               'Request clarification if an ambiguity is material. For observed claims use actual '
                               'entitled observation products or explicitly enrolled external observation inputs.')
    row_policy = snapshot['models'].get('sabsa_row_policy')
    if kind == 'setter' and assignment['owner']['work_kind'] != 'question':
        row_mode = 'llm-assisted' if row_policy is None else lc._row_mode(row_policy, assignment['owner']['layer'])
        procedure_body['row_ordering'] = {
            'mode': row_mode,
            'rule': ('Supply a complete question_dependencies map. Add task-specific hard prerequisites '
                     'without converting trace or feedback links into execution blockers.'
                     if row_mode == 'llm-assisted'
                     else 'Omit question_dependencies. JAI derives execution prerequisites from the enrolled rules.'),
        }
        if dedicated_sabsa:
            procedure_body['row_ordering']['rule'] += (
                ' For question_tasks, supply concise project scope for each fixed SABSA cell. '
                'The enrolled cell contract supplies each normative assignment.')
        if row_mode == 'llm-assisted' and authoring_contract is not None:
            summaries = {question: authoring_contract['summaries'][coordinate]
                         for question in QUESTIONS
                         if (coordinate := f"L{owner['layer']}.{question}") in authoring_contract['summaries']}
            if summaries:
                procedure_body['row_ordering']['authoring_summaries'] = summaries
                procedure_body['row_ordering']['rule'] += (
                    ' Consult these summaries with the exact project inputs. A candidate route or typical source'
                    ' is insufficient by itself to establish a hard execution prerequisite.')
    procedure = add('Actual local responsibility and semantic return', procedure_body, procedure=True)
    workforce_body = {'phase': packet['execution']['phase']}
    if kind == 'selection':
        workforce_body.update(availability=availability,
            execution_preference=packet['execution'].get('execution_preference'),
            rule='Choose your actual profession using exact catalogue row.slug values, not name/display labels. '
                'Choose the model from the actual matching active-provider/workload availability entry. '
                'Assess the mandate locally and state the reason for your class/model choice; no automatic difficulty score is supplied. '
                'Profile preferences never waive professional independence requirements, including any domain-specific different-model obligation.')
        workflow_selection = packet['execution'].get('workflow_selection')
        if workflow_selection is not None:
            workforce_body['workflow_role_eligibility'] = {
                'choices': workflow_selection['eligible'],
                'blocker': workflow_selection['binding'].get('blocker'),
                'rule': 'Choose one exact eligible slug for this workflow assignment.',
            }
    else:
        workforce_body.update(selected_specialties=packet['execution']['specialties'],
            selected_instructions=[{'slug': slug, **instructions[slug]} for slug in packet['execution']['specialties']])
        workflow = run.execution.get('workflow_selection', {}).get('binding', {})
        required = workflow.get('contract', {})
        if 'contracts' in required:
            workforce_body['required_workflow_outputs'] = {
                'contract_set': required,
                'context_manifest': {'context': packet['context'], 'manifest_hash': packet['manifest_hash']},
                'rule': 'Return every pinned contract as a separate JSON material in the same author result. '
                        + ('The host supplies the exact producer context manifest and attestation. ' if content_return else
                           'For each material copy this context manifest into producer.context_manifest. '
                           'Set producer.attestation to an object with this context, the author result logical_id, '
                           'and the exact contract_id of the material. ') + 'Preserve authoritative contract order.',
            }
        if packet['execution'].get('deferred_references'):
            workforce_body['deferred_reference_rule'] = (
                'When the selected instructions call for a named section, request its exact handle with read(handle).')
            workforce_body['deferred_references'] = [
                {'handle': handle, 'path': handle.split(':', 2)[2]}
                for handle in packet['execution']['deferred_references']]
        if packet['execution'].get('knowledge_lookup'):
            workforce_body['knowledge_lookup'] = {
                'handle': packet['execution']['knowledge_lookup'],
                'rule': 'If additional knowledge is relevant, use read(handle) to find eligible references.',
            }
    scoped_work = (not selection and
                   run.execution['snapshot']['descriptor']['protocol'] == routing.CONTEXT_PROTOCOL)
    workforce_sources = ['catalogue'] if selection else ['instruction:' + slug for slug in sorted(specialties)]
    workforce = add('Exact staffing/model availability', workforce_body,
                    () if scoped_work else workforce_sources, procedure=scoped_work)
    selection_context = None
    if kind == 'selection' and getattr(session, 'single_member', False):
        # Keep inline staffing context bounded to one already-entitled text.
        # Leave large and multidocument inputs behind their exact handles.
        sources = [*actual_sources, 'catalogue']
        summary = {'workforce': workforce_body, 'purpose': response_contract['purpose'],
                   'mandate': response_contract['mandate'], 'inputs': inputs, 'procedure': procedure,
                   'material_text': []}
        inline = mandate
        if inline is None:
            request_blobs = {identifier for item in packet['manifest']
                             if item['ref']['logical_id'] == 'request'
                             for identifier in item['record'].get('material', [])}
            inline = next((item['resource'] for item in material_index
                           if item['blob_id'] in request_blobs), None)
        if inline is None and len(material_index) == 1:
            inline = material_index[0]['resource']
        if inline is not None and inline['byte_length'] <= 1024:
            resource = resources[inline['handle']]
            raw = store._blob(resource['blob_id'])
            try:
                text = raw.decode('utf-8', errors='strict')
            except UnicodeDecodeError:
                pass
            else:
                summary['material_text'].append({'handle': resource['handle'],
                    'label': resource['label'], 'text': text})
                sources.extend(resource['source_handles'])
        raw_context = json.dumps(summary, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
        selection_context = add('Selection essentials from exact entitled material', raw_context, sorted(set(sources)))

    work_essentials = None
    if worker_content:
        essential = _essential_work(store, packet, assignment, resources, instructions, mandate,
                                    material_index, workforce, workforce_body, constraints, inputs, run)
        if essential is not None:
            work_essentials = add('Assignment-specific professional inputs', essential,
                                  sorted(set(actual_sources + [item['handle'] for item in packet['attachments']
                                                               if item['blob_id'] in business_material])))

    material_binding = None
    if content_return and kind in {'author', 'reviewer', 'integration_reviewer'}:
        required_outputs = workforce_body.get('required_workflow_outputs', {})
        context_manifest = required_outputs.get('context_manifest') or procedure_body.get('context_manifest')
        contracts = [item['id'] for item in required_outputs.get('contract_set', {}).get('contracts', [])]
        reviewed = list(procedure_body.get('reviewed_semantic_hashes', {}).values())
        if context_manifest is not None and (contracts or reviewed):
            material_binding = {'context_manifest': context_manifest,
                                'contracts': contracts, 'reviewed_semantic_hashes': reviewed}
    manifest = {'context': packet['context'], 'manifest_hash': packet['manifest_hash'],
                'resources': list(resources.values())}
    manifest_blob = store.put_blob(lc.canonical(manifest))
    state = store.read()
    context = state.resolve(packet['context'], 'context')
    details = state.run_details[packet['run_id']]
    budget = session._budget(state, context, assignment, details)
    budget = {**budget, 'local_budget': {key: budget['local_budget'][key] for key in (
        'phase', 'state', 'iteration', 'reworks_used', 'max_reworks', 'remaining_ms', 'deadline_ms', 'stage')}}
    base = {'context': packet['context'], 'assignment': packet['assignment'],
        'canonical_manifest_hash': packet['manifest_hash'], 'owner': assignment['owner'],
        'responsibility': assignment['responsibility'], 'phase': packet['execution']['phase'],
        'assigned_actor': assignment['assigned_actor'],
        'active_provider': run.execution['model']['execution']['provider'],
        'context_policy': run.execution['snapshot']['models'].get('execution_profile', {}).get('context_policy', 'isolated-handoffs'),
        'operator_agents': [item['agent'] for item in operators],
        'purpose': response_contract['purpose'],
        **({'mandate': response_contract['mandate']} if packet['execution']['phase'] == 'selection' else {}),
        'bounds': {'limits': assignment['limits'], 'deadline_ms': assignment['deadline_ms'],
                   'expires_at_ms': context['expires_at_ms'], **budget,
                   'meaning': 'limits are original ceilings, not a fresh allowance; remaining_ms is shared-budget time as of preparation. Finish before effective_deadline_ms.'},
        'tool_ceiling': tools, 'governed_operations': operations,
        'mandatory': [*_COMMON_INSTRUCTIONS[:4],
            ('Start with work_essentials. It includes the exact local criteria, mandate, relevant material, '
             'profile constraints and selected instruction references. Read the selected professional '
             'instructions by their exact handles and any additional material necessary for the task. '
             'Consult inputs for further entitled evidence; the optional machine records are available '
             'when needed for a specific reference.' if work_essentials else
             'Start with the scoped repair context in inputs. Consult its discovery index only for '
             'specific additional evidence needed by the current criteria.' if repair else
             'Read the exact local mandate and only business material needed for the current responsibility. '
             'Request detailed material through its exact input or deferred reference handle. '
             'The optional_machine_index contains host controls, not required business reading.'),
            ('Read candidate professional instructions before choosing exact catalogue slugs.' if kind == 'selection'
                else 'Read the selected professional instructions and the actual role semantic contract before work.'),
            *(['Before returning a verdict, assess every applicable assigned criterion, including '
               'dependencies and required negative cases. Return all located gaps together, even '
               'if one is already sufficient to block the result. For each gap give the exact '
               'criterion, affected location or missing item, and what would demonstrate closure. '
               'State what could not be assessed and why.']
              if kind in {'reviewer', 'integration_reviewer'} else []),
            *(['Read each question contribution in inputs.reviewed_answers before integrating it. '
               + ('The host binds the exact assigned versions. ' if content_return else
                  'Return answers as "' + ASSIGNED_REVIEWED_ANSWERS + '". JAI binds the exact assigned versions. ')
               + 'Use related only for additional relationships.']
              if bound_answers else []),
            *(['Read the procedure resource for the exact current context_manifest. '
               'For semantic review, use its reviewed_semantic_hashes and subject_producer for the actual subject.']
              if procedure_body.get('context_manifest') and not work_essentials else []),
            *(['In a DCS review material, use PASS for each independently supported required unit, including '
               'well-evidenced inapplicability. Keep actual unclosed units unresolved and explain the evidence needed.']
              if procedure_body.get('reviewed_semantic_hashes') else []),
            *(['Follow procedure.result_review_rule for the DCS review of the final result.']
              if procedure_body.get('result_review_rule') else []),
            *(['Read procedure.required_l6_result and carry its artifact obligation into this work. '
               'A narrative about a future artifact does not satisfy the L6 requirement.']
              if procedure_body.get('required_l6_result') else []),
            *(['If current governing inputs conflict and you cannot configure this question, return '
               'owner_blocked with the conflict and the decision the owner needs to make. Keep the '
               'mandate and its exact inputs in place. Use terminate only for a definitive decision '
               'to end actual owned work.']
              if scoped_question_setter else []),
            *(['If the task is clear and the return format prevents delivery, use return_format_blocked '
               'and identify the unrepresentable field for technical repair.']
              if kind != 'selection' else []),
            *(['For a decision or actionable product, locate in the exact delivered material the decision or next '
               'action, its evidence, material conditions and the next responsible owner. Assess them against '
               'the frozen acceptance criteria. Record any material answer the receiver would have to infer '
               'as a finding at the affected location.']
              if kind == 'integration_reviewer' and assignment['owner']['layer'] == 6 else []),
            *(['In inputs.reviewed_answers, read the exact material for each question contribution '
               'before assessing the integrated bundle.']
              if kind == 'integration_reviewer' and reviewed_answers else []),
            *(['Read the exact selected integration review identified by assessment_basis.integration_review '
               'in the delivered inputs. Assess the offered handoff against its own receiving criteria.']
              if packet.get('assessment_basis', {}).get('integration_review') else []),
            *(['Read the scoped authoring_contract resource in the procedure before work. ' + authoring_rule
               + ' Use it to derive, document and check decisions without treating its candidate inputs '
                 'as project facts or hard dispatch prerequisites.'] if authoring_rule else []),
            *_COMMON_INSTRUCTIONS[4:]],
        'resources': {'procedure': procedure, 'member_semantic_contract': declarations,
                      'inputs': repair or inputs, 'constraints': constraints,
                      'workforce': workforce, 'optional_machine_index': optional_machine,
                      **({'catalogue': catalogue} if catalogue else {}),
                      **({'selection_context': selection_context} if selection_context else {}),
                      **({'work_essentials': work_essentials} if work_essentials else {})},
        **({'procedure_context': {key: procedure_body[key] for key in
             ('context_manifest', 'reviewed_semantic_hashes', 'subject_producer', 'operators')
             if key in procedure_body}} if work_essentials else {}),
        **({'material_binding': material_binding} if material_binding is not None else {}),
        'delivery_manifest': 'resource:' + manifest_blob}
    prompt_raw = lc.canonical(base)
    prompt_blob = store.put_blob(prompt_raw)
    return base, prompt_raw.decode('utf-8'), {
        'manifest_blob_id': manifest_blob, 'prompt_blob_id': prompt_blob}


def _compact_batch(view):
    """Intern exact presentation descriptors while preserving member-local bindings."""
    if len(view['members']) == 1:
        return
    descriptors = []
    indexes = {}
    for member in view['members']:
        bindings = {}
        for label, descriptor in member['resources'].items():
            identity = lc.canonical(descriptor)
            index = indexes.setdefault(identity, len(descriptors))
            if index == len(descriptors):
                descriptors.append(descriptor)
            bindings[label] = index
        member['resources'] = bindings
        member['mandatory'] = [rule for rule in member['mandatory'] if rule not in _COMMON_INSTRUCTIONS]
    view['resource_descriptors'] = descriptors
    view['mandatory'] = list(_COMMON_INSTRUCTIONS)
    view['resource_rule'] = (
        'Apply the shared mandatory instructions and the current member’s mandatory reads. '
        'Each member resource value is a zero-based index into resource_descriptors. '
        'Use only descriptors bound to that member. Send their original handles with the exact member key. '
        'Tool ceilings and governed operations are member-local.'
    )


def prepare(session, invocation):
    """Pin one physical call's exact presentation, including singleton calls.

    Args:
        session: Warm native session over the sole authoritative Store.
        invocation: Exact already issued physical invocation identity.
    Returns:
        Durable immutable descriptor with one actual native call intent and each
        logical member's packet/resources. Cold reads restore the same presentation.
    Raises:
        ProtocolError, ValueError, OSError: Current preparation, controls or stored
            resources fail. Preparation never launches a model or grants acceptance.
    """
    state, physical = session._invocation(invocation)
    restored = bool(physical.get('manifest_blob_id'))
    if restored:
        manifest = lc.loads(session.store._blob(physical['manifest_blob_id']))
        prompt_raw = session.store._blob(manifest['prompt_blob_id'])
        view = lc.loads(prompt_raw)
        delivery = lc.loads(session.store._blob(manifest['delivery_manifest_blob_id']))
        members = []
        for item in manifest['members']:
            member_delivery = next(row for row in delivery['members'] if row['member_key'] == item['member_key'])
            packet = lc.loads(session.store._blob(item['packet_blob_id']))
            members.append({'member_key': item['member_key'], 'context': item['context'],
                'assignment': item['assignment'], 'packet': packet,
                'host_delivery': {key: member_delivery[key] for key in ('manifest_blob_id', 'prompt_blob_id')}})
    else:
        if physical['state'] != 'issued':
            raise lc.ERROR('P_CONTEXT', 'Unpinned physical dispatch requires reconciliation')
        members, deliveries, views, operators = [], [], [], set()
        worker_content = False
        scoped_content = getattr(session, '_worker_content_enabled', False) or physical['provider'] in {'openai-api', 'anthropic-api'}
        content_return = (scoped_content and physical['provider'] in {'codex', 'claude', 'openai-api', 'anthropic-api'}
                          and len(physical['members']) == 1)
        for member in physical['members']:
            run = session._run(member['context'])
            assignment = state.resolve(member['assignment'], 'assignment')
            profile = state.resolve(assignment['profile'], 'profile')
            execution = run.execution
            contract = _response_contract(run.packet, assignment, profile)
            models = execution['snapshot']['models']
            rejected = state._structured_failures(member['assignment'], execution['phase'])
            if (scoped_content and physical['provider'] in {'codex', 'claude', 'openai-api', 'anthropic-api'}
                    and len(physical['members']) == 1 and execution['phase'] == 'work'
                    and assignment['responsibility'] in {'author', 'reviewer'}):
                # The content-only conversion also covers typed materials and
                # repairs, but these still need their specific delivery resources.
                workflow = run.packet['execution'].get('workflow_selection', {}).get('binding', {})
                worker_content = (physical['provider'] in {'claude', 'openai-api', 'anthropic-api'} or (
                    assignment['owner']['work_kind'] == 'question' and not rejected
                    and not run.packet.get('repair_basis')
                    and 'contracts' not in workflow.get('contract', {})))
            workload = (execution['snapshot']['descriptor']['bootstrap']['workload_class']
                if execution['phase'] == 'selection' else
                state.resolve(execution['selection'])['message']['payload']['workload_class'])
            projections, tools, operations = _operator_projections(execution,
                assignment['responsibility'], physical['provider'], models, workload)
            operators.update(item['agent'] for item in projections)
            member_view, _, member_delivery = _delivery_resources(session, run, assignment,
                profile, contract, projections, tools, operations, state=state, worker_content=worker_content, content_return=content_return)
            recovery = state.structured_return_episodes.get((member['assignment']['version_id'], execution['phase']))
            if recovery is not None and state.escalations[recovery['version_id']] == 'resolved':
                resolution = state._episode(recovery).get('operational_resolution')
                if resolution is not None and state._status(resolution, assignment['use_scope'])['validity'] == 'valid':
                    decision = state.resolve(resolution, 'decision')['message']['payload']
                    member_view['mandatory'].append(
                        'Apply the recorded owner clarification to this exact resumed mandate. '
                        'Treat its scope and limits as binding. Decision version: '
                        + resolution['version_id'] + '. ' + decision['reason'])
            if len(rejected) == 1:
                prior = rejected[0]
                diagnostic = prior['diagnostic']
                member_view['mandatory'].append(
                    'Targeted return repair. Correct the previous rejection while preserving '
                    'the exact assignment and its professional meaning. Diagnostic: '
                    + lc.canonical(diagnostic).decode())
                selection_proof_failure = execution['phase'] == 'selection' and (
                    diagnostic['rule'].startswith('selection-')
                    or diagnostic.get('diagnostic') == 'Selected roles require exact catalogue instruction reads in this turn')
                if selection_proof_failure:
                    member_view['mandatory'].append(
                        'Select afresh from the exact eligible professional catalogue. Search or navigate '
                        'for eligible slugs and call prepare_selection for the full choice. '
                        + ('The host binds the current turn receipt. ' if content_return
                           else 'Confirm the current turn receipt. ')
                        + 'The rejected choice supplies no valid staffing or read proof.')
                else:
                    old_call = state.invocations[prior['invocation_id']]
                    old_member = next(item for item in old_call['members'] if item['context'] == prior['context'])
                    raw = session.store._blob(prior['raw_return_blob_id'])
                    try:
                        prior_envelope = json.loads(raw)
                        if ((worker_content or content_return) and len(old_call['members']) == 1
                                and old_call['provider'] in {'codex', 'claude', 'openai-api', 'anthropic-api'} and set(prior_envelope) == {'work'}):
                            prior_result = prior_envelope['work']
                        else:
                            prior_result, = [item for item in prior_envelope['results']
                                             if item['member'] == old_member['member_key']]
                        if len(lc.canonical(prior_result)) <= 16384:
                            member_view['repair_input'] = prior_result
                            member_view['mandatory'].append(
                                'The repair_input is rejected data from this same mandate. Preserve its actual '
                                'findings where supported. ' + ('The host binds the corrected work identity.'
                                    if worker_content or content_return else 'Use the current member key for the corrected result.'))
                    except (ValueError, KeyError, TypeError, UnicodeError):
                        # Unattributable bytes must not disclose another batch member.
                        pass
            packet_blob = session.store.put_blob(lc.canonical(run.packet))
            members.append({'member_key': member['member_key'], 'context': member['context'],
                'assignment': member['assignment'], 'packet': copy.deepcopy(run.packet),
                'packet_blob_id': packet_blob, 'manifest_hash': run.packet['manifest_hash'],
                'host_delivery': member_delivery})
            deliveries.append({'member_key': member['member_key'], **member_delivery})
            views.append({'member': member['member_key'], **{key: member_view[key] for key in (
                'owner', 'responsibility', 'phase', 'purpose', 'bounds', 'tool_ceiling',
                'governed_operations', 'mandatory', 'resources')},
                **({'procedure_context': member_view['procedure_context']}
                   if 'procedure_context' in member_view else {}),
                **({'repair_input': member_view['repair_input']} if 'repair_input' in member_view else {}),
                **({'material_binding': member_view['material_binding']} if 'material_binding' in member_view else {})})
        kind = 'selection' if physical['phase'] == 'selection' else physical['responsibility']
        semantic = lc.loads((wire.PACKAGE / 'semantic-return.schema.json').read_bytes())
        fields = [name for name in semantic['$defs'][kind]['required'] if name not in {'member', 'kind'}]
        view = {'operator_agents': sorted(operators), 'members': views,
            'context_policy': models.get('execution_profile', {}).get('context_policy', 'isolated-handoffs'),
            'return': {'envelope': {'format': 'jai.semantic-return/1', 'results': [
                {'member': item['member_key'], 'kind': kind} for item in members]},
                'required_result_fields': fields,
                'rule': 'Complete this deliberately incomplete skeleton with your actual required semantic fields. '
                    'Return exactly the top-level keys format and results; never add invocation or invocation_id. '
                    + ('Use specialties from exact catalogue row.slug values, never display labels; use the matching actual model availability entry. '
                       if kind == 'selection' else '')
                    + ('Include display_summary with your conclusion in 1–160 Unicode characters. '
                       if kind in {'author', 'integrator'} else '') +
                    ('For each new finding, include display_summary with the observed gap in 1–160 Unicode characters. '
                     if kind in {'reviewer', 'integration_reviewer', 'receiver'} else '') +
                    ('If the exact selected integration review is the only missing handoff evidence, return information_required '
                     'and one finding marked missing_evidence: integration_review. Leave other findings unmarked. '
                     if kind == 'receiver' else '') +
                    'Return one result per preissued member using that member’s member_semantic_contract. '
                    + ('Use the separately delivered exceptional_owner_action contract for an actual permitted owner action. '
                       if kind == 'setter' else '') +
                    'For a batch, combine those results in the single issued envelope. '
                    'A batch is one physical context; no member may depend on a future result of another member. '
                    'Member aliases and broker rights remain local. Never invent missing work or PASS.'},
            'requests': {
                'member_key': 'The exact requesting member key',
                'request': 'Existing closed broker request; read(handle), propose, tools and effect ACKs remain governed.'}}
        if worker_content or content_return:
            _worker_content_view(session, view, kind, physical['provider'])
        _compact_batch(view)
        prompt_raw = lc.canonical(view)
        prompt_blob = session.store.put_blob(prompt_raw)
        delivery_blob = session.store.put_blob(lc.canonical({'invocation_id': invocation, 'members': deliveries}))
        manifest = {key: copy.deepcopy(physical[key]) for key in (
            'invocation_id', 'provider', 'root_generation', 'scope', 'layer', 'responsibility',
            'phase', 'model_controls', 'tool_controls', 'input_union', 'deadline_ms', 'bound_ms')}
        manifest.update(prompt_blob_id=prompt_blob, delivery_manifest_blob_id=delivery_blob,
            members=[{key: item[key] for key in ('member_key', 'context', 'assignment', 'packet_blob_id', 'manifest_hash')}
                     for item in members])
        manifest_blob = session.store.put_blob(lc.canonical(manifest))
        session.workflow.invocation_event(invocation, 'invocation_prepared', manifest_blob_id=manifest_blob)
    provider = physical['provider']
    selected = physical['model_controls']['model']
    selector = physical['model_controls']['model_selector']
    arguments = {'message': prompt_raw.decode('utf-8'), 'fork_turns': 'none',
                 'task_name': _task_name(invocation)} if provider == 'codex' else {
                     **({'agent': view['operator_agents'][0]} if len(view['operator_agents']) == 1
                        else {'agents': view['operator_agents']}), 'prompt': prompt_raw.decode('utf-8')}
    if selector != 'inherit':
        arguments['model'] = selector
    if selected.get('reasoning_effort'):
        arguments['reasoning_effort' if provider == 'codex' else 'effort'] = selected['reasoning_effort']
    observations = []
    if physical['phase'] == 'work':
        for member in members:
            context = state.resolve(member['context'], 'context')
            choice = state.resolve(context['execution']['selection'])['message']['payload']
            execution = session._run(member['context']).execution
            preference = execution['snapshot']['models'].get('execution_profile')
            if preference is not None:
                observations.append({'member': member['member_key'], **execution_profiles.routing_observation(
                    preference, physical['responsibility'], choice['workload_class'], selected)})
    observe(session, 'context_pin', invocation_id=invocation, provider=provider,
            restored=restored, context_bytes=len(prompt_raw), count=len(members))
    canonical_schema = _output_schema(session, view)
    worker_schema = {}
    if 'worker_projection' in view['return']:
        from governed_structured_output import CLAUDE_SCOPED_CONTENT, HOST_SELECTION_PROJECTIONS, claude_content_schema, claude_draft7_schema
        kind = 'selection' if physical['phase'] == 'selection' else physical['responsibility']
        schema = claude_content_schema(canonical_schema, kind,
            bind_selection_receipt=view['return']['worker_projection'] in HOST_SELECTION_PROJECTIONS and kind == 'selection',
            bind_assigned_answers=view['return']['worker_projection'] in HOST_SELECTION_PROJECTIONS)
        if view['return']['worker_projection'] == CLAUDE_SCOPED_CONTENT:
            schema = claude_draft7_schema(schema)
        worker_schema = {'worker_content_schema': schema}
    return {'invocation_id': invocation, 'provider': provider, 'members': members,
        'output_schema': canonical_schema, **worker_schema,
        'routing_observations': observations,
        'professional_constraint_verification': 'Routing comparison alone does not verify professional constraints or served-model identity.',
        'model_view': view,
        'context_controls': {'worker_history': 'isolated',
            'policy': view.get('context_policy', 'isolated-handoffs'),
            'main_conversation_action': ('request-fresh-task-chat' if view.get('context_policy') == 'task-isolated'
                else 'operator-controlled' if view.get('context_policy') == 'manual' else 'provider-managed-compaction'),
            'main_action_status': 'not performed by preparation; host must execute or report unavailable',
            'author_reviewer_separation': 'required'},
        'host_requirements': ({'claude_effort': 'Load the delivered agent effort field or use a supported per-invocation effort parameter; report unsupported host controls explicitly. Session environment overrides may take precedence.'} if provider == 'claude' and selected.get('reasoning_effort') else {}),
        'host_delivery': {
            'manifest_blob_id': manifest['delivery_manifest_blob_id'], 'prompt_blob_id': manifest['prompt_blob_id']},
        'generic_agent': view['operator_agents'][0] if len(view['operator_agents']) == 1 else None,
        'invocation': {'tool': {'codex': 'collaboration.spawn_agent', 'claude': 'native-agent-intent', 'openai-api': 'api-carrier-intent', 'anthropic-api': 'api-carrier-intent'}[provider],
                       'arguments': arguments},
        'model_observation': {'requested': selector, 'reasoning_effort': selected.get('reasoning_effort'),
                              'observed': None},
        'permission_observation': 'Canonical projections and inherited L0 sandbox; no new per-child confinement is claimed.'}


def request_frame(operation, fields):
    """Package exact producer fields with deterministic identity, never semantics.

    Args:
        operation: Existing broker operation.
        fields: Producer-supplied operation fields; propose may use raw bytes as data.
    Returns:
        Closed schema-validated broker frame with content-derived replay identity.
    Raises:
        ProtocolError, ValueError: Unknown or malformed existing operation shape.
    """
    values = copy.deepcopy(fields)
    if operation == 'propose' and isinstance(values.get('data'), bytes):
        values['data'] = base64.b64encode(values['data']).decode('ascii')
    frame = {'operation': operation, **values}
    frame['id'] = 'native:' + hashlib.sha256(lc.canonical(frame)).hexdigest()
    wire.validator('broker-request.schema.json').validate(frame)
    return frame


def producer_return(packet, records, intents):
    """Attach exact context metadata to actual producer records/intents.

    Args:
        packet: Issued packet delivered to this producer.
        records: Actual typed producer proposals, copied without semantic changes.
        intents: Actual typed producer intents including its own review verdicts.
    Returns:
        Schema-validated existing RunReturn; no registration or acceptance occurs.
    Raises:
        ProtocolError: Producer data does not satisfy the existing wire contract.
    """
    value = {'assignment': copy.deepcopy(packet['assignment']),
             'context': copy.deepcopy(packet['context']), 'records': copy.deepcopy(records),
             'intents': copy.deepcopy(intents)}
    wire.validator('run-return.schema.json').validate(value)
    return value
