# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify test body discovery without executing the inspected source."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('tested_test_check', ROOT / '.ai/runtime/tools/test_check.py')
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


@pytest.mark.parametrize(('extension', 'source', 'missing'), [
    ('py', """def test_multiline(
    value,
):
    assert value
async def test_error(
    client,
):
    with pytest.raises(ValueError):
        await client.read()
def test_empty():
    pass
""", [10]),
    ('py', """class Example:
    def test_equal(self):
        self.assertEqual(1, 1)
    def test_error(self):
        with self.assertRaises(ValueError):
            parse()
def test_only_text():
    print('assert value')
    # assert value
""", [7]),
    ('py', """class Example:
    def run_isolated(self, program):
        self.assertEqual(run(program), 0)
    def test_helper(self):
        self.run_isolated('print(1)')
    def test_nested(self):
        def unused():
            assert False
    def test_nested_lambda(self):
        unused = lambda: self.assertTrue(False)
    def test_reference(self):
        print(self.run_isolated)
class Other:
    def run_isolated(self, program):
        print(program)
    def test_unrelated(self):
        self.run_isolated('assert True')
""", [6, 9, 11, 16]),
    ('py', """def test_runner():
    async def exercise():
        assert await read()
    anyio.run(exercise)
def test_reference():
    async def exercise():
        assert await read()
    schedule(exercise)
def test_unawaited():
    async def exercise():
        assert await read()
    exercise()
async def test_awaited():
    async def exercise():
        assert await read()
    await exercise()
def test_immediate():
    def exercise():
        assert read()
    exercise()
""", [5, 9]),
    ('mjs', """test('result', { skip: false, options: { name: '}' } }, async () => {
    assert.equal(await read(), 1);
});
test('reject', { timeout: 100 }, function () {
    assert.throws(() => parse());
});
test('empty', { skip: false }, () => {});
test('next', () => { assert.ok(ready); });
test('only text', { label: 'assert.equal' }, () => { console.log('assert'); });
test('expression', { timeout: 100 }, () => assert.equal(read(), 1));
""", [7, 9]),
])
def test_check_test_file_reports_only_missing_assertions(tmp_path, extension, source, missing):
    """Keep warnings attached to the empty test when adjacent tests have assertions."""
    path = tmp_path / f'example.test.{extension}'
    path.write_text(source, encoding='utf-8')
    findings = checker.check_test_file(path)
    assert [(row['rule'], row['line']) for row in findings] == [('no-assertion', line) for line in missing]


def _project(root, source, test, suffix='py'):
    """Build a project with an identically named declaration in an unrelated module."""
    (root / 'pyproject.toml').write_text('[project]\nname="fixture"\n')
    (root / 'pkg').mkdir()
    (root / 'tests').mkdir()
    (root / 'ci').mkdir()
    subject = root / 'pkg' / f'subject.{suffix}'
    subject.write_text(source)
    (root / 'pkg' / f'other.{suffix}').write_text(source)
    target = root / 'tests' / ('test_subject.py' if suffix == 'py' else 'subject.test.mjs')
    target.write_text(test)
    return subject, target


@pytest.mark.parametrize('body', [
    'from pkg.other import render as build\n    assert build(2) == 3',
    'from pkg import subject as original\n    import pkg.other as wrong\n    assert wrong.render(2) == 3',
    'from pkg.subject import render\n    render(2)\n    assert ready()',
    'from pkg.subject import render\n    assert "render(2)" in message',
    'from pkg.subject import render\n    def unused():\n        assert render(2) == 3',
    'from pkg.subject import render\n    if False:\n        assert render(2) == 3',
    'from pkg.subject import render\n    return\n    assert render(2) == 3',
    'from pkg.subject import render\n    render = fake\n    assert render(2) == 3',
    'from pkg.subject import render\n    value = render(2)\n    value = 3\n    assert value == 3',
    'from pkg.subject import render\n    assert True or render(2) == 3',
])
def test_check_production_rejects_unobserved_or_foreign_calls(tmp_path, body):
    """A name, import, shadowed binding or disconnected call cannot cover the declaration."""
    source, _ = _project(tmp_path, 'def render(value):\n    return value + 1\n',
                         'def test_result():\n    ' + body + '\n')
    findings = checker.check_production(str(source))
    assert {row['key'] for row in findings} == {'testfile', 'untested render'}


