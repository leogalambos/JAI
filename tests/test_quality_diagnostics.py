# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify local diagnostics against controlled inputs and observable results."""
from argparse import Namespace
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
import criteria
import defect
import doc_check


def test_criteria_selftest_uses_only_disposable_defaults(tmp_path, monkeypatch, capsys):
    """Run the packaged precedence checks against an isolated personal default."""
    monkeypatch.setenv('AI_IT_HOME', str(tmp_path / 'unused'))
    monkeypatch.setattr(tempfile, 'mkdtemp', lambda **kwargs: str(tmp_path))
    assert criteria.cmd_selftest(None) == 0
    assert '5 of 5 checks passed' in capsys.readouterr().out


def test_criteria_detects_library_before_language_counts(tmp_path):
    """Recognize a library only with its contextual structure and ignore vendor inputs."""
    (tmp_path / 'library.md').write_text('# Scope')
    (tmp_path / 'vendor').mkdir()
    for name in ('one.py', 'two.py'):
        (tmp_path / 'vendor' / name).write_text('pass')
    assert criteria.guess_type(tmp_path) == 'documents'
    (tmp_path / '01-contextual').mkdir()
    assert criteria.guess_type(tmp_path) == 'sabsa'
    (tmp_path / 'library.md').unlink()
    assert criteria.guess_type(tmp_path) == 'software'


def test_declaration_keeps_comment_and_multiline_parameter_boundaries():
    """A literal URL must not become a comment and annotation ownership must be local."""
    sample = ('/** Returns the selected item. */\n'
              '@Override\n'
              'public String select(\n'
              '    Map<String, Integer> counts,\n'
              '    String item) {\n'
              '    return "https://example.org"; // Local annotation\n'
              '}')
    code, docs, comments = doc_check.split_comments(sample, 'java')
    assert comments == [(6, ' Local annotation')]
    assert 'https://' not in code[5]
    assert doc_check.strip_strings('String value = "/* literal */";') == 'String value = "";'
    assert doc_check.doc_before(code, docs, 3, 'java').strip() == 'Returns the selected item.'
    assert doc_check.annotations_above(code, 3) == '@Override'
    assert doc_check.annotations_above(code, 6) == ''
    signature = doc_check.signature(code, 3)
    assert 'String item' in signature and 'return' not in signature
    assert doc_check.param_names(signature, 'java') == ['counts', 'item']


