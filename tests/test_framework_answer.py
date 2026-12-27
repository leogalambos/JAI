# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Check admission of framework contributions on the actual enrolled matrix."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
import governed_framework as framework
import sabsa_baseline as baseline


def test_direct_obligations_and_scope_are_preserved():
    """A missing direct contribution blocks review even with an otherwise valid scope."""
    selection = ROOT / '.ai/runtime/frameworks/examples/composed.json'
    method = framework.resolve_selection(selection.read_bytes())
    contract = baseline.compile_baseline()
    framework.enroll(contract, method)
    cell = contract['cells']['L1.what']
    scope = cell['framework']['scope']
    result = framework.validate_answer(method, cell, {'scope': scope}, [], set(), set(), {})
    assert result['mode'] == 'direct'
    assert result['digest'] == cell['framework']['digest']
    assert 'Required framework contribution is absent' in result['blocking']
    with pytest.raises(ValueError, match='scope'):
        framework.validate_answer(method, cell, {'scope': 'unrelated'}, [], set(), set(), {})
    ordinary = next(value for value in contract['cells'].values()
                    if value['framework']['mode'] != 'direct')
    projection = ordinary['framework']
    result = framework.validate_answer(method, ordinary, {'scope': projection['scope']}, [],
                                       set(), set(), {})
    assert result == {'digest': projection['digest'], 'mode': projection['mode'], 'blocking': []}