@pytest.mark.parametrize('body', [
    'from pkg.subject import render as build\n    assert build(2) == 3',
    'import pkg.subject as target\n    assert target.render(2) == 3',
    'from pkg import subject as target\n    result = target.render(2)\n    assert result == 3',
    'import pkg.subject\n    assert pkg.subject.render(2) == 3',
    'from pkg.subject import render\n    def exercise():\n        assert render(2) == 3\n    exercise()',
])
def test_check_production_binds_asserted_calls(tmp_path, body):
    """The same declaration is recognised through explicit bindings and invoked helpers."""
    source, _ = _project(tmp_path, 'def render(value):\n    return value + 1\n',
                         'def test_result():\n    ' + body + '\n')
    assert checker.check_production(str(source)) == []
    other = source.with_name('other.py')
    assert 'untested render' in {row['key'] for row in checker.check_production(str(other))}


def test_check_production_distinguishes_class_methods(tmp_path):
    """A test of one class cannot satisfy the same method on another."""
    source, _ = _project(tmp_path, 'class A:\n    def render(self): return 1\n'
                         'class B:\n    def render(self): return 2\n',
                         'from pkg.subject import A\ndef test_a():\n    assert A.render(None) == 1\n')
    assert [row['key'] for row in checker.check_production(str(source))] == ['untested B.render']


def test_check_production_binds_node_import_to_exact_path(tmp_path):
    """A Node alias is credited only to the module selected by the import."""
    source, _ = _project(tmp_path, 'export function render(value) { return value + 1; }',
                         "import { render as build } from '../pkg/subject.mjs';\n"
                         "test('value', () => { assert.equal(build(2), 3); });\n", 'mjs')
    assert checker.check_production(str(source)) == []
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source.with_name('other.mjs')))}


def _mapping(root):
    """Bind the CLI observation to a single source and test identity."""
    import hashlib
    import json

    source, test = _project(root, 'def render(value):\n    return value + 1\n',
                            'def test_cli():\n    status = invoke("pkg/subject.py")\n    assert status == 0\n')
    row = {'source': 'pkg/subject.py', 'symbol': 'render', 'sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
           'node': 'tests/test_subject.py::test_cli', 'test_sha256': hashlib.sha256(test.read_bytes()).hexdigest(),
           'contract': 'assert status == 0'}
    manifest = root / 'ci/test-evidence.json'
    manifest.write_text(json.dumps([row]))
    return source, test, manifest, row


def test_check_production_stale_evidence_fails_after_edit(tmp_path):
    """A valid indirect observation cannot survive a source or test change."""
    source, test, _, _ = _mapping(tmp_path)
    assert checker.check_production(str(source)) == []
    test.write_text(test.read_text() + '# new input\n')
    with pytest.raises(ValueError, match='Stale'):
        checker.check_production(str(source))
    test.write_text(test.read_text().split('# new input')[0])
    source.write_text(source.read_text() + '# new input\n')
    with pytest.raises(ValueError, match='Stale'):
        checker.check_production(str(source))


@pytest.mark.parametrize(('field', 'value'), [
    ('symbol', 'missing'), ('symbol', '@integration'), ('symbol', '@module'),
    ('node', 'tests/test_subject.py::test_other'), ('node', 'tests/../tests/test_subject.py::test_cli'),
    ('source', '../outside.py'), ('source', 'pkg/other.py'), ('contract', 'assert ready'),
    ('node', 'tests/test_subject.py::test_cli::other'),
])
def test_check_production_rejects_unverified_mapping(tmp_path, field, value):
    """The manifest cannot broaden symbol scope or point at an unrelated observation."""
    import json

    source, _, manifest, row = _mapping(tmp_path)
    manifest.write_text(json.dumps([{**row, field: value}]))
    with pytest.raises(ValueError):
        checker.check_production(str(source))


def test_check_test_file_ignores_embedded_examples_only(tmp_path):
    """Only real declarations, sleep calls and disabled tests produce warnings."""
    fixture = tmp_path / 'test_examples.py'
    fixture.write_text('sample = "time.sleep(2) @Disabled"\n'
                       '@pytest.mark.skip\ndef test_real():\n    time.sleep(2)\n')
    assert {item['rule'] for item in checker.check_test_file(fixture)} == {'disabled', 'sleep', 'no-assertion'}


def test_check_production_resolves_explicit_repository_path(tmp_path):
    """Recognise repository-relative module paths and object assertions in context managers."""
    source, _ = _project(tmp_path, 'class Reader:\n    def read(self): return 3\n',
                         'from pathlib import Path\nimport sys\n'
                         'TOOLS = Path(__file__).resolve().parents[1] / "pkg"\n'
                         'sys.path.insert(0, str(TOOLS))\nimport subject as pkg\n'
                         'def test_value():\n    with fixture():\n        reader = pkg.Reader()\n'
                         '        assert reader.read() == 3\n')
    assert checker.check_production(str(source)) == []
    assert 'untested Reader.read' in {row['key'] for row in checker.check_production(str(source.with_name('other.py')))}


