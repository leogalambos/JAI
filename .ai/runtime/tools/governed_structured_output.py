# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Project governed returns into the strict Codex Responses schema dialect."""
from itertools import combinations
from copy import deepcopy
import json
import math


_TYPES = {str: 'string', bool: 'boolean', int: 'integer', float: 'number', type(None): 'null'}
_DIALECT = {'type', '$ref', '$defs', 'description', 'properties', 'required',
            'additionalProperties', 'items', 'minItems', 'maxItems', 'minLength',
            'maxLength', 'minimum', 'maximum', 'exclusiveMinimum', 'exclusiveMaximum',
            'multipleOf', 'pattern', 'format', 'anyOf', 'enum'}
_CANONICAL_ONLY = {'$schema', 'title', 'uniqueItems', 'allOf'}
_JSON_WIRE = 'json_text'
WORKER_CONTENT = 'codex-worker-content/1'
CODEX_SCOPED_CONTENT = 'codex-scoped-content/1'
CLAUDE_WORKER_CONTENT = 'claude-worker-content/1'
CLAUDE_SCOPED_CONTENT = 'claude-scoped-content/1'
OPENAI_WORKER_CONTENT = 'openai-api-worker-content/1'
OPENAI_SCOPED_CONTENT = 'openai-api-scoped-content/1'
ANTHROPIC_WORKER_CONTENT = 'anthropic-api-worker-content/1'
ANTHROPIC_WIRE_CONTENT = 'anthropic-api-worker-content/2'
CLAUDE_STRICT = 'claude-strict/1'
HOST_SELECTION_PROJECTIONS = {CODEX_SCOPED_CONTENT, CLAUDE_SCOPED_CONTENT,
                              OPENAI_SCOPED_CONTENT, ANTHROPIC_WIRE_CONTENT}
ASSIGNED_REVIEWED_ANSWERS = 'assigned-reviewed-answers'
_CONTENT_LISTS = {
    'author': ('evidence', 'limitations'),
    'reviewer': ('findings', 'conditions'),
}


class CodexMaterialError(ValueError):
    """A malformed projected JSON material at an exact return pointer."""

    def __init__(self, path):
        super().__init__('Invalid JSON material at ' + path)
        self.path = path


def _objects(schema, properties, required):
    """Make each optional-property presence alternative a complete closed object."""
    optional = tuple(name for name in properties if name not in required)
    if len(optional) > 5:
        raise ValueError('Strict projection has too many independent optional properties')
    variants = []
    for count in range(len(optional) + 1):
        for present in combinations(optional, count):
            names = {*required, *present}
            shape = {name: item for name, item in properties.items() if name in names}
            variants.append({**schema, 'properties': shape, 'required': list(shape)})
    return variants[0] if len(variants) == 1 else {'anyOf': variants}


