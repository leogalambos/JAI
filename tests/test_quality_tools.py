# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Observable contracts for local diagnostics and review utilities."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[1] / '.ai/runtime/tools'


def invoke(tool, *args):
    """Run a local utility with a bounded subprocess and return its diagnostics."""
    return subprocess.run([sys.executable, TOOLS / tool, *args], capture_output=True,
                          text=True, timeout=30)


def test_criteria_project_identity_and_duplicate_rejection(tmp_path):
    """A project review must resolve the exact criteria bytes and reject duplicate IDs."""
    assert invoke('criteria.py', 'init', tmp_path, '--type', 'software').returncode == 0
    path = tmp_path / '.ai/review-criteria.md'
    contents = path.read_bytes()
    assert invoke('criteria.py', 'init', tmp_path).returncode != 0
    assert path.read_bytes() == contents
    result = invoke('criteria.py', 'show', tmp_path)
    assert sha256(contents).hexdigest()[:16] in result.stdout
    assert invoke('criteria.py', 'check', path).returncode == 0
    path.write_bytes(contents + b'\n## C1 Duplicate\n')
    assert 'appears twice' in invoke('criteria.py', 'check', path).stdout


def test_doc_survey_identifies_missing_ownership_and_links(tmp_path):
    """Separate broken local links, external references and unowned pages."""
    (tmp_path / 'index.md').write_text('---\nowner: Team\n---\n# Index\n[Lost](lost.md)\n[Page](page.md)')
    (tmp_path / 'page.md').write_text('# Page\n[External](https://example.org)')
    result = invoke('doc_survey.py', tmp_path, '--json')
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report['broken_links'] == [{'in': 'index.md', 'target': 'lost.md'}]
    assert report['no_owner'] == ['page.md']
    assert report['orphans'] == []


def test_defect_render_requires_reproducibility_and_preserves_evidence(tmp_path):
    """Reject inconsistent run counts before rendering the analysis and regression."""
    doc = dict(title='Duplicate import', symptom={'observed': 'Two rows', 'expected': 'One row'},
               reproduction={'command': 'import twice', 'determinism': {'runs': 10, 'failures': 11}},
               lenses={key: {'status': 'not-applicable', 'reason': 'No comparable state in the isolated fixture'}
                       for key in ('last_known_good', 'working_analogue', 'timing')},
               hypotheses=[dict(hypothesis='Missing identity', prediction='Duplicate', experiment='Repeat',
                                outcome='confirmed'),
                           dict(hypothesis='Transient failure', prediction='Timeout', experiment='Inspect',
                                outcome='refuted')],
               root_cause={'statement': 'Identity omitted', 'location': 'loader.py:7', 'trigger': 'Retry'},
               fix={'proposal': 'Retain the key', 'regression_test': 'Import twice and count rows'},
               confidence='high')
    path = tmp_path / 'analysis.json'
    path.write_text(json.dumps(doc))
    result = invoke('defect.py', 'analysis', 'render', path)
    assert result.returncode == 1 and 'determinism' in result.stdout
    doc['reproduction']['determinism']['failures'] = 10
    path.write_text(json.dumps(doc))
    result = invoke('defect.py', 'analysis', 'render', path)
    assert result.returncode == 0, result.stderr
    assert 'Failed **10 of 10**' in result.stdout
    assert 'loader.py:7' in result.stdout and 'Import twice and count rows' in result.stdout


def test_doc_check_distinguishes_public_contracts_and_comments(tmp_path, monkeypatch):
    """Inspect a source file with a missing docstring and an untracked maintenance note."""
    monkeypatch.syspath_prepend(str(TOOLS))
    import doc_check
    source = tmp_path / 'example.py'
    source.write_text('"""Example."""\n# TODO: clarify\ndef total(value):\n    return value\n')
    assert ('function', 'total', 3, False) in doc_check.public_elements(str(source))
    findings = doc_check.check_file(str(source))
    assert any(row['rule'] == 'untracked-todo' and row['line'] == 2 for row in findings)
    assert any(row['severity'] == 'error' and row['line'] == 3 for row in findings)
    assert doc_check.excluded('tests/test_example.py')
    assert list(doc_check.walk([str(tmp_path)])) == [str(source)]


def test_human_text_width_distinguishes_prose_and_fences(tmp_path, monkeypatch):
    """Only overlong prose in maintained human documents should fail."""
    monkeypatch.syspath_prepend(str(TOOLS))
    import human_text_width
    path = tmp_path / 'README.md'
    long = 'a' * (human_text_width.WIDTH + 1)
    path.write_text(f'{long}\n```\n{long}\n```\n| {long} |\n')
    assert list(human_text_width.human_docs(tmp_path)) == [path]
    assert human_text_width.check(tmp_path) == [f'README.md:1: {len(long)} characters']
    assert not human_text_width.exempt(long, False)