def test_check_production_rejects_duplicate_bindings(tmp_path):
    """Repeated records and duplicate test declarations are ambiguous."""
    import hashlib
    import json

    source, test, manifest, row = _mapping(tmp_path)
    manifest.write_text(json.dumps([row, row]))
    with pytest.raises(ValueError, match='Duplicate evidence'):
        checker.check_production(str(source))
    test.write_text(test.read_text() * 2)
    row['test_sha256'] = hashlib.sha256(test.read_bytes()).hexdigest()
    manifest.write_text(json.dumps([row]))
    with pytest.raises(ValueError, match='ambiguous'):
        checker.check_production(str(source))


@pytest.mark.parametrize(('suffix', 'binding'), [
    ('mjs', "import { render as build } from './subject.mjs';"),
    ('cjs', "const { render: build } = require('./subject.cjs');"),
])
def test_check_production_discovers_adjacent_node_test(tmp_path, suffix, binding):
    """Recognise module and CommonJS test names outside conventional test directories."""
    source, test = _project(tmp_path, 'export function render(value) { return value + 1; }',
                            binding + "\ntest('value', () => { assert.equal(build(2), 3); });\n", suffix)
    adjacent = test.rename(source.with_name(f'subject.test.{suffix}'))
    assert checker.is_test_path(str(adjacent))
    assert checker.check_production(str(source)) == []
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source.with_name('other.' + suffix)))}


def test_check_production_inherits_repository_mapping(tmp_path):
    """An inner dependency manifest must not hide a repository evidence binding."""
    source, _, _, _ = _mapping(tmp_path)
    (source.parent / 'requirements.txt').write_text('')
    assert checker.project_root(str(source)) == str(source.parent)
    assert checker.check_production(str(source)) == []
    source.write_text(source.read_text() + '# change\n')
    with pytest.raises(ValueError, match='Stale'):
        checker.check_production(str(source))


def test_check_production_invalidates_test_cache(tmp_path):
    """Changing an observed test in the same process must invalidate the previous credit."""
    source, test = _project(tmp_path, 'def render(value):\n    return value + 1\n',
                            'from pkg.subject import render\ndef test_result():\n    assert render(2) == 3\n')
    assert checker.check_production(str(source)) == []
    test.write_text('def test_result():\n    pass\n')
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source))}


@pytest.mark.parametrize('body', [
    'pytestmark = pytest.mark.skip\ndef test_result():\n    assert render(2) == 3',
    'def test_result():\n    def exercise(render):\n        assert render(2) == 3\n    exercise(fake)',
    'def test_result():\n    with pytest.raises(ValueError):\n        fail()\n        render(2)',
])
def test_check_production_excludes_skipped_shadowed_and_unreachable_calls(tmp_path, body):
    """Reject skipped modules, aliased parameters and an unobserved call after a failure."""
    source, _ = _project(tmp_path, 'def render(value):\n    return value + 1\n',
                         'from pkg.subject import render\n' + body + '\n')
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source))}


@pytest.mark.parametrize('body', [
    "test('value', () => { if(false) assert.equal(build(2), 3); });",
    "test('value', { skip: true }, () => { assert.equal(build(2), 3); });",
    "test('value', () => { const build = fake; assert.equal(build(2), 3); });",
    "/* test('value', () => { assert.equal(build(2), 3); }); */",
])
def test_check_production_ignores_disabled_node_calls(tmp_path, body):
    """Disabled or shadowed callbacks cannot supply named-import coverage."""
    source, _ = _project(tmp_path, 'export function render(value) { return value + 1; }',
                         "import { render as build } from '../pkg/subject.mjs';\n" + body, 'mjs')
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source))}


def test_check_production_rejects_commented_node_import(tmp_path):
    """Comments must not manufacture a named import."""
    source, _ = _project(tmp_path, 'export function render(value) { return value + 1; }',
                         "/*\nimport { render as build } from '../pkg/subject.mjs';\n*/\n"
                         "test('value', () => { assert.equal(build(2), 3); });", 'mjs')
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source))}


def test_check_production_rejects_comment_only_evidence(tmp_path):
    """A matching checksum and unrelated assertion cannot establish a subject reference."""
    import hashlib
    import json

    source, test, manifest, row = _mapping(tmp_path)
    test.write_text('# subject\ndef test_cli():\n    assert unrelated() == 0\n')
    row.update(test_sha256=hashlib.sha256(test.read_bytes()).hexdigest(), contract='assert unrelated() == 0')
    manifest.write_text(json.dumps([row]))
    with pytest.raises(ValueError, match='Missing module reference'):
        checker.check_production(str(source))