def _project(schema):
    """Translate schema positions while retaining only native dialect keywords."""
    if not isinstance(schema, dict):
        raise ValueError('Boolean output schemas cannot be represented by the Codex strict dialect')
    if not schema:
        raise ValueError('An untyped field requires a declared transport representation')
    schema = dict(schema)
    unsupported = set(schema) - _DIALECT - _CANONICAL_ONLY - {'oneOf', 'const', 'propertyNames'}
    if unsupported:
        raise ValueError('Unsupported strict schema keyword: ' + sorted(unsupported)[0])
    # Final Gen2 validation still enforces canonical uniqueness and conditional rules.
    for key in _CANONICAL_ONLY:
        schema.pop(key, None)
    if 'const' in schema:
        schema['enum'] = [schema.pop('const')]
    if 'enum' in schema and 'type' not in schema:
        options = {}
        for value in schema['enum']:
            options.setdefault(_TYPES[type(value)], []).append(value)
        if len(options) != 1:
            return {'anyOf': [{'type': kind, 'enum': values} for kind, values in options.items()]}
        schema['type'] = next(iter(options))
    if '$defs' in schema:
        schema['$defs'] = {name: _project(body) for name, body in schema['$defs'].items()}
    if 'items' in schema:
        schema['items'] = _project(schema['items'])

    variants = schema.pop('oneOf', schema.pop('anyOf', None))
    if schema.get('type') != 'object':
        if variants is not None:
            schema['anyOf'] = [_project(branch) for branch in variants]
        return schema

    properties = dict(schema.pop('properties', {}))
    required = list(schema.pop('required', ()))
    names = schema.pop('propertyNames', None)
    if names is not None:
        # The canonical dependency map has a finite closed set of named keys.
        if set(names) != {'enum'} or not isinstance(schema.get('additionalProperties'), dict):
            raise ValueError('Strict projection requires a finite typed property map')
        for name in names['enum']:
            properties.setdefault(name, schema['additionalProperties'])
    elif schema.get('additionalProperties') is not False:
        raise ValueError('Strict projection requires a closed object')
    schema['additionalProperties'] = False
    if properties.get('json') == {}:
        # Strict Responses has no arbitrary-JSON value. Preserve it as JSON text
        # and decode under the exact pinned canonical contract before admission.
        del properties['json']
        properties[_JSON_WIRE] = {'type': 'string', 'minLength': 1,
                                  'description': 'The exact arbitrary JSON value serialized as JSON text.'}
        required = [_JSON_WIRE if name == 'json' else name for name in required]
    projected = {name: _project(body) for name, body in properties.items()}
    if variants is None:
        return _objects(schema, projected, required)
    # Selection constrains each valid provider/model/workload tuple together.
    arms = []
    for branch in variants:
        if set(branch) != {'properties'} or not set(branch['properties']) <= set(projected):
            raise ValueError('Unsupported object intersection in strict output schema')
        narrowed = {**projected, **{name: _project(body) for name, body in branch['properties'].items()}}
        arms.append(_objects(schema, narrowed, required))
    return {'anyOf': arms}


def project_codex_schema(schema):
    """Return a strict Responses schema for a prepared Codex singleton.

    Args:
        schema: Closed canonical output schema from the pinned mandate.
    Returns:
        Provider schema with strict closed objects and exact enums.
    Raises:
        ValueError: The maintained canonical shape has no supported projection.
    """
    projected = _project(schema)
    if projected.get('type') != 'object':
        raise ValueError('Codex structured output requires an object root')
    return projected


def worker_content_schema(canonical, role):
    """Project one issued author's or reviewer's content into a strict structured schema.

    Args:
        canonical: Exact prepared singleton member schema used for native validation.
        role: Issued author or reviewer responsibility.
    Returns:
        Provider wire schema. Null collections are encoded as empty by the host.
    Raises:
        ValueError: The responsibility cannot use the worker-content projection.
    """
    if role not in _CONTENT_LISTS:
        raise ValueError('Worker content requires an issued author or reviewer')
    source = canonical['properties']['results']['items']['anyOf']
    content, = [deepcopy(arm) for arm in source if arm['properties']['kind'].get('const') == role]
    definitions = deepcopy(canonical.get('$defs', {}))
    for field in ('member', 'kind', 'logical_id'):
        del content['properties'][field]
    for field in _CONTENT_LISTS[role]:
        content['properties'][field] = {'anyOf': [content['properties'][field], {'type': 'null'}]}
    if role == 'reviewer':
        for name, finding in definitions.items():
            if name.endswith('__finding'):
                del finding['properties']['logical_id']
                for field in ('evidence', 'limitations'):
                    finding['properties'][field] = {'anyOf': [finding['properties'][field], {'type': 'null'}]}
                finding['required'] = sorted(finding['properties'])
    content['required'] = sorted(content['properties'])
    professional_block = {
        'type': 'object', 'additionalProperties': False, 'required': ['blocked_on', 'blocked_reason'],
        'properties': {
            'blocked_on': {'enum': ['missing_input', 'conflicting_requirements', 'outside_scope', 'cannot_assess']},
            'blocked_reason': {'type': 'string', 'pattern': r'\S', 'maxLength': 4000},
        },
    }
    envelope = {'type': 'object', 'additionalProperties': False, 'required': ['work'], '$defs': definitions,
                'properties': {'work': {'anyOf': [content, professional_block]}}}
    return project_codex_schema(envelope)


