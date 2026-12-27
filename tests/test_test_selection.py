# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Categories, selection safety and real CLI/pytest marker integration."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('tested_test_selection', ROOT / 'scripts/test_selection.py')
selection = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(selection)
sys.path.insert(0, str(ROOT / 'scripts'))
import run_tests as runner


@pytest.mark.unit
def test_node_tags_preserve_parameterized_control_and_node_category_overrides():
    catalog = {'modules': {'tests/test_x.py': {'category': 'integration', 'tags': ['slow']}},
               'node_tags': {'tests/test_x.py::test_contract': {'category': 'contract', 'tags': ['control']}}}
    assert selection.tags_for_node(catalog, 'tests/test_x.py::test_contract[negative]') == {'contract', 'control', 'slow'}
    assert selection.tags_for_node(catalog, 'tests/test_x.py::test_contract_else') == {'integration', 'slow'}
    with pytest.raises(ValueError, match='Unclassified'):
        selection.tags_for_node(catalog, 'tests/test_new.py::test_x')


@pytest.mark.integration
def test_catalog_covers_maintained_modules_and_retains_single_full_transport_history():
    catalog = selection.load_catalog(ROOT)
    assert set(selection.maintained_modules(ROOT)) == set(catalog['modules'])
    transport = 'tests/test_governed_transport_layers.py'
    assert catalog['modules'][transport]['category'] == 'e2e'
    assert 'slow' in catalog['modules'][transport]['tags']
    assert not any(node.startswith(transport) for node in catalog['control'])
    selectors, _ = runner.python_selection(ROOT, catalog, 'full', [])
    assert selectors == sorted(catalog['modules'])
    assert selectors.count(transport) == 1
    assert any(path.startswith('apps/') for path in selectors)
    assert any('expired_new_request' in node for node in catalog['control'])


@pytest.mark.integration
def test_impact_follows_transitive_imports_and_fixture_consumers_and_unknown_falls_back(tmp_path):
    (tmp_path / 'tests').mkdir()
    (tmp_path / 'scripts').mkdir()
    (tmp_path / 'scripts/core.py').write_text('VALUE = 1\n')
    (tmp_path / 'scripts/consumer.py').write_text('import core\n')
    (tmp_path / 'tests/shared.py').write_text('import consumer\n')
    (tmp_path / 'tests/test_a.py').write_text('from shared import fixture\n')
    (tmp_path / 'tests/test_b.py').write_text('def test_b(): assert True\n')
    catalog = {'modules': {'tests/test_a.py': {}, 'tests/test_b.py': {}}, 'impact_rules': []}
    assert selection.select_impacted(tmp_path, catalog, ['scripts/core.py'])[0] == ['tests/test_a.py']
    assert selection.select_impacted(tmp_path, catalog, ['tests/shared.py'])[0] == ['tests/test_a.py']
    assert selection.select_impacted(tmp_path, catalog, ['tests/test_b.py'])[0] == ['tests/test_b.py']
    for changed in ('scripts/deleted_unknown.py', 'docs/new.md', 'tests/test_new.py', 'tests/test_a.py::missing'):
        selected, reason = selection.select_impacted(tmp_path, catalog, [changed])
        assert set(selected) == set(catalog['modules'])
        assert 'Unknown impact' in reason
    assert selection.select_impacted(tmp_path, catalog, [])[0] == []
    with pytest.raises(ValueError, match='escapes'):
        selection.select_impacted(tmp_path, catalog, ['../outside.py'])


@pytest.mark.integration
def test_impact_explicit_resource_rules_add_to_import_consumers(tmp_path):
    (tmp_path / 'tests').mkdir()
    (tmp_path / 'tests/test_a.py').write_text('def test_a(): assert True\n')
    catalog = {'modules': {'tests/test_a.py': {}}, 'impact_rules': [
        {'paths': ['schema/**'], 'tests': ['tests/test_a.py']}]}
    selected, reason = selection.select_impacted(tmp_path, catalog, ['schema/deleted.json'])
    assert selected == ['tests/test_a.py']
    assert 'Explicit' in reason