@pytest.mark.parametrize('body', [
    "print('subject.py')\n    assert unrelated() == 0",
    'assert unrelated() == 0\n    render(3)',
    'assert unrelated() == 0; render(3)',
])
def test_check_production_rejects_non_observation_bindings(tmp_path, body):
    """Output-only mentions and post-assertion calls cannot justify the mapped symbol."""
    import hashlib
    import json

    source, test, manifest, row = _mapping(tmp_path)
    test.write_text('from pkg.subject import render\ndef test_cli():\n    ' + body + '\n')
    row.update(test_sha256=hashlib.sha256(test.read_bytes()).hexdigest(), contract='assert unrelated() == 0')
    manifest.write_text(json.dumps([row]))
    with pytest.raises(ValueError, match='Missing module reference'):
        checker.check_production(str(source))


def test_nested_project_imports_resolve_only_the_test_local_subject(tmp_path):
    """Distinguish a nested project's loader from an identically named root module."""
    source, _ = _project(tmp_path, 'def render(value):\n    return value + 1\n', '')
    local = source.parent / 'nested'
    tests = local / 'test'
    tests.mkdir(parents=True)
    target = local / 'subject.py'
    target.write_text(source.read_text())
    test = tests / 'test_subject.py'
    test.write_text('from pathlib import Path\nimport importlib.util\n'
                    'HERE = Path(__file__).resolve().parents[1]\n'
                    'spec = importlib.util.spec_from_file_location("alias", HERE / "subject.py")\n'
                    'module = importlib.util.module_from_spec(spec)\nspec.loader.exec_module(module)\n'
                    'def test_result():\n    assert module.render(2) == 3\n')
    assert not checker.check_production(str(target))
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source))}
    test.write_text(test.read_text().replace('HERE / "subject.py"', 'HERE / "../../../../outside.py"'))
    assert 'untested render' in {row['key'] for row in checker.check_production(str(target))}


@pytest.mark.parametrize(('body', 'contract'), [
    ('result = render(3)\n    assert unrelated() == 0', 'assert unrelated() == 0'),
    ('render = lambda value: value + 1\n    assert render(3) == 4', 'assert render(3) == 4'),
    ('result = render(3)\n    result = 4\n    assert result == 4', 'assert result == 4'),
])
def test_check_production_rejects_disconnected_mapping(tmp_path, body, contract):
    """The selected observation must use the real subject or an observed side effect."""
    import hashlib
    import json

    source, test, manifest, row = _mapping(tmp_path)
    test.write_text('from pkg.subject import render\ndef test_cli():\n    ' + body + '\n')
    row.update(test_sha256=hashlib.sha256(test.read_bytes()).hexdigest(), contract=contract)
    manifest.write_text(json.dumps([row]))
    with pytest.raises(ValueError, match='Missing module reference'):
        checker.check_production(str(source))


@pytest.mark.parametrize('body', [
    "pytest.skip('unavailable')\n    assert render(2) == 3",
    'assert 1 == 2 == render(2)',
    'assert False\n    assert render(2) == 3',
])
def test_check_production_rejects_unreachable_assertion_calls(tmp_path, body):
    """An explicit skip or impossible comparison makes later calls unreachable."""
    source, _ = _project(tmp_path, 'def render(value):\n    return value + 1\n',
                         'from pkg.subject import render\ndef test_result():\n    ' + body + '\n')
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source))}


def test_check_production_accepts_observed_side_effect(tmp_path):
    """An explicitly observed mutable argument can establish indirect evidence."""
    import hashlib
    import json

    source, test, manifest, row = _mapping(tmp_path)
    test.write_text('from pkg.subject import render\ndef test_cli():\n    output = []\n'
                    '    render(output)\n    assert output == [3]\n')
    row.update(test_sha256=hashlib.sha256(test.read_bytes()).hexdigest(), contract='assert output == [3]')
    manifest.write_text(json.dumps([row]))
    assert checker.check_production(str(source)) == []


@pytest.mark.parametrize('contract', ['assert callable(render)', 'assert unrelated(render) == 0'])
def test_check_production_rejects_bare_module_symbol(tmp_path, contract):
    """Passing an imported function as data cannot substitute for observable execution."""
    import hashlib
    import json

    source, test, manifest, row = _mapping(tmp_path)
    test.write_text('from pkg.subject import render\ndef test_cli():\n    ' + contract + '\n')
    row.update(test_sha256=hashlib.sha256(test.read_bytes()).hexdigest(), contract=contract)
    manifest.write_text(json.dumps([row]))
    with pytest.raises(ValueError, match='Missing module reference'):
        checker.check_production(str(source))


