# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Explicit captured model resolution remains separate from ambient preparation."""
import copy
import json

import pytest

from governed_fixtures import ROOT
import model_router


def test_explicit_snapshot_does_not_follow_later_ambient_override(tmp_path, monkeypatch):
    original = model_router.load(ROOT / '.ai/runtime/models/model-registry.json')
    override = {'providers': {'codex': {'classes': {'standard': {'model_selector': 'explicit-local-override'}}}}}
    path = tmp_path / 'models.json'
    path.write_text(json.dumps(override))
    monkeypatch.setenv('AI_HOUSE_MODEL_CONFIG', str(path))
    assert model_router.default_override_path(original) == path
    effective, selected_path = model_router.effective_registry()
    assert selected_path == path
    assert effective == model_router.merge(original, override)
    assert model_router.validate_registry(effective) == []
    assert model_router.candidates('codex', 'standard')[0]['model_selector'] == 'explicit-local-override'
    selector, mapping = model_router.resolve_snapshot(original, 'codex', 'standard')
    assert selector == original['providers']['codex']['classes']['standard']['model_selector']
    mapping['model_selector'] = 'mutated-return'
    assert original['providers']['codex']['classes']['standard']['model_selector'] == selector
    with pytest.raises(ValueError, match='unsupported provider'):
        model_router.resolve_snapshot(original, 'missing-provider', 'standard')
    invalid = copy.deepcopy(original)
    invalid['workload_classes'] = {}
    with pytest.raises(ValueError):
        model_router.resolve_snapshot(invalid, 'codex', 'standard')


def test_canonical_agent_metadata_and_existing_public_self_test_remain_consistent(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('AI_HOUSE_MODEL_CONFIG', str(tmp_path / 'no-ambient-override.json'))
    assert model_router.agent_root().is_dir()
    agents, problems = model_router.agent_classes()
    assert agents and problems == []
    assert model_router.self_test() == 0
    assert 'FAIL' not in capsys.readouterr().out


def test_explicit_api_route_uses_captured_model_mapping_without_fallback(tmp_path):
    import governed_layered as layered
    import governed_structured_output as structured
    import model_router

    entry = {'display_name': 'OpenAI API fixture', 'adapter': 'openai-api',
             'selection_strategy': 'explicit-api-model', 'strategy_scope': 'project-internal',
             'classes': {name: {'model_selector': 'fixture-model-' + name}
                         for name in ('light', 'standard', 'heavy', 'research')}}
    override = tmp_path / 'registry.json'
    override.write_text(json.dumps({'providers': {'openai-api': entry}}))
    registry, _ = model_router.effective_registry(override)
    assert model_router.resolve_snapshot(registry, 'openai-api', 'research')[0] == 'fixture-model-research'
    assert model_router.resolve_snapshot(registry, 'codex', 'standard')[0] == 'gpt-6.2-sol'
    for changed in ({'model_selector': 'inherit'}, {'fallbacks': [{'model_selector': 'other-model'}]},
                    {'api_key': 'fixture'}, {'execution': {'provider': 'codex'}}):
        invalid = model_router.merge(registry, {'providers': {'openai-api': {'classes': {
            'light': changed}}}})
        assert model_router.validate_registry(invalid)
    session, _ = layered.LayeredSession.create(tmp_path / 'workflow', 'api-route', b'Explain backup.',
                                               'openai-api', 'backup', model_config=override,
                                               entry_question='what')
    offered = session.next()
    prepared = offered['prepared']
    assert session.single_member and prepared['provider'] == 'openai-api'
    assert prepared['invocation']['tool'] == 'api-carrier-intent'
    assert prepared['invocation']['arguments']['model'] == 'fixture-model-light'
    assert prepared['model_view']['return']['worker_projection'] == structured.OPENAI_WORKER_CONTENT
    choices = prepared['members'][0]['packet']['execution']['availability']
    assert {row['provider'] for row in choices if row['supported']} == {'openai-api'}
    import governed_routing as routing
    import lifecycle

    state = session.store.read()
    reference = prepared['members'][0]['assignment']
    assignment = state.resolve(reference, 'assignment')
    snapshot = state.assignment_routing(assignment, live=True, editable=False)['snapshot']
    foreign = {'action': 'select_execution', 'assignment': reference, 'specialties': ['software-engineer'],
               'provider': 'codex', 'workload_class': 'standard', 'model_selector': 'gpt-6.2-sol',
               'reason': 'Fixture attempt to cross execution boundaries.', 'authority_proof': None, 'previous': None}
    with pytest.raises(lifecycle.ERROR, match='explicitly enrolled API route'):
        routing.select_execution(assignment, snapshot, foreign)
    reopened = layered.LayeredSession.open(session.locator)
    assert reopened.prepare(offered['invocation_id'])['invocation'] == prepared['invocation']