def test_runtime_identity_helpers(monkeypatch):
    """Normalize aliases and canonical JSON without merging distinct values."""
    monkeypatch.syspath_prepend(str(TOOLS))
    import role_context_contract
    import integration_adapters
    assert role_context_contract.alias_key('  Ａ   B ') == 'a b'
    assert integration_adapters.digest({'b': 1, 'a': 2}) == sha256(b'{"a":2,"b":1}').hexdigest()
    assert integration_adapters.digest({'b': 1}) != integration_adapters.digest({'b': 2})


def test_performance_budget_preserves_failure_and_input_size(tmp_path, monkeypatch):
    """A failed child must remain visible in aggregate measurements."""
    monkeypatch.syspath_prepend(str(TOOLS))
    import performance_budget
    monkeypatch.setattr(performance_budget, 'ROOT', tmp_path)
    config = tmp_path / 'budget.json'
    stage = dict(name='failure', command=[sys.executable, '-c', 'raise SystemExit(4)'], timeout_seconds=30)
    config.write_text(json.dumps({'profiles': {'local': [stage]}}))
    monkeypatch.setattr(performance_budget, 'CONFIG', config)
    assert performance_budget.size_count(tmp_path) == (1, config.stat().st_size)
    assert performance_budget.environment()['python'] == sys.version.split()[0]
    row, = performance_budget.run('local', samples=2)
    assert row['samples'] == 2 and not row['ok'] and not row['timeout']
    assert row['artifact_count'] == 1 and row['input_size'] == config.stat().st_size


def test_defect_comparison_is_local_to_selected_declarations(tmp_path):
    """Report guard and timeout differences without leaking the unrelated declaration."""
    path = tmp_path / 'service.py'
    path.write_text('def valid(value):\n    if value is None:\n        return None\n    return read(value, timeout=4)\n'
                    'def broken(value):\n    return read(value, timeout=2)\n'
                    'def unrelated():\n    return 8675309\n')
    result = invoke('defect.py', 'compare', f'{path}::valid', f'{path}::broken')
    assert result.returncode == 0, result.stderr
    assert 'conditions and guards only in the working one' in result.stdout
    assert 'if value is None' in result.stdout and '4  →  2' in result.stdout
    assert '8675309' not in result.stdout
    result = invoke('defect.py', 'timing', path)
    assert 'timeout=4' in result.stdout and 'timeout=2' in result.stdout
    result = invoke('defect.py', 'compare', f'{path}::absent', f'{path}::valid')
    assert result.returncode != 0 and 'no function or class' in result.stderr + result.stdout


def test_doc_check_java_method_obligations(tmp_path, monkeypatch):
    """Require documentation for public Java methods and exclude private helpers."""
    monkeypatch.syspath_prepend(str(TOOLS))
    import doc_check
    path = tmp_path / 'Account.java'
    path.write_text('/** Account policy. */\npublic class Account {\n'
                    '    public int balance(int year) { return year; }\n'
                    '    private int helper() { return 1; }\n}\n')
    rows = doc_check.check_file(str(path))
    assert any(row['severity'] == 'error' and row['line'] == 3 for row in rows)
    assert all(row['line'] != 4 for row in rows)
    assert any(item[1] == 'balance' for item in doc_check.public_elements(str(path)))


def test_schema_path_rejects_outside_and_ambiguous_entries(tmp_path, monkeypatch):
    """Reject duplicate or escaping schema names before loading their contents."""
    monkeypatch.syspath_prepend(str(TOOLS))
    import schema_resolver
    monkeypatch.setattr(schema_resolver, 'RUNTIME', tmp_path)
    schema = tmp_path / 'schema'
    schema.mkdir()
    target = schema / 'entry.json'
    target.write_text('{}')
    rows = [{'name': 'entry', 'path': 'schema/entry.json'}]
    monkeypatch.setattr(schema_resolver, 'registry', lambda: {'schemas': rows})
    assert schema_resolver.schema_path('entry') == target
    rows.append(dict(rows[0]))
    with pytest.raises(KeyError, match='exactly one'):
        schema_resolver.schema_path('entry')
    rows.pop()
    (tmp_path / 'foreign.json').write_text('{}')
    rows[0]['path'] = 'foreign.json'
    with pytest.raises(ValueError, match='escapes'):
        schema_resolver.schema_path('entry')


def test_performance_comparison_rejects_foreign_environment(monkeypatch):
    """Only comparable samples may be evaluated against the regression threshold."""
    monkeypatch.syspath_prepend(str(TOOLS))
    import performance_budget
    rows = [{'name': 'render', 'wall_time': 1.25}]
    reference = {'environment': {}, 'stages': [{'name': 'render', 'wall_time': 1}]}
    assert performance_budget.compare(rows, reference, 10)['status'] == 'incomparable-environment'
    reference['environment'] = performance_budget.environment()
    assert performance_budget.compare(rows, reference, 25)['regressions'] == []
    assert performance_budget.compare(rows, reference, 10)['regressions'] == ['render']
