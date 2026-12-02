# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify SABSA enrollment and retirement of the general launch boundary."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[1] / '.ai/runtime/tools'
sys.path.insert(0, str(TOOLS))

import governed_layered as layered
import governed_codex_carrier as codex
import governed_routing as routing
import governed_sabsa_entry as sabsa
from test_governed_native_batches import _finish_offered, _projected_json


def _contract():
    version = 'sample-standard'
    cells = {}
    for layer in range(1, 7):
        for number, question in enumerate(layered.provider.QUESTIONS, 1):
            coordinate = f'L{layer}.{question}'
            cells[coordinate] = {
                'version': version, 'cell_id': f'L{layer}.{number}',
                'assignment': f'Identify the applicable security architecture concerns for {coordinate}.',
                'inputs': 'Read the authoritative material.',
                'deliverables': 'Produce a traceable specification.',
                'record_schema': 'Use the specified security architecture fields.',
                'review': 'Check traceability and justify any omissions.',
                'method_discovery': 'Identify an applicable method.',
                'engagement': 'Work within the supplied service scope.',
                'common_schema': {'type': 'object'},
            }
    return {'protocol': 'jai.authoring-contract/1', 'version': version, 'cells': cells}


def _raw(contract=None):
    return json.dumps(_contract() if contract is None else contract).encode()


def test_validate_contract_rejects_missing_or_misaddressed_normative_cells():
    """A general authoring JSON package cannot masquerade as the SABSA matrix."""
    routing.validate_sabsa_contract(_raw())
    with pytest.raises(ValueError, match='compile-authoring-contract'):
        routing.validate_sabsa_contract(None)
    contract = _contract()
    contract['cells']['L6.when']['cell_id'] = 'L6.5'
    with pytest.raises(ValueError, match='L6.when'):
        routing.validate_sabsa_contract(_raw(contract))


def test_require_session_distinguishes_sabsa_from_a_historical_contract_run(tmp_path):
    """Resume only a pinned SABSA enrollment even when a historical run had the same cells."""
    for engagement, dedicated in [('historical', False), ('architecture', True)]:
        session, _ = layered.LayeredSession.create(tmp_path, engagement, b'Bounded security architecture.',
            'codex', 'backup', authoring_contract=_raw(), sabsa=dedicated)
        cold = layered.LayeredSession.open(session.locator)
        if dedicated:
            routing.require_sabsa_session(cold.store, 'codex')
            with pytest.raises(ValueError, match='provider captured at enrollment'):
                routing.require_sabsa_session(cold.store, 'claude')
        else:
            with pytest.raises(ValueError, match='retired'):
                routing.require_sabsa_session(cold.store, 'codex')


def test_sabsa_rejects_assisted_row_order_before_writing_journal(tmp_path):
    """Policy selection rejects both global and per-layer model-built prerequisites."""
    for selection in ({'sabsa_row_mode': 'llm-assisted'}, {'sabsa_row_modes': {'1': 'llm-assisted'}}):
        with pytest.raises(ValueError, match='deterministic and left-to-right'):
            layered.LayeredSession.create(tmp_path, 'architecture', b'Bounded security architecture.',
                'codex', 'backup', authoring_contract=_raw(), sabsa=True, **selection)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(('script', 'options'), [
    ('governed_codex_carrier.py', []), ('governed_layered.py', ['--provider', 'claude']),
])
@pytest.mark.parametrize('command', ['start', 'resume'])
def test_executable_legacy_carriers_decline_run(script, options, command):
    """Direct commands cannot accidentally restart archived general work."""
    arguments = (['--session', 'unused'] if command == 'resume' else
                 ['--engagement', 'legacy', '--work-item', 'legacy', '--task', 'unused', *options])
    result = subprocess.run([sys.executable, str(TOOLS / script), command, *arguments],
                            capture_output=True, text=True, timeout=15, check=False)
    assert result.returncode == 2
    assert routing.RETIRED_LAYERED in result.stderr