def claude_content_schema(canonical, kind, *, bind_selection_receipt=False, bind_assigned_answers=False):
    """Remove host-owned identities from any scoped singleton structured return.

    Args:
        canonical: The exact prepared member schema used for native admission.
        kind: Issued selection or work responsibility.
        bind_selection_receipt: Omit the technical confirmation when native
            admission binds it from the exact observed broker preparation.
        bind_assigned_answers: Omit the fixed six-answer selector when the
            prepared canonical schema binds all six exact versions itself.
    Returns:
        Closed strict work content schema, preserving professional action choices.
    """
    if kind in _CONTENT_LISTS:
        return worker_content_schema(canonical, kind)
    content = deepcopy(canonical['properties']['results']['items'])
    definitions = deepcopy(canonical.get('$defs', {}))

    def without_identity(shape, names):
        for name in names:
            shape['properties'].pop(name, None)
        shape['required'] = [name for name in shape['required'] if name not in names]

    # The selected kind is fixed by the issued scope. Work can still choose
    # a legitimate ordinary-owner action or an explicit domain blocker.
    for arm in ([content] if content.get('type') == 'object' else content['anyOf']):
        names = {'member', 'logical_id', *({'kind'} if kind == 'selection' else ())}
        if kind == 'selection' and bind_selection_receipt:
            names.add('selection_receipt')
        if (kind == 'integrator' and bind_assigned_answers
                and arm['properties'].get('answers', {}).get('const') == ASSIGNED_REVIEWED_ANSWERS):
            names.add('answers')
        without_identity(arm, names)
    for name, definition in definitions.items():
        if name.endswith(('__finding', '__owned_criteria')):
            without_identity(definition, {'logical_id'})
    return project_codex_schema({'type': 'object', 'additionalProperties': False, 'required': ['work'],
                                 '$defs': definitions, 'properties': {'work': content}})


def claude_draft7_schema(schema):
    """Translate the maintained singleton schema into Claude CLI's draft-07 dialect.

    Args:
        schema: A local-reference-only canonical or structured singleton schema.
    Returns:
        A new draft-07 schema with renamed definitions and exact local pointers.
    Raises:
        ValueError: A schema construct or reference has no maintained lossless conversion.
    """
    newer = {'prefixItems', 'minContains', 'maxContains', 'dependentRequired', 'dependentSchemas',
             'unevaluatedProperties', 'unevaluatedItems', '$dynamicRef', '$dynamicAnchor', '$anchor',
             '$recursiveRef', '$recursiveAnchor', '$vocabulary'}

    def convert(shape, *, root=False):
        if isinstance(shape, bool):
            return shape
        if not isinstance(shape, dict):
            raise ValueError('Claude draft-07 requires an object or boolean schema position')
        unsupported = newer & shape.keys()
        if not root and '$id' in shape:
            unsupported.add('$id')
        if unsupported or ('$defs' in shape and 'definitions' in shape):
            raise ValueError('Unsupported Claude draft-07 keyword: ' + sorted(unsupported or {'$defs'})[0])
        if '$ref' in shape:
            reference = shape['$ref']
            parts = reference.split('/') if isinstance(reference, str) else []
            if (len(parts) != 3 or parts[0] != '#' or parts[1] not in {'$defs', 'definitions'} or not parts[2]):
                raise ValueError('Claude draft-07 requires a local JSON Pointer to a top-level definition')
            annotations = {'$ref', '$comment', 'title', 'description', 'default', 'examples', 'readOnly', 'writeOnly'}
            if set(shape) - annotations:
                # Draft-07 ignores assertion siblings of $ref. Reject a shape
                # requiring that newer-dialect intersection rather than lose it.
                raise ValueError('Claude draft-07 cannot retain assertion siblings of $ref')
        result = {}
        for key, value in shape.items():
            if key == '$schema':
                continue
            if key in {'$defs', 'definitions', 'properties', 'patternProperties'}:
                result['definitions' if key == '$defs' else key] = {name: convert(child) for name, child in value.items()}
            elif key == '$ref' and value.startswith('#/$defs/'):
                result[key] = '#/definitions/' + value.removeprefix('#/$defs/')
            elif key in {'allOf', 'anyOf', 'oneOf'} or (key == 'items' and isinstance(value, list)):
                result[key] = [convert(child) for child in value]
            elif key == 'dependencies':
                result[key] = {name: deepcopy(child) if isinstance(child, list) else convert(child)
                               for name, child in value.items()}
            elif key in {'items', 'additionalItems', 'additionalProperties', 'propertyNames', 'contains', 'if', 'then', 'else', 'not'}:
                result[key] = convert(value)
            else:
                result[key] = deepcopy(value)
        return result

    converted = convert(schema, root=True)
    if '$schema' in schema:
        converted['$schema'] = 'http://json-schema.org/draft-07/schema#'
    return converted