@pytest.mark.integration
def test_interaction_documentation_selects_public_contract_and_navigation_checks():
    catalog = selection.load_catalog(ROOT)
    for path in ('docs/architecture/hierarchical-role-discovery.md', 'docs/using/layered-engagement.md'):
        selected, reason = selection.select_impacted(ROOT, catalog, [path])
        assert {'tests/test_docs_contract.py', 'tests/test_documentation_navigation.py',
                'tests/test_jai_pages_and_release.py'} <= set(selected)
        assert 'Unknown impact' not in reason


@pytest.mark.integration
def test_changed_paths_capture_staged_unstaged_untracked_and_bad_revision(tmp_path):
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    (tmp_path / 'first.py').write_text('before')
    subprocess.run(['git', 'add', '.'], cwd=tmp_path, check=True)
    subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                    'commit', '-qm', 'baseline'], cwd=tmp_path, check=True)
    assert selection.changed_paths(tmp_path) == []
    (tmp_path / 'first.py').write_text('after')
    (tmp_path / 'untracked.py').write_text('new')
    assert selection.changed_paths(tmp_path) == ['first.py', 'untracked.py']
    subprocess.run(['git', 'add', 'first.py'], cwd=tmp_path, check=True)
    assert selection.changed_paths(tmp_path, 'HEAD') == ['first.py', 'untracked.py']
    with pytest.raises(ValueError, match='baseline'):
        selection.changed_paths(tmp_path, 'revision-does-not-exist')


@pytest.mark.integration
def test_real_cli_dry_plan_is_bounded_and_rejects_invalid_combinations():
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/run_tests.py'), '--profile', 'control',
                             '--scope', 'python', '--list'], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    command = json.loads(result.stdout.splitlines()[-1])
    assert command[:4] == [sys.executable, '-u', '-m', 'pytest']
    assert all('::' in token for token in command if token.startswith(('tests/', 'apps/')))
    assert len(command) < 60
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/run_tests.py'), '--scope', 'python',
                             '--changed', 'tests/test_prepublish.py'], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 2
    assert 'require --profile development' in result.stderr