@pytest.mark.parametrize(('loader', 'covered'), [
    ('spec.loader.exec_module(module)', True),
    ('other.loader.exec_module(module)', False),
    ('spec.loader.exec_module(other)', False),
    ('pass', False),
])
def test_check_production_importlib_loader_identity(tmp_path, loader, covered):
    """Credit only the module explicitly executed by the loader of its own specification."""
    source, _ = _project(tmp_path, 'def render(value):\n    return value + 1\n',
                         'from pathlib import Path\nimport importlib.util\n'
                         'ROOT = Path(__file__).resolve().parents[1]\n'
                         'spec = importlib.util.spec_from_file_location("alias", ROOT / "pkg/subject.py")\n'
                         'module = importlib.util.module_from_spec(spec)\n' + loader + '\n'
                         'def test_result():\n    assert module.render(2) == 3\n')
    assert (not checker.check_production(str(source))) == covered
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source.with_name('other.py')))}


@pytest.mark.parametrize(('body', 'contract'), [
    ("render(3)\n    assert 'value' in capsys.readouterr().out", "assert 'value' in capsys.readouterr().out"),
    ('left, right = render(3)\n    assert right == 3', 'assert right == 3'),
    ('with render(3) as handle:\n        assert handle.read() == 3', 'assert handle.read() == 3'),
])
def test_check_production_observes_cli_and_context_results(tmp_path, body, contract):
    """Preserve direct output, tuple and context-manager result bindings."""
    import hashlib
    import json

    source, test, manifest, row = _mapping(tmp_path)
    test.write_text('from pkg.subject import render\ndef test_cli(capsys):\n    ' + body + '\n')
    row.update(test_sha256=hashlib.sha256(test.read_bytes()).hexdigest(), contract=contract)
    manifest.write_text(json.dumps([row]))
    assert checker.check_production(str(source)) == []


@pytest.mark.parametrize(('body', 'valid'), [
    ("await import('../pkg/subject.mjs');\nassert.equal(view.children.length, 2);", True),
    ("assert.equal(view.children.length, 2);\nawait import('../pkg/subject.mjs');", False),
    ("await import('../pkg/other.mjs');\nassert.equal(view.children.length, 2);", False),
    ("await import('../pkg/subject.mjs');\nassert.equal(1, 1);", False),
    ("// await import('../pkg/subject.mjs');\nassert.equal(view.children.length, 2);", False),
])
def test_module_initialization_requires_exact_awaited_import_and_observation(tmp_path, body, valid):
    """Only an active import with a subsequent observation can bind an initialization-only module."""
    source, test = _project(tmp_path, 'initialize();',
                            "import assert from 'node:assert/strict';\n"
                            "test('initialize', async () => {\n" + body + "\n});", 'mjs')
    test = test.rename(test.with_suffix('.mjs'))
    contract = next(line for line in body.splitlines() if line.startswith('assert.'))
    assert checker._source_binding(tmp_path, source, test, 'initialize', test.read_text(),
                                   contract, '@module') is valid


def test_typescript_callback_type_is_not_a_runtime_function(tmp_path):
    """Retain the documentation obligation and test the actual exported implementation."""
    source, _ = _project(tmp_path, 'export type Schedule = (work: () => void) => void;\n'
                         'export const schedule = (work: () => void) => work();\n', '', 'ts')
    assert {row['key'] for row in checker.check_production(str(source))} == {'testfile', 'untested schedule'}
    assert any(row['key'] == 'type Schedule' for row in checker.doc_check.check_cfamily(str(source),
                                                                                       source.read_text(), 'ts'))


def test_nested_manifest_import_rejects_competing_root_subject(tmp_path):
    """Only a unique nested project source can supply the observed method."""
    (tmp_path / 'pyproject.toml').touch()
    nested = tmp_path / 'app'
    nested.mkdir()
    (nested / 'pyproject.toml').touch()
    (nested / 'tests').mkdir()
    source = nested / 'subject.py'
    source.write_text('def render(value): return value + 1')
    test = nested / 'tests/test_subject.py'
    contract = 'assert render(2) == 3'
    test.write_text('from subject import render\ndef test_value():\n    ' + contract + '\n')
    assert checker._source_binding(tmp_path, source, test, 'test_value', test.read_text(), contract)
    (tmp_path / 'subject.py').write_text('def render(value): return 0')
    assert not checker._source_binding(tmp_path, source, test, 'test_value', test.read_text(), contract)