# Anthropic's supported grammar excludes these constraints; the local worker
# schema and ordinary canonical admission still enforce them.
_ANTHROPIC_LOCAL_CONSTRAINTS = {'minimum', 'maximum', 'exclusiveMinimum', 'exclusiveMaximum',
                                'multipleOf', 'minLength', 'maxLength', 'maxItems', 'uniqueItems', 'pattern'}


def anthropic_grammar(schema):
    """Return the actual Messages API schema derived from a pinned worker schema.

    Args:
        schema: Closed structured output or tool-input schema with local bounds.
    Returns:
        A new schema preserving supported grammar constraints and explaining
        bounds that require exact local validation after provider receipt.
    Raises:
        ValueError: A passed schema position is not a schema object.
    """
    if not isinstance(schema, dict):
        raise ValueError('Anthropic grammar requires a schema object')
    result = {}
    for key, value in schema.items():
        if key in _ANTHROPIC_LOCAL_CONSTRAINTS:
            continue
        if key in {'properties', '$defs'}:
            result[key] = {name: anthropic_grammar(shape) for name, shape in value.items()}
        elif key in {'anyOf', 'allOf'}:
            result[key] = [anthropic_grammar(shape) for shape in value]
        elif key == 'items':
            result[key] = anthropic_grammar(value)
        elif key == 'minItems':
            result[key] = min(value, 1)
        else:
            result[key] = value
    local = {key: value for key, value in schema.items() if key in _ANTHROPIC_LOCAL_CONSTRAINTS}
    if schema.get('minItems', 0) > 1:
        local['minItems'] = schema['minItems']
    if local:
        constraints = ', '.join(f'{key}={value}' for key, value in local.items())
        result['description'] = (result.get('description', '') + ' Host-validated constraints: ' + constraints).strip()
    return result


def normalize_codex_return(value, schema):
    """Decode the provider representation of otherwise lossless JSON materials.

    Args:
        value: One parsed, untouched provider output.
        schema: Exact pinned canonical member output schema.
    Returns:
        Canonical-shaped value for subsequent pinned schema validation.
    Raises:
        CodexMaterialError: A transported JSON material is malformed or ambiguous.
    """
    allows_json_material = any('materials' in name for name in schema.get('$defs', {}))
    if not allows_json_material:
        return value

    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError('JSON material contains duplicate object keys')
        return result

    def reject_constant(_):
        raise ValueError('JSON material contains a nonfinite number')

    def finite_float(text):
        number = float(text)
        if not math.isfinite(number):
            reject_constant(text)
        return number

    def pointer(path, name):
        return path + '/' + str(name).replace('~', '~0').replace('/', '~1')

    def normalize(item, path):
        if isinstance(item, list):
            return [normalize(child, pointer(path, index)) for index, child in enumerate(item)]
        if not isinstance(item, dict):
            return item
        if set(item) == {_JSON_WIRE}:
            location = pointer(path, _JSON_WIRE)
            if not isinstance(item[_JSON_WIRE], str):
                raise CodexMaterialError(location)
            try:
                return {'json': json.loads(item[_JSON_WIRE], object_pairs_hook=unique,
                                           parse_constant=reject_constant, parse_float=finite_float)}
            except (ValueError, RecursionError):
                raise CodexMaterialError(location) from None
        return {key: child if key == 'json' else normalize(child, pointer(path, key))
                for key, child in item.items()}

    return normalize(value, '')