@pytest.mark.integration
def test_native_pytest_marker_selection_and_explicit_decorator_override():
    command = [sys.executable, '-m', 'pytest', '--collect-only', '-q', '-m', 'control',
               'apps/fabric-explorer/reader/test/test_wire_json.py']
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert 'test_fact_budget_counts_exact_utf8_bytes_at_boundary' in result.stdout
    assert 'test_fact_json_uses_utf8_without_changing_cross_language_values[' not in result.stdout
    result = subprocess.run([sys.executable, '-m', 'pytest', '--collect-only', '-q', '-m', 'unit',
                             'tests/test_test_selection.py'], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert 'test_node_tags_preserve_parameterized_control' in result.stdout
    assert 'test_impact_follows_transitive' not in result.stdout


@pytest.mark.unit
@pytest.mark.parametrize('status', [0, 1, 5])
def test_runner_preserves_failed_and_empty_selection_status(monkeypatch, status):
    observed = []
    def run(command, *, cwd):
        observed.append(command)
        return subprocess.CompletedProcess(command, status)
    monkeypatch.setattr(runner.subprocess, 'run', run)
    assert runner.main(['--scope', 'python', '--profile', 'control']) == status
    assert len(observed) == 1


@pytest.mark.integration
def test_invalid_catalog_rejects_unknown_category_and_escaping_path(tmp_path):
    (tmp_path / 'ci').mkdir()
    baseline = {'version': 1, 'modules': {'tests/test_a.py': {'category': 'unit'}}}
    for path, category in [('tests/test_a.py', 'unknown'), ('../test_a.py', 'unit')]:
        data = copy.deepcopy(baseline)
        data['modules'] = {path: {'category': category}}
        (tmp_path / 'ci/test-catalog.json').write_text(json.dumps(data))
        with pytest.raises(ValueError):
            selection.load_catalog(tmp_path)


@pytest.mark.unit
def test_development_without_changed_inputs_executes_no_test_subprocess(monkeypatch):
    monkeypatch.setattr(runner.test_selection, 'changed_paths', lambda root, base: [])
    monkeypatch.setattr(runner.subprocess, 'run', lambda *args, **kwargs: pytest.fail('No tests should execute'))
    assert runner.main(['--profile', 'development']) == 0


@pytest.mark.integration
def test_catalog_rejects_unmapped_impact_consumers(tmp_path):
    (tmp_path / 'ci').mkdir()
    (tmp_path / 'ci/test-catalog.json').write_text(json.dumps({
        'version': 1, 'modules': {'tests/test_a.py': {'category': 'unit'}},
        'impact_rules': [{'paths': ['schema/**'], 'tests': ['tests/test_missing.py']}]}))
    with pytest.raises(ValueError, match='Invalid impact rule'):
        selection.load_catalog(tmp_path)


@pytest.mark.unit
def test_pytest_collection_modifyitems_preserves_override_and_rejects_conflicting_categories():
    import conftest as plugin
    class Item:
        path = ROOT / 'tests/test_runtime_dependencies.py'
        nodeid = 'tests/test_runtime_dependencies.py::test_case'
        def __init__(self, marks):
            self.marks = marks
            self.added = []
        def iter_markers(self):
            return iter(self.marks)
        def add_marker(self, mark):
            self.added.append(mark)
    overridden = Item([pytest.mark.contract.mark])
    plugin.pytest_collection_modifyitems(None, [overridden])
    assert not ({mark.name for mark in overridden.added} & selection.CATEGORIES)
    plain = Item([])
    plugin.pytest_collection_modifyitems(None, [plain])
    assert {mark.name for mark in plain.added} == selection.tags_for_node(selection.load_catalog(ROOT), plain.nodeid)
    assert 'unit' in {mark.name for mark in plain.added}
    plugin.pytest_collection_modifyitems(None, [])
    conflicting = Item([pytest.mark.contract.mark, pytest.mark.unit.mark])
    with pytest.raises(pytest.UsageError, match='conflicting category'):
        plugin.pytest_collection_modifyitems(None, [conflicting])
    unknown = Item([])
    unknown.path = ROOT / 'tests/test_not_catalogued.py'
    unknown.nodeid = 'tests/test_not_catalogued.py::test_case'
    with pytest.raises(pytest.UsageError, match='Unclassified maintained test'):
        plugin.pytest_collection_modifyitems(None, [unknown])
    outside = Item([])
    outside.path = Path('/tmp/not-this-checkout.py')
    plugin.pytest_collection_modifyitems(None, [outside])
    assert outside.added == []


@pytest.mark.integration
def test_runtime_impact_includes_app_example_corpus_and_qualification_consumers():
    catalog = selection.load_catalog(ROOT)
    lifecycle_tests, _ = selection.select_impacted(ROOT, catalog, ['.ai/runtime/tools/lifecycle.py'])
    assert {
        'apps/fabric-explorer/benchmarks/test/test_corpus.py',
        'apps/fabric-explorer/examples/test_public_workflows.py',
    } <= set(lifecycle_tests)
    findings_tests, _ = selection.select_impacted(ROOT, catalog, ['.ai/runtime/tools/findings.py'])
    assert 'apps/fabric-explorer/benchmarks/test/test_corpus.py' in findings_tests
    qualification_tests, _ = selection.select_impacted(ROOT, catalog, ['apps/fabric-explorer/qualification/trace.py'])
    assert 'apps/fabric-explorer/qualification/test/test_trace.py' in qualification_tests
    assert len(qualification_tests) < len(catalog['modules'])


@pytest.mark.integration
def test_carrier_only_change_selects_exact_consumers_without_installer_helper_cascade():
    catalog = selection.load_catalog(ROOT)
    carrier = '.ai/runtime/tools/governed_codex_carrier.py'
    installer = 'tests/test_installer.py'
    session = 'tests/test_governed_session.py'
    expected = {
        # Claude CLI uses the existing Codex broker and strict capture helpers.
        # Their shared consumers now participate in a carrier-source change.
        'tests/test_commercial_proposal.py',
        'tests/test_content_adjudication.py',
        'tests/test_deployment_rehearsal.py',
        'tests/test_execution_profile_runtime.py',
        'tests/test_framework_native.py',
        'tests/test_gen2_command_integrations.py',
        'tests/test_governed_claude_transport.py',
        'tests/test_governed_codex_carrier.py',
        'tests/test_governed_cross_scope_pause.py',
        'tests/test_governed_domain.py',
        'tests/test_governed_local_budget.py',
        'tests/test_governed_local_budget_frontend.py',
        'tests/test_governed_native_batches.py',
        'tests/test_governed_native_provider.py',
        'tests/test_governed_routing.py',
        'tests/test_governed_sabsa_entry.py',
        'tests/test_governed_telemetry.py',
        'tests/test_governed_telemetry_report.py',
        'tests/test_governed_workflow.py',
        installer + '::InstallerProjectionTests::test_codex_sabsa_launcher_and_runtime_are_installed_together',
        session,
        'tests/test_test_selection.py::test_carrier_only_change_selects_exact_consumers_without_installer_helper_cascade',
        'tests/test_session_routing_context.py',
        'tests/test_web_authority.py',
        'tests/test_web_authority_preparation.py',
        'tests/test_web_authority_relay.py',
        'tests/test_web_claude_carrier.py',
        'tests/test_web_codex_carrier.py',
        # The direct API carrier reuses the scoped broker and canonical return.
        'tests/test_web_openai_carrier.py',
        'tests/test_web_anthropic_carrier.py',
        'tests/test_web_api_accounting.py',
        'tests/test_model_router.py',
        # These modules import fixture modules that depend on the carrier at
        # collection time; isolated test bodies cannot narrow that dependency.
        'tests/test_web_mcp_b0.py',
        'tests/test_read_probe.py',
        'tests/test_web_mcp_http.py',
        'tests/test_web_mcp_receipt.py',
        'tests/test_workflow_listener.py',
        'tests/test_local_mcp.py',
        'tests/test_native_execution.py',
        # The local and listener tests import governed fixtures. Qualification
        # also validates the full module set, including listener dependencies.
        'tests/test_read_only_operator_offline.py',
        'tests/test_listener_storage.py',
        'tests/test_native_boundaries.py',
        'tests/test_qualification.py',
        'tests/test_native_observations.py',
        'tests/test_mcp_package.py',
        'tests/test_mcp_binding.py',
        'tests/test_web_native_jobs.py',
        'tests/test_workload_routing_runtime.py',
    }
    selected, _ = runner.python_selection(ROOT, catalog, 'development', [carrier])
    assert set(selected) == expected
    full, _ = runner.python_selection(ROOT, catalog, 'full', [])
    assert 'tests/test_governed_native_batches.py' in full
    mixed, _ = runner.python_selection(ROOT, catalog, 'development', [carrier, installer])
    assert installer in mixed
    assert not any(node.startswith(installer + '::') for node in mixed)
    assert 'tests/test_governed_native_batches.py' in mixed
    unknown, reason = runner.python_selection(ROOT, catalog, 'development', [carrier, 'unmapped.resource'])
    assert unknown == full
    assert 'Unknown impact' in reason


@pytest.mark.integration
def test_app_impact_graph_excludes_dependency_build_and_private_trees(tmp_path):
    (tmp_path / 'apps/demo/test').mkdir(parents=True)
    (tmp_path / 'apps/demo/source.py').write_text('VALUE = 1\n')
    (tmp_path / 'apps/demo/test/test_source.py').write_text('import source\n')
    for excluded in ('node_modules', 'build', 'INBOX'):
        directory = tmp_path / 'apps/demo' / excluded
        directory.mkdir()
        (directory / 'test_secret.py').write_text('import source\n')
    graph = selection._source_graph(tmp_path)
    assert 'apps/demo/source.py' in graph
    assert 'apps/demo/test/test_source.py' in graph
    assert not any(part in path.split('/') for path in graph for part in ('node_modules', 'build', 'INBOX'))


@pytest.mark.integration
def test_observed_expensive_cases_are_slow_and_controls_remain_bounded():
    catalog = selection.load_catalog(ROOT)
    nodes = [
        'tests/test_governed_native_batches.py::test_session_completes_six_layers_of_local_triads_and_adjacent_receiving_without_bookkeeping_models',
        'tests/test_governed_sabsa_integrated.py::test_one_governed_sabsa_engagement_traces_all_six_layers_and_renders_its_exact_current_output',
        'tests/test_content_eval.py::ContentEvalTests::test_every_registered_dimension_has_actual_three_way_evaluation',
        'tests/test_content_workflow.py::test_every_handoff_executes_positive_and_missing_receiver_or_authority_checks',
        'tests/test_governed_local_layer.py::test_same_local_layer_completes_six_questions_independent_integration_and_receiving',
        'tests/test_governed_transport_layers.py::test_same_history_continues_through_all_six_layer_boundaries',
        'tests/test_governed_domain.py::test_prepared_proposal_handoff_uses_actual_component_provenance_and_current_gates[0]',
        'tests/test_content_calibration.py::test_candidates_derive_three_complexities_per_priority_family',
        'tests/test_governed_dispatch.py::test_real_blocked_or_excessive_process_is_terminated_without_result[sleep]',
        'tests/test_commercial_proposal.py::test_existing_trusted_host_can_project_exact_draft_without_granting_authority',
    ]
    for node in nodes:
        assert 'slow' in selection.tags_for_node(catalog, node), node
    for node in nodes[:2]:
        assert 'e2e' in selection.tags_for_node(catalog, node), node
    for node in catalog['control']:
        assert not selection.tags_for_node(catalog, node) & {'slow', 'e2e'}, node


def _selection_fixture(tmp_path):
    (tmp_path / 'ci').mkdir()
    (tmp_path / 'tests').mkdir()
    mixed = 'tests/test_mixed.py'
    progression = 'tests/test_progression.py'
    direct = mixed + '::test_full_progression'
    (tmp_path / mixed).write_text('def test_regression(): pass\ndef test_full_progression(): pass\n')
    (tmp_path / progression).write_text('def test_progression(): pass\n')
    catalogue = {'version': 1, 'modules': {mixed: {'category': 'contract'}, progression: {'category': 'e2e'}},
                 'node_tags': {direct: {'category': 'e2e'}}, 'control': {},
                 'impact_rules': [{'paths': ['schema/core.json'], 'tests': [mixed, progression]},
                                  {'paths': ['schema/progression.json'], 'tests': [progression]}]}
    (tmp_path / 'ci/test-catalog.json').write_text(json.dumps(catalogue))
    return mixed, progression, direct


@pytest.mark.unit
def test_known_impact_development_defers_only_e2e_and_reports_it(tmp_path, capsys):
    mixed, progression, direct = _selection_fixture(tmp_path)
    common = ['--root', str(tmp_path), '--scope', 'python', '--profile', 'development', '--list']
    assert runner.main(common + ['--changed', 'schema/core.json']) == 0
    lines = capsys.readouterr().out.splitlines()
    assert any('Deferred E2E' in line and progression in line and direct in line for line in lines)
    command = json.loads(lines[-1])
    assert command[command.index('-m', 4) + 1] == 'not e2e'
    assert {mixed, progression} <= set(command)
    assert runner.main(common + ['--changed', 'schema/core.json', '--category', 'contract']) == 0
    command = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert command[command.index('-m', 4) + 1] == 'contract'


@pytest.mark.unit
def test_e2e_explicit_direct_unknown_and_only_consumer_paths_are_retained(tmp_path, capsys):
    mixed, progression, _ = _selection_fixture(tmp_path)
    common = ['--root', str(tmp_path), '--scope', 'python', '--profile', 'development', '--list']
    for options in (['--changed', mixed], ['--changed', progression], ['--changed', 'unknown.json'],
                    ['--changed', 'schema/progression.json']):
        assert runner.main(common + options) == 0
        lines = capsys.readouterr().out.splitlines()
        assert not any('Deferred E2E' in line for line in lines)
        command = json.loads(lines[-1])
        assert '-m' not in command[4:]
    for category in ('e2e', 'slow', 'security'):
        assert runner.main(common + ['--changed', 'schema/core.json', '--category', category]) == 0
        lines = capsys.readouterr().out.splitlines()
        assert not any('Deferred E2E' in line for line in lines)
        command = json.loads(lines[-1])
        assert command[command.index('-m', 4) + 1] == category
    assert runner.main(['--root', str(tmp_path), '--scope', 'python', '--profile', 'full', '--list']) == 0
    command = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert '-m' not in command[4:] and {mixed, progression} <= set(command)


@pytest.mark.unit
def test_full_python_preflight_checks_pinned_mcp_before_subprocess_and_skips_plan(tmp_path, monkeypatch, capsys):
    _selection_fixture(tmp_path)
    requirements = tmp_path / '.ai/setup/web/requirements-read-only.txt'
    requirements.parent.mkdir(parents=True)
    requirements.write_text('mcp==2.3.0\nmcp-types==2.3.0\n')
    common = ['--root', str(tmp_path), '--scope', 'python']
    calls = []

    def version(name):
        calls.append(name)
        if name == 'mcp':
            raise runner.metadata.PackageNotFoundError(name)
        return '1.0.0'

    monkeypatch.setattr(runner.metadata, 'version', version)
    monkeypatch.setattr(runner.subprocess, 'run', lambda *args, **kwargs: pytest.fail('Preflight must precede subprocess'))
    assert runner.main(common + ['--profile', 'full']) == 2
    error = capsys.readouterr().err
    assert 'mcp==2.3.0 required (installed: missing)' in error
    assert 'mcp-types==2.3.0 required (installed: 1.0.0)' in error
    assert 'requirements-read-only.txt' in error
    assert calls == ['mcp', 'mcp-types']
    calls.clear()
    assert runner.main(common + ['--profile', 'full', '--list']) == 0
    assert not calls
    assert runner.main(common + ['--profile', 'control']) == 0
    assert not calls


@pytest.mark.unit
def test_full_python_preflight_checks_actual_sdk_import_and_preserves_execution(tmp_path, monkeypatch, capsys):
    _selection_fixture(tmp_path)
    requirements = tmp_path / '.ai/setup/web/requirements-read-only.txt'
    requirements.parent.mkdir(parents=True)
    requirements.write_text('mcp==2.3.0\nmcp-types==2.3.0\n')
    monkeypatch.setattr(runner.metadata, 'version', lambda name: '2.3.0')
    imported = []
    commands = []

    def import_sdk(name):
        imported.append(name)
        if name == 'mcp.types':
            raise ImportError('incompatible transport')

    monkeypatch.setattr(runner, 'import_module', import_sdk)
    monkeypatch.setattr(runner.subprocess, 'run', lambda command, **kwargs: commands.append(command) or
                        subprocess.CompletedProcess(command, 0))
    common = ['--root', str(tmp_path), '--scope', 'python', '--profile', 'full']
    assert runner.main(common) == 2
    assert 'MCP SDK import failed' in capsys.readouterr().err
    assert imported == ['mcp', 'mcp.types'] and commands == []
    monkeypatch.setattr(runner, 'import_module', lambda name: None)
    assert runner.main(common) == 0
    assert len(commands) == 1 and '-m' not in commands[0][4:]


@pytest.mark.unit
def test_multi_input_impact_preserves_e2e_only_consumer_without_rescanning_graph(tmp_path, capsys, monkeypatch):
    mixed, progression, _ = _selection_fixture(tmp_path)
    common = ['--root', str(tmp_path), '--scope', 'python', '--profile', 'development', '--list']
    original = runner.test_selection._source_graph
    calls = []

    def graph(*args, **kwargs):
        calls.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(runner.test_selection, '_source_graph', graph)
    for changed in (['schema/progression.json', 'schema/core.json'], ['schema/core.json', 'schema/progression.json']):
        options = [item for path in changed for item in ('--changed', path)]
        assert runner.main(common + options) == 0
        lines = capsys.readouterr().out.splitlines()
        assert not any('Deferred E2E' in line for line in lines)
        command = json.loads(lines[-1])
        assert '-m' not in command[4:] and {mixed, progression} <= set(command)
    assert len(calls) == 2  # One graph construction per complete selection.
    catalog = runner.test_selection.load_catalog(tmp_path)
    details = {}
    selectors, reason = runner.test_selection.select_impacted(tmp_path, catalog,
        ['schema/core.json', 'schema/progression.json'], input_selectors=details)
    assert set(selectors) == {mixed, progression} and 'Unknown impact' not in reason
    assert details == {'schema/core.json': [mixed, progression], 'schema/progression.json': [progression]}
    runner.test_selection.select_impacted(tmp_path, catalog, ['schema/core.json', 'unknown.json'], input_selectors=details)
    assert details == {}