@pytest.mark.parametrize('binding', [
    'from inspect import other as signature\ndef test_interface():',
    'from inspect import signature\ndef test_interface(signature):',
    'from inspect import signature\ndef test_interface():\n    from other import signature',
])
def test_protocol_signature_rejects_shadowed_inspector(tmp_path, binding):
    """A local substitute cannot establish the exact declared interface."""
    contract = 'assert signature(Port.send) == signature(Implementation.send)'
    source, test = _project(tmp_path, 'from typing import Protocol\nclass Port(Protocol):\n'
                            '    def send(self, value): ...\n',
                            'from pkg.subject import Port\n' + binding + '\n    ' + contract + '\n')
    assert not checker._source_binding(tmp_path, source, test, 'test_interface', test.read_text(),
                                       contract, 'Port.send')


@pytest.mark.parametrize(('subject', 'expected'), [
    ('Port.send', True), ('Port.close', False), ('Other.send', False),
])
def test_protocol_signature_requires_exact_imported_method(tmp_path, subject, expected):
    """Distinguish a checked interface signature from a different member or class."""
    contract = f'assert signature({subject}) == signature(Implementation.send)'
    source, test = _project(tmp_path, 'from typing import Protocol\nclass Port(Protocol):\n'
                            '    def send(self, value): ...\n    def close(self): ...\n',
                            'from inspect import signature\nfrom pkg.subject import Port\n'
                            f'def test_interface():\n    {contract}\n')
    assert checker._source_binding(tmp_path, source, test, 'test_interface', test.read_text(),
                                   contract, 'Port.send') is expected


@pytest.mark.parametrize(('render', 'check', 'covered'), [
    ('renderToStaticMarkup(createElement(View, {}))', "expect(html).toContain('name')", True),
    ('createElement(View, {})', "expect(html).toBe(value)", False),
    ('renderToStaticMarkup(createElement(View, {}))', "expect(value).toBe(true)", False),
    ('renderToStaticMarkup(createElement(View, {}))', "other.expect(html).toContain('name')", False),
    ('renderToStaticMarkup(createElement(View, {}))', "expect(html).toContain('')", False),
    ('renderToStaticMarkup(createElement(View, {}))', "expect(html).toBe(html)", False),
    ('renderToStaticMarkup(createElement(View, {}).props.children)', "expect(html).toContain('name')", False),
    ('renderToStaticMarkup(createElement(View, {}), other)', "expect(html).toContain('name')", False),
    ('renderToStaticMarkup(createElement(Other, { View }))', "expect(html).toContain('name')", False),
    ('renderToStaticMarkup(createElement(View, {}))', "html = value; expect(html).toContain('name')", False),
])
def test_react_server_render_requires_observed_exact_component(tmp_path, render, check, covered):
    """Credit the asserted server render, excluding element construction and unrelated props."""
    source, test = _project(tmp_path, 'export function View() { return "name"; }',
                            "import { it, expect } from 'vitest';\n"
                            "import { createElement } from 'react';\n"
                            "import { renderToStaticMarkup } from 'react-dom/server';\n"
                            "import { View } from '../pkg/subject.js';\n"
                            f"it('render', () => {{ const html = {render}; {check}; }});", 'tsx')
    test.rename(test.with_suffix('.tsx'))
    assert (checker.check_production(str(source)) == []) is covered


@pytest.mark.parametrize(('suffix', 'specifier', 'assertion'), [
    ('ts', 'subject.js', 'expect(build(2)).toBe(3)'),
    ('ts', 'subject', 'expect(build(2)).toEqual(3)'),
    ('tsx', 'subject', 'expect(build(2)).not.toBe(2)'),
    ('tsx', 'subject.js', 'expect(build(2)).toBe(3)'),
    ('ts', 'subject.js', 'expect(() => build(2)).not.toThrow()'),
    ('ts', 'subject.js', 'expect(() => build(2)).toThrow()'),
    ('ts', 'subject.js', 'const result = build(2); expect(result).toBe(3)'),
    ('ts', 'subject.js', 'assert.equal(build(2), 3)'),
])
def test_check_production_resolves_exact_typescript_subject(tmp_path, suffix, specifier, assertion):
    """Match the exact source even when a test uses a JavaScript or extensionless import."""
    source, test = _project(tmp_path, 'export function render(value: number) { return value + 1; }',
                            "import { it, expect } from 'vitest';\n"
                            f"import {{ render as build }} from '../pkg/{specifier}';\n"
                            f"it('value', () => {{ {assertion}; }});\n", suffix)
    test.rename(test.with_suffix('.ts'))
    assert checker.check_production(str(source)) == []
    other = source.with_name('other.' + suffix)
    assert 'untested render' in {row['key'] for row in checker.check_production(str(other))}


