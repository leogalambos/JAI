# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Synthetic subprocess regressions for signing-directory recognition; no keys are accessed."""

import contextlib
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest
import pytest


ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".ai/runtime/hooks/guard_authority.py"
sys.path.insert(0, str(ROOT / ".ai/runtime/hooks"))
import guard_authority as GUARD


@pytest.fixture
def isolated_import(monkeypatch):
    """Provide temporary streams and arguments only while importing the boundary module."""
    from io import StringIO


    @contextlib.contextmanager
    def streams():
        with monkeypatch.context() as isolated:
            isolated.setattr(sys, "argv", ["fixture"])
            for name in ("stdin", "stdout", "stderr"):
                isolated.setattr(sys, name, StringIO())
            yield

    return streams


def test_staged_tree_fingerprint_tracks_ordered_paths_and_bytes(tmp_path, isolated_import, monkeypatch):
    """Exercise missing, empty, nested, renamed and edited inputs without staging a change."""
    monkeypatch.syspath_prepend(str(ROOT / ".ai/runtime/scripts"))
    with isolated_import():
        import approve_change as library_boundary
    root = tmp_path / "tree"
    assert library_boundary.tree_hash(root) is None
    root.mkdir()
    assert library_boundary.tree_hash(root) == hashlib.sha256(b"").hexdigest()[:16]
    for name in ("z", "a"):
        (root / name).mkdir()
    (root / "z" / "last").write_bytes(b"\xff")
    (root / "a" / "first").write_bytes(b"first")
    (root / "b").write_bytes(b"second")
    (root / "a-file").write_bytes(b"\x00")
    payload = b"a-file\x00bsecond" + str(Path("a/first")).encode() + b"first"
    payload += str(Path("z/last")).encode() + b"\xff"
    expected = hashlib.sha256(payload).hexdigest()[:16]
    assert library_boundary.tree_hash(root) == expected
    (root / "b").write_bytes(b"changed")
    assert library_boundary.tree_hash(root) != expected
    (root / "b").write_bytes(b"second")
    (root / "b").rename(root / "c")
    assert library_boundary.tree_hash(root) != expected


@pytest.mark.parametrize("incoming,outgoing", [(False, False), (False, True), (True, False), (True, True)])
def test_person_boundary_requires_both_terminal_streams_or_configured_hook(
        tmp_path, isolated_import, monkeypatch, incoming, outgoing):
    """Check only the channel decision against disposable terminal and settings fixtures."""
    from types import SimpleNamespace

    monkeypatch.syspath_prepend(str(ROOT / ".ai/runtime/scripts"))
    with isolated_import():
        import approve_change as library_boundary
    monkeypatch.setattr(library_boundary, "LIB", str(tmp_path / "library"))
    streams = SimpleNamespace(stdin=SimpleNamespace(isatty=lambda: incoming),
                              stdout=SimpleNamespace(isatty=lambda: outgoing), exit=sys.exit)
    monkeypatch.setattr(library_boundary, "sys", streams)
    settings = tmp_path / "settings.json"
    if incoming and outgoing:
        assert library_boundary.require_person() == "terminal"
        return
    with pytest.raises(SystemExit, match="no approval gate is active"):
        library_boundary.require_person()
    settings.write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="no approval gate is active"):
        library_boundary.require_person()
    settings.write_text(json.dumps({"hook": "guard_authority.py"}), encoding="utf-8")
    assert library_boundary.require_person() == "claude-code-approval-prompt"
    assert list(tmp_path.iterdir()) == [settings]


@pytest.mark.parametrize("provider,request_kind,expected", [
    ("claude", "ask", "ask"), ("codex", "ask", "deny"),
    ("claude", "deny", "deny"), ("codex", "deny", "deny"),
])
def test_decision_is_provider_specific_and_codex_fails_closed(
        provider, request_kind, expected, monkeypatch, capsys):
    """Only Claude can request interactive authority, and denial survives both providers."""
    monkeypatch.setattr(sys, "argv", ["hook", "--provider", provider])
    assert GUARD.decide(request_kind, "Synthetic review required.") == 0
    event = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert event["hookEventName"] == "PreToolUse"
    assert event["permissionDecision"] == expected
    assert "Synthetic review required." in event["permissionDecisionReason"]
    if provider == "codex" and request_kind == "ask":
        assert "manually" in event["permissionDecisionReason"]


