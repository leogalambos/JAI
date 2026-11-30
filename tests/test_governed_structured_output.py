# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Strict Codex projection and lossless JSON material transport."""
from pathlib import Path
import sys

import pytest
from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.ai/runtime/tools'))

from governed_structured_output import CodexMaterialError, normalize_codex_return, project_codex_schema


def test_projection_preserves_closed_choices_and_optional_presence():
    schema = {'type': 'object', 'additionalProperties': False, 'required': ['finding'],
              'properties': {'finding': {'type': 'object', 'additionalProperties': False,
                  'required': ['criterion_id'], 'properties': {
                      'criterion_id': {'enum': ['C1', 'C2']},
                      'note': {'type': 'string'}}}}}
    validator = Draft202012Validator(project_codex_schema(schema))
    assert validator.is_valid({'finding': {'criterion_id': 'C1'}})
    assert validator.is_valid({'finding': {'criterion_id': 'C2', 'note': 'evidence'}})
    assert not validator.is_valid({'finding': {'criterion_id': 'C1 / C2'}})
    assert not validator.is_valid({'finding': {'criterion_id': 'C2', 'unknown': True}})
    assert not validator.is_valid({'finding': {'criterion_id': 'C2', 'note': None}})


def test_projection_rejects_unmapped_output_shape():
    with pytest.raises(ValueError, match='untyped field'):
        project_codex_schema({'type': 'object', 'additionalProperties': False,
                              'properties': {'unmapped': {}}, 'required': ['unmapped']})


def test_projection_preserves_exact_model_tuples():
    values = {'model': {'type': 'string'}, 'profile': {'type': 'string'}}
    schema = {'type': 'object', 'additionalProperties': False,
              'properties': {'result': {'type': 'object', 'properties': values,
                  'required': list(values), 'additionalProperties': False, 'anyOf': [
                      {'properties': {'model': {'const': 'M1'}, 'profile': {'const': 'P1'}}},
                      {'properties': {'model': {'const': 'M2'}, 'profile': {'const': 'P2'}}}]}},
              'required': ['result']}
    validator = Draft202012Validator(project_codex_schema(schema))
    assert validator.is_valid({'result': {'model': 'M1', 'profile': 'P1'}})
    assert not validator.is_valid({'result': {'model': 'M1', 'profile': 'P2'}})


@pytest.mark.parametrize('raw, expected', [
    ('{"key": ["literal", {"json_text": "untouched"}]}',
     {'key': ['literal', {'json_text': 'untouched'}]}),
    ('null', None),
    ('0.125', 0.125),
])
def test_normalize_strict_json_material(raw, expected):
    schema = {'$defs': {'semantic_return__materials': {}}}
    assert normalize_codex_return({'materials': [{'json_text': raw}]}, schema) == {
        'materials': [{'json': expected}]}
    value = {'materials': [{'json_text': raw}]}
    assert normalize_codex_return(value, {}) is value


@pytest.mark.parametrize('malformed', ['{', '{"key":1,"key":2}', 'NaN', '1e999', 42])
def test_normalize_rejects_invalid_json_material(malformed):
    schema = {'$defs': {'semantic_return__materials': {}}}
    with pytest.raises(CodexMaterialError) as rejection:
        normalize_codex_return({'materials': [{'json_text': malformed}]}, schema)
    assert rejection.value.path == '/materials/0/json_text'