@pytest.mark.parametrize(('specifier', 'competitor'), [
    ('subject.js', 'subject.js'),
    ('subject.js', 'subject.tsx'),
    ('subject', 'subject.tsx'),
    ('subject', 'subject.js'),
    ('subject', 'subject'),
])
def test_check_production_rejects_ambiguous_typescript_source(tmp_path, specifier, competitor):
    """A competing file or directory cannot silently choose the credited source."""
    source, test = _project(tmp_path, 'export function render(value: number) { return value + 1; }',
                            f"import {{ render as build }} from '../pkg/{specifier}';\n"
                            "test('value', () => { assert.equal(build(2), 3); });\n", 'ts')
    test.rename(test.with_suffix('.ts'))
    other = source.with_name(competitor)
    if other.suffix:
        other.write_text(source.read_text())
    else:
        other.mkdir()
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source))}


@pytest.mark.parametrize('body', [
    "it('value', (build) => { expect(build(2)).toBe(3); });",
    "it('value', () => { const { build } = helper; expect(build(2)).toBe(3); });",
    "it('value', () => { const build: Test = fake; expect(build(2)).toBe(3); });",
    "it('value', () => { const expect = fake; expect(build(2)).toBe(3); });",
    "it('value', () => { const result = build(2); result = 3; expect(result).toBe(3); });",
    "it('value', () => { expect(() => build(2)).toBeDefined(); });",
    "it('value', () => { expect(() => build(2)).toBe(fake); });",
    "it('value', () => { build(2); expect(3).toBe(3); });",
    "it('value', () => { expect('build(2)').toBe('build(2)'); });",
    "it('value', () => { if (false) expect(build(2)).toBe(3); });",
    "it('value', () => { expect(build(2)); });",
])
def test_check_production_rejects_unobserved_typescript_alias(tmp_path, body):
    """An unused call, shadowed name or unexecuted callback cannot supply coverage."""
    source, test = _project(tmp_path, 'export function render(value: number) { return value + 1; }',
                            "import { it, expect } from 'vitest';\n"
                            "import { render as build } from '../pkg/subject.js';\n" + body, 'ts')
    test.rename(test.with_suffix('.ts'))
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source))}


@pytest.mark.parametrize('binding', [
    "import type { render as build } from '../pkg/subject.js';",
    "import { type render as build } from '../pkg/subject.js';",
    "import { render as build } from '../pkg/other.js';",
    "import { render as build } from '../pkg/subject.js';\nimport { render as build } from '../pkg/other.js';",
    "import { render as build } from '../pkg/missing.js';",
])
def test_check_production_rejects_foreign_or_type_only_typescript_import(tmp_path, binding):
    """Only an unambiguous value import from the selected module is eligible."""
    source, test = _project(tmp_path, 'export function render(value: number) { return value + 1; }',
                            binding + "\nit('value', () => { assert.equal(build(2), 3); });", 'ts')
    test.rename(test.with_suffix('.ts'))
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source))}


@pytest.mark.parametrize('body', [
    "it('value', () => { function dead() { assert.equal(build(2), 3); } });",
    "it('value', () => { const dead = () => expect(build(2)).toBe(3); });",
    "it('value', () => { assert.equal(() => build(2), 3); });",
    "it('value', () => { assert.equal(function () { build(2); }, 3); });",
    "it('value', () => { expect(() => assert.equal(build(2), 3)).toBeDefined(); });",
    "it('value', () => { const assert = fake; assert.equal(build(2), 3); });",
    "it('value', () => { assert.fail('stop'); assert.equal(build(2), 3); });",
    "it('value', () => { const dead = () => build(2); expect(dead).toBeDefined(); });",
    "it('value', () => { expect(false ? build(2) : 3).toBe(3); });",
    "it('value', () => { assert.equal(true ? 3 : build(2), 3); });",
    "describe.skip('disabled', () => { it('value', () => expect(build(2)).toBe(3)); });",
    "describe.skip('unavailable', () => { describe('inner', () => { it('value', () => assert.equal(build(2), 3)); }); });",
    "suite.skip('disabled', () => { it('value', () => expect(build(2)).toBe(3)); });",
    "describe.skipIf(true)('disabled', () => { it('value', () => expect(build(2)).toBe(3)); });",
    "it('value', () => { expect(build(2))\nexpect(3).toBe(3); });",
    "it('value', () => { expect(() => build(2))\nexpect(other).toThrow(); });",
    "it('value', () => { assert.equal(3, 3)\nbuild(2); });",
    "describe('scope', () => { const build = fake; it('value', () => expect(build(2)).toBe(3)); });",
    "function helper() { it('value', () => expect(build(2)).toBe(3)); }",
    "fake.test('value', () => expect(build(2)).toBe(3));",
    "it('outer', () => { const hidden = () => { it('value', () => expect(build(2)).toBe(3)); }; });",
])
def test_check_production_rejects_deferred_or_inactive_typescript_observation(tmp_path, body):
    """Treat inactive callbacks and hidden assertions as unobserved, even with exact imports."""
    source, test = _project(tmp_path, 'export function render(value: number) { return value + 1; }',
                            "import { it, expect, describe } from 'vitest';\n"
                            "import { render as build } from '../pkg/subject.js';\n" + body, 'ts')
    test.rename(test.with_suffix('.ts'))
    assert 'untested render' in {row['key'] for row in checker.check_production(str(source))}


