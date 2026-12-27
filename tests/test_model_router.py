# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Explicit captured model resolution remains separate from ambient preparation."""
import copy
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/runtime/tools"))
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
    ambient = tmp_path / 'ambient.json'
    ambient.write_text(json.dumps({'providers': {'codex': {'classes': {
        'standard': {'model_selector': 'ambient-model'}}}}}))
    monkeypatch.setenv('AI_HOUSE_MODEL_CONFIG', str(ambient))
    selector, mapping = model_router.resolve('codex', 'standard', path)
    assert selector == 'explicit-local-override' and mapping['model_selector'] == selector
    assert model_router.resolve('codex', 'standard')[0] == 'ambient-model'
    monkeypatch.setenv('AI_HOUSE_MODEL_CONFIG', str(path))
    payload = model_router.effective_payload(path)
    assert payload['override'] == str(path)
    assert payload['providers'] == effective['providers']
    assert payload['release'] == (ROOT / 'VERSION').read_text().strip()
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


def test_agent_classes_reject_legacy_selector_and_missing_workload(tmp_path, monkeypatch):
    """Report each invalid agent while retaining the declared workload mapping."""
    monkeypatch.setattr(model_router, "agent_root", lambda: tmp_path)
    (tmp_path / "legacy.md").write_text("model: pinned\nmodel_class: standard\n", encoding="utf-8")
    (tmp_path / "missing.md").write_text("description: Missing workload\n", encoding="utf-8")
    agents, problems = model_router.agent_classes()
    assert agents == {"legacy": "standard"}
    assert problems == ["legacy.md: hard-coded model selector pinned", "missing.md: model_class missing"]


def test_canonical_agent_metadata_and_existing_public_self_test_remain_consistent(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('AI_HOUSE_MODEL_CONFIG', str(tmp_path / 'no-ambient-override.json'))
    assert model_router.agent_root().is_dir()
    agents, problems = model_router.agent_classes()
    assert agents and problems == []
    assert model_router.self_test() == 0
    assert 'FAIL' not in capsys.readouterr().out


@pytest.mark.parametrize("provider, projection", [
    ('openai-api', 'OPENAI_SCOPED_CONTENT'),
    ('anthropic-api', 'ANTHROPIC_WIRE_CONTENT'),
])
def test_explicit_api_route_uses_captured_model_mapping_without_fallback(tmp_path, provider, projection):
    import governed_layered as layered
    import governed_structured_output as structured
    import model_router

    entries = {name: {'display_name': name + ' fixture', 'adapter': name,
                      'selection_strategy': 'explicit-api-model', 'strategy_scope': 'project-internal',
                      'classes': {workload: {'model_selector': 'fixture-model-' + workload}
                                  for workload in ('light', 'standard', 'heavy', 'research')}}
               for name in ('openai-api', 'anthropic-api')}
    override = tmp_path / 'registry.json'
    override.write_text(json.dumps({'providers': entries}))
    registry, _ = model_router.effective_registry(override)
    assert model_router.resolve_snapshot(registry, provider, 'research')[0] == 'fixture-model-research'
    assert model_router.resolve_snapshot(registry, 'codex', 'standard')[0] == 'gpt-6.2-sol'
    for changed in ({'model_selector': 'inherit'}, {'fallbacks': [{'model_selector': 'other-model'}]},
                    {'api_key': 'fixture'}, {'execution': {'provider': 'codex'}}):
        invalid = model_router.merge(registry, {'providers': {provider: {'classes': {
            'light': changed}}}})
        assert model_router.validate_registry(invalid)
    session, _ = layered.LayeredSession.create(tmp_path / 'workflow', 'api-route', b'Explain backup.',
                                               provider, 'backup', model_config=override,
                                               entry_question='what')
    offered = session.next()
    prepared = offered['prepared']
    assert session.single_member and prepared['provider'] == provider
    assert prepared['invocation']['tool'] == 'api-carrier-intent'
    assert prepared['invocation']['arguments']['model'] == 'fixture-model-light'
    assert prepared['model_view']['return']['worker_projection'] == getattr(structured, projection)
    choices = prepared['members'][0]['packet']['execution']['availability']
    assert {row['provider'] for row in choices if row['supported']} == {provider}
    import governed_routing as routing
    import lifecycle

    state = session.store.read()
    reference = prepared['members'][0]['assignment']
    assignment = state.resolve(reference, 'assignment')
    snapshot = state.assignment_routing(assignment, live=True, editable=False)['snapshot']
    foreign = {'action': 'select_execution', 'assignment': reference, 'specialties': ['software-engineer'],
               'provider': 'codex', 'workload_class': 'standard', 'model_selector': 'gpt-6.2-sol',
               'reason': 'Fixture attempt to cross execution boundaries.', 'authority_proof': None, 'previous': None}
    for rejected_provider in {'codex', 'claude', *entries} - {provider}:
        foreign['provider'] = rejected_provider
        with pytest.raises(lifecycle.ERROR, match='explicitly enrolled API route'):
            routing.select_execution(assignment, snapshot, foreign)
    reopened = layered.LayeredSession.open(session.locator)
    assert reopened.prepare(offered['invocation_id'])['invocation'] == prepared['invocation']


def test_anthropic_registry_rejects_effort_and_credential_configuration(tmp_path):
    import execution_profiles

    registry = model_router.load(model_router.BASE)
    with pytest.raises(ValueError, match='unsupported provider'):
        model_router.resolve_snapshot(registry, 'anthropic-api', 'standard')
    entry = {'display_name': 'Anthropic API fixture', 'adapter': 'anthropic-api',
             'selection_strategy': 'explicit-api-model', 'strategy_scope': 'project-internal',
             'classes': {name: {'model_selector': 'fixture-model'} for name in registry['workload_classes']}}
    registry['providers']['anthropic-api'] = entry
    assert model_router.validate_registry(registry) == []
    for value in ('high', None):
        altered = model_router.merge(registry, {'providers': {'anthropic-api': {'classes': {
            'light': {'reasoning_effort': value}}}}})
        assert any('reasoning_effort' in item for item in model_router.validate_registry(altered))
    altered = model_router.merge(registry, {'providers': {'anthropic-api': {'api_key': 'fixture'}}})
    assert model_router.validate_registry(altered)
    assert execution_profiles.resolve(tmp_path, registry, 'anthropic-api', profile='workload')['provider'] == 'anthropic-api'
    with pytest.raises(ValueError, match='unsupported reasoning_effort'):
        execution_profiles.resolve(tmp_path, registry, 'anthropic-api', profile='standard')
    preference = tmp_path / 'preferences.json'
    preference.write_text(json.dumps({'schema_version': 1, 'profiles': {
        'api-work': {'responsibilities': {'reviewer': {'workload_class': 'heavy'}}}}}))
    snapshot = execution_profiles.resolve(tmp_path, registry, 'anthropic-api',
                                          profile='api-work', user_config=preference)
    assert snapshot['responsibilities']['reviewer']['workload_class'] == 'heavy'
    assert execution_profiles.validate_snapshot(snapshot, registry) == []


def test_direct_api_selection_cannot_cross_enrolled_route():
    from governed_routing import execution_route_allowed

    for api in model_router.DIRECT_API_PROVIDERS:
        assert execution_route_allowed(api, api)
        for foreign in {'codex', 'claude', 'json-process/1', *model_router.DIRECT_API_PROVIDERS} - {api}:
            assert not execution_route_allowed(api, foreign)
            assert not execution_route_allowed(foreign, api)