def test_defect_repeat_reports_failed_processes_without_hiding_diagnostics(tmp_path):
    """Report all failing subprocesses and keep the original reproduction diagnostic."""
    script = tmp_path / 'replay.py'
    script.write_text('print("missing baseline")\nraise SystemExit(4)\n')
    result = subprocess.run([sys.executable, ROOT / '.ai/runtime/tools/defect.py',
                             'repeat', f'{sys.executable} {script}', '-n', '2', '--json'],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report['runs'] == 2 and report['failures'] == 2
    assert report['failure_messages'] == {'missing baseline': 2}


def test_shell_reports_cwd_exit_and_timeout_diagnostics(tmp_path, monkeypatch):
    """Keep process and timeout diagnostics distinct, including partial output."""
    command = f'"{sys.executable}" -c "import os,sys; print(os.getcwd()); print(17, file=sys.stderr); sys.exit(4)"'
    status, output, elapsed = defect.sh(command, cwd=tmp_path, timeout=15)
    assert status == 4 and output.splitlines() == [str(tmp_path), '17']
    assert elapsed >= 0

    def expired(*args, **kwargs):
        raise subprocess.TimeoutExpired(command, kwargs['timeout'], output=b'partial')

    monkeypatch.setattr(defect.subprocess, 'run', expired)
    assert defect.sh(command, timeout=2)[:2] == (124, 'partial\n[timed out after 2s]')


def test_repeat_groups_controlled_failures_and_preserves_partial_success(tmp_path, capsys, monkeypatch):
    """Distinguish a mixed set of outcomes from a deterministic failure."""
    outcomes = iter([(0, '', 0.1), (3, 'context\nlast error', 0.5), (3, 'last error\n', 0.3)])
    monkeypatch.setattr(defect, 'sh', lambda command, cwd, timeout: next(outcomes))
    args = Namespace(command='fixture', cwd=tmp_path, timeout=2, parallel=1, n=3, json=True)
    assert defect.cmd_repeat(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['failures'] == 2 and result['failure_rate'] == 0.667
    assert result['failure_messages'] == {'last error': 2}
    assert result['seconds'] == {'min': 0.1, 'median': 0.3, 'max': 0.5}


def test_git_reads_repository_identity_or_reports_missing_checkout(tmp_path):
    """Use only the read-only discovery command, including an invalid repository path."""
    assert defect.git(ROOT, 'rev-parse', '--show-toplevel').strip() == str(ROOT)
    with pytest.raises(defect.DefectError, match='git rev-parse'):
        defect.git(tmp_path / 'missing', 'rev-parse', '--show-toplevel')


def test_bisect_and_changes_use_only_controlled_history(tmp_path, monkeypatch, capsys):
    """Evaluate the first bad revision and dependency classification without touching Git."""
    good, bad = '1' * 40, '2' * 40
    commands = []
    responses = {
        ('rev-parse', '--git-dir'): '.git',
        ('rev-parse', 'good'): good,
        ('rev-parse', 'bad'): bad,
        ('rev-parse', 'HEAD'): bad,
        ('log', '-1', '--format=%s', bad): 'Change timeout',
        ('bisect', 'bad'): f"{bad} is the first 'bad' commit\n",
        ('log', '--format=%h %ad %an: %s', '--date=short', 'good..bad'): '2 Change timeout',
        ('diff', '--name-status', 'good', 'bad'): 'M\trequirements.txt\nA\ttests/test_sample.py',
        ('diff', '-U0', 'good', 'bad', '--', 'requirements.txt'): '-demo==1.0\n+demo==2.0',
    }

    def history(repo, *args):
        commands.append(args)
        if args[0] in ('worktree', 'checkout', 'show') or args[:2] == ('bisect', 'start'):
            return ''
        return responses[args]

    def cleanup(args, **kwargs):
        commands.append(tuple(args[3:]))

    monkeypatch.setattr(defect, 'git', history)
    monkeypatch.setattr(defect.subprocess, 'run', cleanup)
    monkeypatch.setattr(tempfile, 'mkdtemp', lambda **kwargs: str(tmp_path / 'work'))
    samples = iter([(0, '', 0), (1, '', 0), (1, '', 0)])
    monkeypatch.setattr(defect, 'sh', lambda *args: next(samples))
    args = Namespace(repo=str(tmp_path), good='good', bad='bad', cmd='fixture',
                     with_=None, timeout=1, json=True)
    assert defect.cmd_bisect(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['first_bad'] == bad and report['steps'] == [[bad[:10], 'bad', 'Change timeout']]
    assert commands[-3:] == [('bisect', 'reset'), ('worktree', 'remove', '--force', str(tmp_path / 'work/wt')),
                             ('worktree', 'prune')]
    assert defect.cmd_changes(args) == 0
    report = capsys.readouterr().out
    assert 'dependencies (1)' in report and 'tests (1)' in report and '+demo==2.0' in report
    monkeypatch.setattr(defect, 'sh', lambda *args: (1, 'invalid baseline', 0))
    with pytest.raises(defect.DefectError, match='also fails'):
        defect.cmd_bisect(args)
    assert commands[-1] == ('worktree', 'prune')


def test_diagnostic_selftests_report_exact_local_scope(tmp_path, capsys, monkeypatch):
    """Keep self-test fixtures disposable and explicitly exercise the no-Git branch."""
    monkeypatch.setattr(tempfile, 'mkdtemp', lambda *, prefix: str(tmp_path / prefix))
    assert doc_check.selftest() == 0
    assert 'edit scope: only declarations inside the edited lines are reported' in capsys.readouterr().out
    (tmp_path / 'defect-selftest-').mkdir()
    monkeypatch.setattr(defect.shutil, 'which', lambda command: None)
    assert defect.selftest() == 0
    output = capsys.readouterr().out
    assert 'bisect and changes skipped: git is not installed here' in output
    assert 'analysis: a single hypothesis is refused' in output