@pytest.mark.parametrize('body', [
    "describe('ready', () => { it('value', () => expect(build(2)).toBe(3)); });",
    "describe('outer', () => { describe('inner', () => { it('value', () => expect(build(2)).toBe(3)); }); });",
    "it('value', () => { expect(build(2))\n  .toBe(3); });",
    "describe.skip('disabled', () => { it('other', () => expect(1).toBe(1)); });\n"
    "it('value', () => expect(build(2)).toBe(3));",
    "it('value', () => assert.throws(() => build(2)));",
    "it('value', () => assert.doesNotThrow(() => build(2)));",
    "it('value', () => expect(() => build(2)).not.toThrow());",
    "it('value', () => { const result = build(2); assert.equal(result, 3); });",
    "it('value', () => { const assert = fake; expect(build(2)).toBe(3); });",
])
def test_check_production_preserves_active_typescript_observations(tmp_path, body):
    """Credit an active suite, a real throw matcher or a directly asserted result."""
    source, test = _project(tmp_path, 'export function render(value: number) { return value + 1; }',
                            "import { it, expect, describe } from 'vitest';\n"
                            "import { render as build } from '../pkg/subject.js';\n" + body, 'ts')
    test.rename(test.with_suffix('.ts'))
    assert checker.check_production(str(source)) == []


@pytest.mark.parametrize(('body', 'contract', 'accepted'), [
    ('with pytest.raises(ValueError) as exc:\n        subject.render(2)\n    assert exc.value.code == "bad"',
     "assert exc.value.code == 'bad'", True),
    ('with pytest.raises(ValueError) as exc:\n        subject.render(2)\n    assert str(exc.value) == "bad"',
     "assert str(exc.value) == 'bad'", True),
    ('with pytest.raises(ValueError) as exc:\n        other.render(2)\n    assert exc.value.code == "bad"',
     "assert exc.value.code == 'bad'", False),
    ('with pytest.raises(ValueError) as exc:\n        subject.render(2)\n        other.render(2)\n'
     '    assert exc.value.code == "bad"', "assert exc.value.code == 'bad'", False),
    ('with pytest.raises(ValueError) as exc:\n        subject.render(2)\n    assert unrelated.value.code == "bad"',
     "assert unrelated.value.code == 'bad'", False),
    ('with pytest.raises(ValueError) as exc:\n        unrelated(subject.render(2))\n    assert exc.value.code == "bad"',
     "assert exc.value.code == 'bad'", False),
    ('with pytest.raises(ValueError) as exc:\n        subject.render(2)\n    exc = unrelated\n'
     '    assert exc.value.code == "bad"', "assert exc.value.code == 'bad'", False),
    ('with pytest.raises(ValueError) as exc:\n        subject.render(2)\n    assert exc is not None',
     'assert exc is not None', False),
])
def test_check_production_matches_only_the_direct_observed_exception(tmp_path, body, contract, accepted):
    """Match the exception's value to its single direct subject and reject ambiguous paths."""
    import hashlib
    import json

    source, test, manifest, row = _mapping(tmp_path)
    test.write_text('import pytest\nfrom pkg import subject, other\ndef test_cli():\n    ' + body + '\n')
    row.update(test_sha256=hashlib.sha256(test.read_bytes()).hexdigest(), contract=contract)
    manifest.write_text(json.dumps([row]))
    if accepted:
        assert checker.check_production(str(source)) == []
    else:
        with pytest.raises(ValueError, match='Missing module reference'):
            checker.check_production(str(source))