class GuardAuthorityTests(unittest.TestCase):
    """Exercise the hook process using synthetic paths rather than filesystem access."""

    def _decision(self, tool, value):
        field = "command" if tool in ("Bash", "PowerShell", "exec_command") else "file_path"
        result = subprocess.run(
            [sys.executable, str(HOOK), "--provider", "codex"],
            input=json.dumps({"tool_name": tool, "tool_input": {field: value}}),
            text=True, capture_output=True, check=True,
        )
        return json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] if result.stdout else "allow"

    def test_documentation_and_component_lookalikes_are_allowed(self):
        for path in (f"docs/capabilities/{GUARD.KEY}.md", f"docs/{GUARD.KEY}/index.md",
                     f"/synthetic/.config/{GUARD.KEY}-backup/entry", f"/synthetic/my.config/{GUARD.KEY}/entry"):
            for tool in ("Bash", "PowerShell", "exec_command", "Read", "Write", "Edit", "MultiEdit", "NotebookEdit"):
                with self.subTest(path=path, tool=tool):
                    self.assertEqual("allow", self._decision(tool, path))

    def test_protected_directory_and_descendants_are_denied(self):
        for path in (f"~/.config/{GUARD.KEY}", f"/synthetic/.config/{GUARD.KEY}/entry",
                     f"C:\\synthetic\\.config\\{GUARD.KEY}\\entry", f".config/{GUARD.KEY}/"):
            for tool in ("Bash", "PowerShell", "exec_command", "Read", "Write", "Edit", "MultiEdit", "NotebookEdit"):
                with self.subTest(path=path, tool=tool):
                    self.assertEqual("deny", self._decision(tool, path))

    def test_shell_argument_boundaries_are_protected(self):
        for command in (f'cat "~/.config/{GUARD.KEY}"', f"cat ~/.config/{GUARD.KEY}; true",
                        f"cat ~/.config/{GUARD.KEY}|cat", f"KEY=~/.config/{GUARD.KEY}"):
            with self.subTest(command=command):
                self.assertEqual("deny", self._decision("Bash", command))

    def test_patch_command_examples_are_data_and_protected_patch_targets_are_denied(self):
        import io
        from unittest.mock import patch
        signing = ' '.join(('python3', 'operator_actions.py', 'sign', 'synthetic-request.json'))
        acceptance = ' '.join(('python3', 'fabric.py', 'review', 'synthetic', 'frag-1', '--layer', '0'))
        applying = ' '.join(('python3', 'fabric.py', 'lifecycle-apply', '--request', 'synthetic.json'))
        for command in (signing, acceptance, applying):
            edit = '\n'.join(('*** Begin Patch', '*** Update File: docs/reference/lifecycle.md', '@@', '+' + command, '*** End Patch'))
            for payload in (edit, {'command': edit}, {'patch': edit}, {'input': edit}):
                event = {'tool_name': 'apply_patch', 'tool_input': payload}
                with patch.object(sys, 'stdin', io.StringIO(json.dumps(event))), patch.object(sys, 'stdout', io.StringIO()) as output:
                    self.assertEqual(GUARD.main(), 0)
                    self.assertEqual(output.getvalue(), '')
            self.assertEqual(self._decision('exec_command', command), 'deny')
        for path in ('.fabric/case.jsonl', '.findings/review.jsonl', '.ai/jai-operator-trust.json', '/synthetic/.ai/jai-operator-trust.json',
                     '/synthetic/.config/' + GUARD.KEY + '/key'):
            edit = '\n'.join(('*** Begin Patch', '*** Update File: ' + path, '@@', '+data', '*** End Patch'))
            event = {'tool_name': 'apply_patch', 'tool_input': {'patch': edit}}
            with patch.object(sys, 'stdin', io.StringIO(json.dumps(event))), patch.object(sys, 'stdout', io.StringIO()) as output:
                self.assertEqual(GUARD.main(), 0)
                self.assertEqual(json.loads(output.getvalue())['hookSpecificOutput']['permissionDecision'], 'deny')

    def test_relative_and_absolute_trust_pin_edit_targets_are_denied(self):
        for path in ('.ai/jai-operator-trust.json', '/synthetic/.ai/jai-operator-trust.json'):
            for tool in ('Write', 'Edit', 'MultiEdit', 'NotebookEdit'):
                self.assertEqual(self._decision(tool, path), 'deny')

    def test_malformed_patch_fails_closed_and_cmd_alias_is_guarded(self):
        import io
        from unittest.mock import patch
        events = [
            {'tool_name': 'apply_patch', 'tool_input': {'patch': 'unstructured text'}},
            {'tool_name': 'exec_command', 'tool_input': {'cmd': ' '.join(('python3', 'operator_actions.py', 'sign', 'synthetic.json'))}}]
        for event in events:
            with patch.object(sys, 'stdin', io.StringIO(json.dumps(event))), patch.object(sys, 'stdout', io.StringIO()) as output:
                self.assertEqual(GUARD.main(), 0)
                self.assertEqual(json.loads(output.getvalue())['hookSpecificOutput']['permissionDecision'], 'deny')


if __name__ == "__main__":
    unittest.main()