def test_historical_budget_and_row_order_have_read_only_cli_boundary(tmp_path):
    """Keep archived state readable and reject attempts to alter its work plan."""
    session, _ = layered.LayeredSession.create(tmp_path, 'historical', b'Bounded security architecture.',
        'codex', 'backup')
    journal = session.store.path
    before = journal.read_bytes()
    options = [
        ['change-blocked-row-order', '--procedure', 'unused'],
        ['extend-budget', '--unit-id', 'unused', '--expected-revision', '1', '--additional-ms', '60000'],
        ['stop-budget', '--unit-id', 'unused', '--expected-revision', '1', '--target', 'task', '--reason', 'unused'],
    ]
    for args in options:
        with pytest.raises(ValueError, match='retired'):
            layered.main([*args, '--session', str(session.locator), '--operator-instruction', 'unused'], executable=True)
    assert journal.read_bytes() == before


@pytest.mark.parametrize('transport', ['codex', 'claude'])
def test_sabsa_cli_demands_a_contract_for_each_transport(transport, capsys):
    """Neither dedicated carrier starts before receiving an explicit contract."""
    with pytest.raises(SystemExit) as error:
        sabsa.main(['--transport', transport, 'start', '--engagement', 'architecture',
                    '--work-item', 'backup', '--task', 'unused'])
    assert error.value.code == 2
    assert '--authoring-contract' in capsys.readouterr().err


def test_dedicated_codex_entry_cannot_shrink_work_to_one_question(capsys):
    """SABSA architecture runs keep the full contractual matrix."""
    with pytest.raises(SystemExit) as error:
        sabsa.main(['--transport', 'codex', 'start', '--engagement', 'architecture',
                    '--work-item', 'backup', '--task', 'unused', '--authoring-contract', 'unused',
                    '--entry-question', 'what'])
    assert error.value.code == 2
    assert 'unrecognized arguments: --entry-question what' in capsys.readouterr().err


def test_sabsa_codex_authentication_handoff_keeps_the_dedicated_entry():
    """The host command stays on the SABSA route when authentication needs attention."""
    notice = {'status': 'cancelled', 'diagnostic': {'turn_status': 'failed', 'http_status': 401}}
    launcher = (str(TOOLS / 'governed_sabsa_entry.py'), '--transport', 'codex')
    action = codex._host_handoff(notice, Path(sys.executable), Path('session.json'), 3, launcher=launcher)
    assert action['argv'][1:4] == [str(TOOLS / 'governed_sabsa_entry.py'), '--transport', 'codex']
    assert action['argv'][-3:] == ['resume', '--session', 'session.json']


def test_sabsa_setter_mandate_is_the_pinned_cell_and_row_is_deterministic(tmp_path):
    """Carry the selected cell scope into actual question work over the governed Store."""
    contract = _contract()
    session, _ = layered.LayeredSession.create(tmp_path, 'architecture', b'Bounded security architecture.',
        'codex', 'backup', authoring_contract=_raw(contract), sabsa=True)
    _finish_offered(session, session.next())
    offered = session.next()
    [member] = offered['prepared']['model_view']['members']
    procedure = _projected_json(session, member['resources']['procedure'])
    assert procedure['row_ordering']['mode'] == 'deterministic'
    _finish_offered(session, offered)
    _finish_offered(session, session.next())
    offered = session.next()
    view = offered['prepared']['model_view']
    for member in view['members']:
        question = member['owner']['question']
        assert question not in {'why', 'how', 'when'}
        assert member['responsibility'] == 'setter'
        refs = {kind: view['resource_descriptors'][index] if isinstance(index, int) else index
                for kind, index in member['resources'].items() if kind in {'inputs', 'procedure'}}
        inputs = _projected_json(session, refs['inputs'])
        procedure = _projected_json(session, refs['procedure'])
        coordinate = f'L1.{question}'
        assignment = Path(inputs['mandate']['path']).read_text()
        assert assignment == contract['cells'][coordinate]['assignment']
        assert Path(inputs['parent_scope']['path']).read_text() != assignment
        assert _projected_json(session, procedure['authoring_contract'])['coordinate'] == coordinate
    seen = {'setter'}
    for _ in range(10):
        _finish_offered(session, offered)
        if seen == {'setter', 'author', 'reviewer'}:
            break
        offered = session.next()
        view = offered['prepared']['model_view']
        for member in view['members']:
            if member['phase'] == 'work' and member['owner']['question'] == 'what':
                reference = member['resources']['procedure']
                if isinstance(reference, int):
                    reference = view['resource_descriptors'][reference]
                procedure = _projected_json(session, reference)
                assert _projected_json(session, procedure['authoring_contract'])['coordinate'] == 'L1.what'
                seen.add(member['responsibility'])
    assert seen == {'setter', 'author', 'reviewer'}
