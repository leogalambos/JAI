# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Install-time provider projections preserve canonical runtime bindings."""
import copy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
import agent_runtime

spec = importlib.util.spec_from_file_location('tested_installer', ROOT / '.ai/setup/installer.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)
sys.path.insert(0, str(ROOT / '.ai/setup'))
import modular_export


def test_modular_export_checksum_identity_and_duplicate_rejection(tmp_path):
    """Validate the exact archive family and reject ambiguous checksum ownership."""
    family = 'jai-lite-modular-1.2.3-chatgpt'
    archive = 'jai-lite-modular-alpha-1.2.3-chatgpt'
    names = [family + '.catalogue.json', family + '.catalogue.md', archive + '.zip',
             archive + '.manifest.json', archive + '.envelope.json']
    checksums = tmp_path / (family + '.sha256')
    expected = {name: sha256(name.encode()).hexdigest() for name in names}
    raw = ''.join(f'{value}  {name}\n' for name, value in expected.items()).encode()
    assert modular_export.digest(archive.encode()) == sha256(archive.encode()).hexdigest()
    assert modular_export.checksum_entries(checksums, raw) == expected
    with pytest.raises(ValueError, match='checksum manifest'):
        modular_export.checksum_entries(checksums, raw + raw)
    with pytest.raises(ValueError, match='checksum manifest'):
        modular_export.checksum_entries(checksums, raw.replace(b'alpha', b'../alpha'))


def test_modular_export_dry_run_checks_collection_without_publishing(tmp_path, monkeypatch):
    """Exercise the real dry-run lock and planner, including unsupported native locking."""
    destination = tmp_path / 'new' / 'collection'
    if sys.platform == 'win32':
        with pytest.raises(ImportError, match='fcntl'):
            modular_export.export_collection(destination, {}, dry_run=True, atomic_write=installer.atomic_write)
        assert not destination.parent.exists()
        return
    from test_modular_export import fixture_files
    monkeypatch.syspath_prepend(str(ROOT / '.ai/setup/web'))
    files = fixture_files('alpha')
    with modular_export.export_lock(destination, dry_run=True) as locked:
        assert locked == destination
    planned = modular_export.export_collection(destination, files, dry_run=True, atomic_write=installer.atomic_write)
    assert planned == files
    assert not destination.parent.exists()


class InstallerProjectionTests(unittest.TestCase):
    def test_codex_sabsa_launcher_and_runtime_are_installed_together(self):
        registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            house, claude, codex = (base / name for name in ('house', 'claude', 'codex'))
            result = installer.desired_outputs(ROOT, ['codex', 'claude'], house, claude, codex, registry)
            outputs, modes = result
            assert result[1][str(house / 'tools/governed_sabsa_entry.py')] == 0o755
            for filename in ('governed_sabsa_entry.py', 'governed_codex_carrier.py'):
                relative = Path('tools') / filename
                entry = str(house / relative)
                self.assertEqual(outputs[entry], (ROOT / '.ai/runtime' / relative).read_bytes())
                self.assertEqual(modes[entry], 0o755)
            skill = str(codex / 'skills/workflow-sabsa/SKILL.md')
            self.assertIn(b'tools/governed_sabsa_entry.py --transport codex', outputs[skill])
            self.assertNotIn(str(codex / 'skills/workflow-layered/SKILL.md'), outputs)
            self.assertNotIn(str(claude / 'commands/layered.md'), outputs)

    def test_content_profile_bindings_preserved_without_permission_expansion(self):
        registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
        for name, shell in (('role-engineer', True), ('codebase-reviewer', False)):
            rendered = installer.render_claude_agent(ROOT / '.ai/agents' / (name + '.md'), registry).decode()
            tools = next(line for line in rendered.splitlines() if line.startswith('tools:'))
            self.assertEqual('Bash' in tools, shell)
        profile=json.loads((ROOT/'.ai/runtime/jai/profiles/content-profile.json').read_text())
        registry=json.loads((ROOT/'.ai/runtime/models/model-registry.json').read_text())
        for name in profile['agent_bindings']:
            contract=agent_runtime.contracts()[name]
            for provider in ('claude','codex'):
                expected=agent_runtime.provider_config(contract,provider)
                installed=installer.provider_contract_config(contract,provider,registry,profile)
                self.assertEqual(installed,expected)
                self.assertEqual(installed['content_profile_ref'],'jai/profiles/content-profile.json')
                self.assertFalse(installed['runtime_boundary']['live_verified'])
        unsafe=copy.deepcopy(profile)
        unsafe['agent_bindings']['role-author']={'workspace_write':True}
        with self.assertRaises(ValueError):
            installer.provider_contract_config(agent_runtime.contracts()['role-author'],'codex',registry,unsafe)

    def test_desired_outputs_preserve_exact_canonical_provider_contracts(self):
        contract = agent_runtime.contracts()['codebase-reviewer']
        registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            package = home / 'package'
            for section in ('runtime/agents', 'skills', 'agents', 'commands'):
                (package / '.ai' / section).mkdir(parents=True)
            (package/'.ai/runtime/schema').mkdir()
            (package/'.ai/runtime/schema/release-scope.schema.json').write_bytes((ROOT/'.ai/runtime/schema/release-scope.schema.json').read_bytes())
            (package/'RELEASE-SCOPE.json').write_bytes((ROOT/'RELEASE-SCOPE.json').read_bytes())
            (package / '.ai/runtime/agents/agent-contracts.json').write_text(json.dumps({'contracts': [contract]}))
            (package/'.ai/runtime/tools').mkdir()
            (package/'.ai/runtime/tools/runtime_service.py').write_text('raise RuntimeError("not shipped")')
            outputs, modes = installer.desired_outputs(package, {'codex', 'claude'}, home / 'house', home / 'claude', home / 'codex', registry)
            self.assertNotIn(str(home/'house/tools/runtime_service.py'),outputs)
            for provider in ('codex', 'claude'):
                path = str(home / 'house/providers' / provider / 'codebase-reviewer.json')
                expected = agent_runtime.provider_config(contract, provider)
                self.assertEqual(json.loads(outputs[path]), expected)
                self.assertEqual(modes[path], 0o644)
                self.assertFalse(Path(path).exists())
                actual = installer.provider_contract_config(contract, provider, registry)
                actual['jai']['profile'] = 'changed'
                self.assertEqual(contract['jai']['profile'], 'runtime')
            changed=json.loads((package/'RELEASE-SCOPE.json').read_text())
            name,revision=changed['scope'].rsplit('/',1)
            changed['scope']=name+'/'+str(int(revision)+1)
            (package/'RELEASE-SCOPE.json').write_text(json.dumps(changed))
            self.assertEqual(installer.provider_contract_config(contract,'codex',registry,scope_root=package)['runtime_boundary']['scope'],changed['scope'])

    def test_provider_contract_rejects_unsupported_provider_and_missing_binding(self):
        contract = copy.deepcopy(agent_runtime.contracts()['codebase-reviewer'])
        registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
        with self.assertRaises(ValueError):
            installer.provider_contract_config(contract, 'unknown', registry)
        del contract['jai']
        with self.assertRaises(ValueError):
            installer.provider_contract_config(contract, 'codex', registry)


class InstallerSafetyTests(unittest.TestCase):
    def test_atomic_files_backups_and_hashes_preserve_existing_content_on_failure(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / 'settings.json'
            installer.atomic_write(target, b'original', 0o600)
            self.assertEqual(installer.sha_file(target), installer.sha_bytes(b'original'))
            self.assertEqual(installer.sha_bytes(b''), 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855')
            self.assertIsNone(installer.sha_file(root / 'missing'))
            self.assertTrue(installer.backup_one(target, root / 'backup'))
            copies = list((root / 'backup').rglob('settings.json'))
            self.assertEqual([p.read_bytes() for p in copies], [b'original'])
            self.assertFalse(installer.backup_one(root / 'missing', root / 'backup'))
            with patch.object(installer.os, 'replace', side_effect=OSError('replace refused')):
                with self.assertRaises(OSError):
                    installer.atomic_write(target, b'changed')
            self.assertEqual(target.read_bytes(), b'original')
            self.assertEqual(list(root.glob('.settings.json.*')), [])
            (root / '__pycache__').mkdir()
            (root / '__pycache__/ignored.pyc').write_bytes(b'x')
            self.assertNotIn(root / '__pycache__/ignored.pyc', installer.files_under(root))
            self.assertEqual(installer.files_under(root / 'missing'), [])

    def test_frontmatter_rendering_keeps_role_tool_boundary_and_unicode(self):
        front, body = installer.split_frontmatter('---\nname: sample\ndescription: "Café"\n---\nBody')
        self.assertEqual(front, {'name': 'sample', 'description': 'Café'})
        self.assertEqual(body, 'Body')
        malformed = '---\nname: missing-close\nBody'
        self.assertEqual(installer.split_frontmatter(malformed), ({}, malformed))
        self.assertEqual(installer.split_frontmatter('Body'), ({}, 'Body'))
        rendered = installer.skill_doc('sample', 'Café', ' Body', 'skill', 'sample', 'Read').decode()
        self.assertIn('Source tool ceiling: `Read`', rendered)
        self.assertIn('Café', rendered)
        self.assertTrue(rendered.endswith('Body'))
        command = installer.skill_doc('workflow-sample', '', 'Body', 'command', 'sample').decode()
        self.assertIn('workflow command `/sample`', command)
        self.assertNotIn('Source tool ceiling', command)

    def test_deep_merge_and_placeholders_do_not_mutate_user_configuration(self):
        base = {'nested': {'keep': [1], 'change': 'old'}, 'value': 1}
        override = {'nested': {'change': 'new'}, 'value': [2]}
        merged = installer.deep_merge(base, override)
        merged['nested']['keep'].append(3)
        self.assertEqual(base['nested']['keep'], [1])
        self.assertEqual(merged['nested']['change'], 'new')
        self.assertEqual(installer.deep_merge([1], {'value': 2}), {'value': 2})
        data = {'path': '{AI_HOUSE}/bin', 'nested': ['{AI_HOUSE}', 5], 'flag': True}
        self.assertEqual(installer.render_placeholders(data, '/tmp/house'), {'path': '/tmp/house/bin', 'nested': ['/tmp/house', 5], 'flag': True})
        self.assertEqual(data['path'], '{AI_HOUSE}/bin')

    def test_registry_override_and_json_validation_fail_closed(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory)
            model_dir = package / '.ai/runtime/models'
            model_dir.mkdir(parents=True)
            registry = {'fallback_class': 'standard', 'workload_classes': {'standard': {}},
                        'providers': {p: {'classes': {'standard': {'model_selector': 'inherit'}}} for p in ('claude', 'codex')}}
            registry_path = model_dir / 'model-registry.json'
            registry_path.write_text(json.dumps(registry))
            override = package / 'override.json'
            override.write_text(json.dumps({'providers': {'codex': {'classes': {'standard': {'model_selector': 'chosen'}}}}}))
            with patch.dict(installer.os.environ, {}, clear=True):
                loaded, source = installer.load_model_registry(package, str(override))
            self.assertEqual(source, override)
            self.assertEqual(installer.model_selector(loaded, 'codex', 'standard'), 'chosen')
            mapping = installer.model_mapping(loaded, 'claude', 'standard')
            mapping['model_selector'] = 'mutated'
            self.assertEqual(loaded['providers']['claude']['classes']['standard']['model_selector'], 'inherit')
            with self.assertRaises(SystemExit):
                installer.model_mapping(loaded, 'missing', 'standard')
            default = {'list': []}
            fallback = installer.json_load(package / 'missing.json', default)
            fallback['list'].append('changed')
            self.assertEqual(default, {'list': []})
            override.write_text('broken-json')
            with self.assertRaises(SystemExit):
                installer.json_load(override, {})
            registry['fallback_class'] = 'absent'
            registry_path.write_text(json.dumps(registry))
            with self.assertRaises(SystemExit):
                installer.load_model_registry(package, str(package / 'missing.json'))

    def test_managed_json_roundtrip_removes_only_installer_owned_additions(self):
        user_hook = {'hooks': [{'command': 'user-check'}]}
        managed_hook = {'hooks': [{'command': 'managed-check'}]}
        original = {'permissions': {'allow': ['Read'], 'deny': ['Write']}, 'hooks': {'PreToolUse': [user_hook]}, 'custom': True}
        snippet = {'permissions': {'allow': ['Read', 'Edit']}, 'hooks': {'PreToolUse': [managed_hook]}}
        merged, added = installer.merge_snippet(original, snippet)
        self.assertEqual(merged['permissions']['allow'], ['Read', 'Edit'])
        self.assertEqual(added['permissions']['allow'], ['Edit'])
        self.assertEqual(installer.hook_cmds(managed_hook), {'managed-check'})
        self.assertEqual(installer.hook_cmds({'hooks': [None, {}, {'command': ''}]}), set())
        repeated, second = installer.merge_snippet(merged, snippet)
        self.assertEqual(repeated, merged)
        self.assertEqual(second, {'permissions': {}, 'hooks': {}})
        self.assertEqual(installer.remove_recorded_json(merged, added), original)
        self.assertEqual(original['permissions']['allow'], ['Read'])
        self.assertEqual(installer.remove_recorded_json({}, {}), {})

    def test_managed_hook_record_distinguishes_existing_command_with_different_matcher(self):
        user = {'matcher': 'Read', 'hooks': [{'command': 'same-command'}]}
        managed = {'matcher': 'Write', 'hooks': [{'command': 'same-command'}]}
        original = {'hooks': {'PreToolUse': [user]}}
        merged, record = installer.merge_snippet(original, {'hooks': {'PreToolUse': [managed]}})
        self.assertEqual(installer.remove_recorded_json(merged, record), original)

    def test_managed_blocks_keep_user_prose_and_replace_legacy_content(self):
        begin, end = '<managed>', '</managed>'
        first = installer.managed_block('User instructions', begin, end, 'owned')
        updated = installer.managed_block(first, begin, end, 'updated')
        self.assertTrue(updated.startswith('User instructions'))
        self.assertNotIn('\nowned\n', updated)
        self.assertEqual(installer.remove_block(updated, begin, end), 'User instructions\n')
        self.assertEqual(installer.remove_block('untouched', begin, end), 'untouched')
        self.assertEqual(installer.managed_block('', begin, end, 'owned'), '<managed>\nowned\n</managed>\n')
        legacy = installer.LEGACY_MARKERS[0] + '\nold\n' + installer.LEGACY_MARKERS[1] + '\nUser prose'
        converted = installer.managed_block(legacy, begin, end, 'new', legacy=True)
        self.assertIn('User prose', converted)
        self.assertNotIn(installer.LEGACY_MARKERS[0], converted)

    def test_package_validation_checks_identity_duplicates_and_actual_compilation(self):
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory)
            runtime = package / '.ai/runtime'
            runtime.mkdir(parents=True)
            installer.validate_package(package)
            skill = package / '.ai/skills/first/SKILL.md'
            skill.parent.mkdir(parents=True)
            skill.write_text('---\nname: first\ndescription: First role\n---\nBody')
            module = runtime / 'example.py'
            module.write_text('"""Temporary qualification fixture."""\nVALUE = 1\n')
            installer.validate_package(package)
            duplicate = package / '.ai/skills/second/SKILL.md'
            duplicate.parent.mkdir(parents=True)
            duplicate.write_text(skill.read_text())
            with self.assertRaisesRegex(SystemExit, 'duplicate skill names'):
                installer.validate_package(package)
            duplicate.write_text('Body without identity')
            with self.assertRaisesRegex(SystemExit, 'missing skill identity'):
                installer.validate_package(package)
            duplicate.write_text('---\nname: second\ndescription: Second role\n---\nBody')
            module.write_text('def invalid syntax\n')
            with self.assertRaisesRegex(SystemExit, 'python compile failed'):
                installer.validate_package(package)


def test_optional_discovery_prints_full_report_and_failure_streams(capsys):
    from unittest.mock import patch
    import subprocess
    report = {'capabilities': {'setup_notices': ['Optional renderer setup']},
              'tools': {'office': {'status': 'UNAVAILABLE', 'reason': 'TimeoutExpired'}},
              'environment': {'path': '/fixture/bin'}}
    with patch.object(installer.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, json.dumps(report), 'native warning')) as run:
        installer.optional_discovery(Path('/fixture/house'))
    output = capsys.readouterr().out
    assert 'TimeoutExpired' in output and '/fixture/bin' in output
    assert 'Optional renderer setup' in output and 'native warning' in output
    assert run.call_args.kwargs['timeout'] >= 125
    with patch.object(installer.subprocess, 'run', side_effect=subprocess.TimeoutExpired('configure', 150, output=b'partial JSON', stderr=b'load failure')):
        installer.optional_discovery(Path('/fixture/house'))
    output = capsys.readouterr().out
    assert 'TimeoutExpired' in output and 'partial JSON' in output and 'load failure' in output


def test_shell_installer_selects_explicit_python_and_preserves_path(tmp_path):
    import os
    import shutil
    import subprocess
    interpreter = tmp_path / 'selected python'
    interpreter.write_text('#!/bin/sh\nprintf "%s\\n" "$PATH" "$@"\nexit 23\n')
    interpreter.chmod(0o755)
    environment = dict(os.environ, JAI_PYTHON=str(interpreter), PATH='/fixture/bin:/usr/bin:/bin')
    result = subprocess.run([shutil.which('bash'), str(ROOT / 'install.sh'), '--dry-run'],
                            env=environment, capture_output=True, text=True)
    assert result.returncode == 23
    assert result.stdout.splitlines() == [environment['PATH'], str(ROOT / '.ai/setup/installer.py'), '--dry-run']


def test_bare_python_installs_without_third_party_packages_and_reports_runtime_dependency(tmp_path):
    import os
    import subprocess
    environment=dict(os.environ, HOME=str(tmp_path/'home'),
                     AI_IT_HOME=str(tmp_path/'home/.ai'),
                     AI_IT_HOUSE=str(tmp_path/'home/.ai/it-role-house'),
                     CODEX_HOME=str(tmp_path/'home/.codex'), CLAUDE_HOME=str(tmp_path/'home/.claude'),
                     PATH=os.defpath)
    command=[sys.executable,'-S',str(ROOT/'.ai/setup/installer.py'),'--codex-only']
    dry=subprocess.run([*command,'--dry-run'],env=environment,capture_output=True,text=True,timeout=30)
    assert dry.returncode==0, dry.stdout+dry.stderr
    assert 'nothing written' in dry.stdout
    assert 'Optional ChatGPT Work exports' not in dry.stdout
    assert not (tmp_path/'home').exists()
    installed=subprocess.run(command,env=environment,capture_output=True,text=True,timeout=150)
    assert installed.returncode==0, installed.stdout+installed.stderr
    assert (tmp_path/'home/.ai/it-role-house/install-state.json').is_file()
    assert 'Installation/update complete.' in installed.stdout
    assert 'Optional ChatGPT Work exports' in installed.stdout
    assert './install.sh --export-chatgpt-lite' in installed.stdout
    assert './install.sh --export-chatgpt-mcp-read-only' in installed.stdout
    if sys.platform != 'win32':
        assert str(tmp_path/'home/.ai/it-role-house/exports/chatgpt-lite') in installed.stdout
    assert not (tmp_path/'home/.ai/it-role-house/exports').exists()
    assert 'installation complete; runtime dependency jsonschema>=4.18,<5 is missing' in installed.stdout
    assert '"available": false' in installed.stdout
    assert 'Traceback' not in installed.stdout+installed.stderr
    assert '"no_site": true' in installed.stdout


@pytest.mark.parametrize('platform,ready,expected',[('darwin',False,True),('darwin',True,False),('linux',False,False),('win32',False,False)])
def test_runtime_setup_completion_limits_macos_venv_commands_to_missing_dependency(tmp_path,capsys,platform,ready,expected):
    from unittest.mock import patch
    capabilities={'runtime_dependencies':{'jsonschema':{'available':ready,'compatible':ready}}}
    with patch.object(installer.sys,'platform',platform), patch.object(installer.Path,'home',return_value=tmp_path/'home with space'):
        installer.runtime_setup_instructions(tmp_path/'house with space',capabilities)
    output=capsys.readouterr().out
    assert ('-m venv' in output)==expected
    if expected:
        assert "-m pip install 'jsonschema>=4.18,<5'" in output
        assert 'operator_actions.py' in output and 'configure --refresh' in output
        assert 'PATH=' in output and 'codex' in output and 'claude' in output
        assert 'does not persist' in output
    elif not ready:
        assert 'jsonschema>=4.18,<5' in output


@pytest.mark.parametrize('discovery',['success','doctor-unavailable','timeout'])
def test_main_prints_macos_runtime_setup_after_all_diagnostics_and_codex_notice(tmp_path,monkeypatch,capsys,discovery):
    import importlib.metadata
    import subprocess
    from unittest.mock import patch
    for key,value in {'HOME':tmp_path/'home with space','AI_IT_HOME':tmp_path/'home with space/.ai','AI_IT_HOUSE':tmp_path/'home with space/.ai/it-role-house','CODEX_HOME':tmp_path/'home with space/.codex','CLAUDE_HOME':tmp_path/'home with space/.claude'}.items():
        monkeypatch.setenv(key,str(value))
    real_run=subprocess.run
    def run(command,**kwargs):
        if 'configure' not in command:return real_run(command,**kwargs)
        if discovery=='timeout':raise subprocess.TimeoutExpired(command,150,stderr=b'optional renderer timeout')
        capabilities=({'runtime_dependencies':{'jsonschema':{'available':True,'compatible':False}}}
                      if discovery=='success' else {'status':'UNAVAILABLE','reason':'doctor failed'})
        return subprocess.CompletedProcess(command,0,json.dumps({'capabilities':capabilities,'tools':{}}),'')
    with patch.object(installer.sys,'argv',['installer.py','--codex-only']), patch.object(installer.sys,'platform','darwin'), patch.object(installer.subprocess,'run',side_effect=run), patch('importlib.util.find_spec',return_value=True), patch.object(importlib.metadata,'version',return_value='4.17.0'):
        assert installer.main()==0
    output=capsys.readouterr().out
    assert (tmp_path/'home with space/.ai/it-role-house/install-state.json').is_file()
    assert output.index('Runtime setup required:')>output.index('Codex: review/approve')
    assert output.index('Runtime setup required:')>output.index('Refresh optional capabilities with:')
    runtime_output, export_instructions = output.rsplit('\nOptional ChatGPT Work exports:', 1)
    assert runtime_output.rstrip().endswith('for GUI sessions, use an environment with the same PATH.')
    assert './install.sh --export-chatgpt-lite' in export_instructions
    assert './install.sh --export-chatgpt-mcp-read-only' in export_instructions
    assert "-m pip install 'jsonschema>=4.18,<5'" in output


@pytest.mark.parametrize('state',['unknown','ready'])
def test_main_uses_independent_runtime_observation_after_doctor_failure(tmp_path,monkeypatch,capsys,state):
    import subprocess
    from unittest.mock import patch
    for key,value in {'HOME':tmp_path/'home','AI_IT_HOME':tmp_path/'home/.ai','AI_IT_HOUSE':tmp_path/'home/.ai/it-role-house','CODEX_HOME':tmp_path/'home/.codex','CLAUDE_HOME':tmp_path/'home/.claude'}.items():
        monkeypatch.setenv(key,str(value))
    real_run=subprocess.run
    def run(command,**kwargs):
        if 'configure' in command:raise subprocess.TimeoutExpired(command,150)
        return real_run(command,**kwargs)
    observed={'status':state,'available':True if state=='ready' else None,'compatible':True if state=='ready' else None}
    with patch.object(installer.sys,'argv',['installer.py','--codex-only']), patch.object(installer.sys,'platform','darwin'), patch.object(installer.subprocess,'run',side_effect=run), patch.object(installer,'jsonschema_status',return_value=observed):
        assert installer.main()==0
    output=capsys.readouterr().out
    runtime_output, export_instructions = output.rsplit('\nOptional ChatGPT Work exports:', 1)
    assert './install.sh --export-chatgpt-lite' in export_instructions
    assert './install.sh --export-chatgpt-mcp-read-only' in export_instructions
    if state=='ready':
        assert '-m venv' not in output
        assert runtime_output.rstrip().endswith('Codex: review/approve the installed hook configuration in Codex before relying on enforcement.')
    else:
        assert output.index('Runtime readiness NOT VERIFIED:')>output.index('Codex: review/approve')
        assert 'Runtime setup required:' not in output
        assert 'does not mean the package is missing' in output
        assert output.index('verify first')<output.index('-m venv')
        assert runtime_output.rstrip().endswith('for GUI sessions, use an environment with the same PATH.')


@pytest.mark.parametrize('options,expected', [
    ([], {'force': False}),
    (['--force'], {'force': False}),
    (['--force-genkey'], {'force': True}),
    (['--dry-run', '--force-genkey'], {'force': True, 'dry_run': True}),
])
def test_operator_key_setup_uses_its_own_flag_and_respects_dry_run(tmp_path, monkeypatch, options, expected):
    """Installer flag wiring cannot turn managed-file force into key rotation."""
    calls = []
    monkeypatch.setattr(installer, 'validate_package', lambda package: None)
    monkeypatch.setattr(installer, 'load_model_registry', lambda *args: ({}, None))
    monkeypatch.setattr(installer, 'desired_outputs', lambda *args: ({}, {}))
    monkeypatch.setattr(installer, 'optional_discovery', lambda *args: None)
    monkeypatch.setattr(installer, 'runtime_setup_instructions', lambda *args: None)
    monkeypatch.setattr(installer, 'provision_operator_key', lambda **kwargs: calls.append(kwargs))
    for name in ('AI_IT_HOME', 'AI_IT_HOUSE', 'CLAUDE_HOME', 'CODEX_HOME'):
        monkeypatch.setenv(name, str(tmp_path / name))
    monkeypatch.setattr(sys, 'argv', ['installer.py', '--codex-only', '--no-hooks', '--no-codex-agents', *options])
    assert installer.main() == 0
    assert calls == [expected]


def test_upgrade_removes_only_managed_layered_entries(tmp_path, monkeypatch):
    """Retirement removes prior projections and preserves unmanaged local skills."""
    house, claude_home, codex_home = (tmp_path / name for name in ('house', 'claude', 'codex'))
    managed = [claude_home / 'commands/layered.md',
               codex_home / 'skills/workflow-layered/SKILL.md']
    destinations = [home / 'skills' for home in (house, claude_home, codex_home)]
    skill_files = ['SKILL.md', 'references/native-parent.md', 'references/domain-handoff.md']
    retired_skills = [destination / 'layered-justifiable-delivery' for destination in destinations]
    managed.extend(folder / filename for folder in retired_skills for filename in skill_files)
    local = codex_home / 'skills/local-recipe/SKILL.md'
    for path in [*managed, local]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('Previous installed content')
    (house / 'install-state.json').write_text(json.dumps({
        'schema': installer.SCHEMA, 'files': {str(path): installer.sha_file(path) for path in managed},
    }))
    for name, value in {'AI_IT_HOME': tmp_path, 'AI_IT_HOUSE': house,
                        'CLAUDE_HOME': claude_home, 'CODEX_HOME': codex_home}.items():
        monkeypatch.setenv(name, str(value))
    monkeypatch.setattr(installer, 'optional_discovery', lambda *args: None)
    monkeypatch.setattr(installer, 'runtime_setup_instructions', lambda *args: None)
    monkeypatch.setattr(installer, 'provision_operator_key', lambda **kwargs: None)
    monkeypatch.setattr(installer.sys, 'argv', [
        'installer.py', '--no-hooks', '--no-claude-md', '--no-codex-agents',
    ])
    assert installer.main() == 0
    assert all(not path.exists() for path in managed)
    assert all(not folder.exists() for folder in retired_skills)
    for destination in destinations:
        skill = destination / 'governed-sabsa'
        assert 'name: governed-sabsa' in (skill / 'SKILL.md').read_text()
        for filename in skill_files[1:]:
            assert (skill / filename).read_bytes() == (
                ROOT / '.ai/skills/governed-sabsa' / filename).read_bytes()
    assert local.read_text() == 'Previous installed content'
    assert (codex_home / 'skills/workflow-sabsa/SKILL.md').is_file()
    assert (claude_home / 'commands/sabsa.md').is_file()



def test_managed_same_bytes_mode_drift_converges_without_rewriting_content(tmp_path):
    """Actual dry-run preserves drift; apply fixes only mode and repeat is a no-op."""
    import os
    import shutil
    import subprocess
    package = tmp_path / 'package'
    for section in ('skills', 'agents', 'commands', 'setup', 'runtime/tools', 'runtime/schema', 'runtime/models'):
        (package / '.ai' / section).mkdir(parents=True, exist_ok=True)
    for relative in ('setup/installer.py', 'setup/managed_config.py', 'runtime/tools/schema_resolver.py',
                     'runtime/tools/runtime_dependencies.py', 'runtime/tools/operator_keys.py', 'runtime/tools/provider_projection.py',
                     'runtime/tools/guide_alias.py', 'runtime/schema/release-scope.schema.json',
                     'runtime/models/model-registry.json', 'runtime/VERSION'):
        shutil.copy2(ROOT / '.ai' / relative, package / '.ai' / relative)
    shutil.copy2(ROOT / 'RELEASE-SCOPE.json', package / 'RELEASE-SCOPE.json')
    (package / '.ai/VERSION').write_text('fixture-mode-convergence\n')
    sample = package / '.ai/runtime/tools/mode_probe.py'
    sample.write_text('"""Synthetic installer mode fixture, not an executable authority."""\nVALUE = 1\n')
    house = tmp_path / 'installed/house'
    environment = dict(os.environ, AI_IT_HOME=str(tmp_path / 'installed/ai'), AI_IT_HOUSE=str(house),
                       CLAUDE_HOME=str(tmp_path / 'installed/claude'), CODEX_HOME=str(tmp_path / 'installed/codex'))
    command = [sys.executable, str(package / '.ai/setup/installer.py'), '--codex-only',
               '--no-hooks', '--no-claude-md', '--no-codex-agents',
               '--model-config', str(package / '.ai/runtime/models/model-registry.json')]
    def install(*extra):
        result = subprocess.run(command + list(extra), env=environment, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stdout + result.stderr
        return result
    install()
    target = house / 'tools/mode_probe.py'
    target.chmod(0o644)
    def file_state(info):
        return (info.st_mode, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    original = target.stat()
    original_bytes = target.read_bytes()
    state_bytes = (house / 'install-state.json').read_bytes()
    dry = install('--dry-run')
    assert '1 mode-only' in dry.stdout
    assert file_state(target.stat()) == file_state(original) and target.read_bytes() == original_bytes
    assert (house / 'install-state.json').read_bytes() == state_bytes
    applied = install()
    repaired = target.stat()
    assert '1 mode-only' in applied.stdout and repaired.st_mode & 0o777 == 0o755
    assert (repaired.st_ino, repaired.st_mtime_ns) == (original.st_ino, original.st_mtime_ns)
    assert target.read_bytes() == original_bytes
    state = json.loads((house / 'install-state.json').read_text())
    backup = Path(state['backup_last']) / str(target).lstrip(os.sep)
    assert backup.read_bytes() == original_bytes and backup.stat().st_mode & 0o777 == 0o644
    unchanged = install()
    assert '0 mode-only' in unchanged.stdout
    assert file_state(target.stat()) == file_state(repaired) and target.read_bytes() == original_bytes


def test_infrastructure_guidance_matches_composed_native_role_references(tmp_path):
    from tools.compose_role_library import compose

    compilation = compose(ROOT)
    registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
    homes = [tmp_path / name for name in ('house', 'claude', 'codex')]
    outputs, _ = installer.desired_outputs(ROOT, ['claude', 'codex'], *homes, registry)
    guidance = json.loads((ROOT / '.ai/runtime/knowledge/infrastructure-role-guidance.json').read_text())
    assert {Path(path).stem for path in guidance['roles']} == {
        'application-architect', 'ci-cd-platform-engineer', 'cloud-architect', 'cloud-engineer',
        'cloud-security-engineer', 'data-architect', 'devops-engineer',
        'gitops-and-continuous-delivery-engineer', 'identity-and-access-management-architect',
        'infrastructure-as-code-engineer', 'network-architect', 'network-engineer',
        'security-architect', 'security-assurance-and-measurement-architect', 'security-engineer',
        'transformation-manager',
    }
    for path in guidance['roles']:
        slug = Path(path).stem
        assert outputs[str(homes[0] / path)] == compilation.instructions[slug]
        for home in homes[1:]:
            direct = outputs[str(home / path)]
            link = f'knowledge/direct/{slug}.md'
            assert direct.startswith((ROOT / '.ai' / path).read_bytes())
            assert link.encode() in direct
            index = outputs[str(home / Path(path).parent / link)]
            for reference in guidance['roles'][path]['references']:
                assert reference.encode() not in direct
                assert ('../' + reference.removeprefix('knowledge/')).encode() in index
    for path, text in guidance['references'].items():
        assert text.encode() == compilation.files['.ai/' + path]
        for home in homes:
            assert outputs[str(home / path)] == text.encode()
    for path in ('references/design-to-operational-readiness.md', 'references/production-change.md',
                 'references/dast-control-assurance.md', 'references/dast-methodology.md',
                 'references/specialist-workflows.md'):
        for home in homes:
            assert outputs[str(home / 'skills/it-role-workflows' / path)] == (
                ROOT / '.ai/skills/it-role-workflows' / path).read_bytes()


def test_specialist_workflow_guidance_is_discoverable_in_both_provider_projections(tmp_path):
    registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
    house, claude, codex = (tmp_path / name for name in ('house', 'claude', 'codex'))
    outputs, _ = installer.desired_outputs(ROOT, ['claude', 'codex'], house, claude, codex, registry)
    reference = 'references/specialist-workflows.md'
    guidance = (ROOT / 'docs/architecture/specialist-workflows.md').read_bytes()
    for provider in (claude, codex):
        skill = provider / 'skills/it-role-workflows'
        for relative_path in ('SKILL.md', reference):
            installed = skill / relative_path
            installed.parent.mkdir(parents=True, exist_ok=True)
            installed.write_bytes(outputs[str(installed)])
        assert f'({reference})'.encode() in (skill / 'SKILL.md').read_bytes()
        assert (skill / reference).read_bytes() == guidance


def test_specialist_role_guide_is_shared_by_installed_routers(tmp_path):
    registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
    house, claude, codex = (tmp_path / name for name in ('house', 'claude', 'codex'))
    outputs, _ = installer.desired_outputs(ROOT, ['claude', 'codex'], house, claude, codex, registry)
    guide = (ROOT / 'docs/architecture/specialist-roles.md').read_bytes()
    catalogue = house / 'roles.json'
    assert str(catalogue) in outputs
    assert outputs[str(catalogue.with_name('specialist-roles.md'))] == guide
    for router in (claude / 'agents/role-router.md',
                   codex / 'skills/agent-role-router/SKILL.md'):
        assert b'`specialist-roles.md` beside the installed `roles.json`' in outputs[str(router)]
        assert b'AI_IT_HOUSE' in outputs[str(router)]


def test_read_only_category_projections_leave_gate_validation_with_authorized_operator(tmp_path):
    registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
    house, claude, codex = (tmp_path / name for name in ('house', 'claude', 'codex'))
    outputs, _ = installer.desired_outputs(ROOT, ['claude', 'codex'], house, claude, codex, registry)
    for source in (ROOT / '.ai/skills').glob('it-roles-*/SKILL.md'):
        for home in (claude, codex):
            raw = outputs[str(home / 'skills' / source.parent.name / 'SKILL.md')]
            assert b'authorized parent or execution-capable operator verifies the gate block' in raw
            assert b'--skill references/<role>.md <gate-check-file>' in raw
            assert b'Answer in the response contract below, then verify' not in raw


def test_native_router_searches_compact_complete_discovery_rows(tmp_path):
    registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
    house, claude, codex = (tmp_path / name for name in ('house', 'claude', 'codex'))
    outputs, modes = installer.desired_outputs(ROOT, ['claude', 'codex'], house, claude, codex, registry)
    catalogue = json.loads(outputs[str(house / 'roles.json')])['roles']
    index = str(house / 'role-indexes/discovery.jsonl')
    raw = outputs[index]
    rows = [json.loads(line) for line in raw.splitlines()]
    fields = ('slug', 'name', 'category', 'category_index', 'archetype', 'aliases', 'mission',
              'primary_deliverables', 'tool_tier', 'operator_agent', 'path')
    assert rows == [{key: role[key] for key in fields} for role in sorted(catalogue, key=lambda row: row['slug'])]
    assert all(str(house / row['path']) in outputs for row in rows)
    assert modes[index] == 0o644
    assert b'role-indexes/discovery.jsonl\n' in outputs[str(house / 'MANIFEST')]
    for router in (claude / 'agents/role-router.md', codex / 'skills/agent-role-router/SKILL.md'):
        assert b'role-indexes/discovery.jsonl' in outputs[str(router)]
    for slug in ('qradar-siem-specialist', 'codebase-reviewer', 'penetration-tester-web-application'):
        matches = [line for line in raw.splitlines() if f'"slug":"{slug}"'.encode() in line]
        assert len(matches) == 1
        assert json.loads(matches[0])['slug'] == slug


def test_assessment_workflow_and_method_manifest_are_installed_for_both_providers(tmp_path):
    registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
    house, claude, codex = (tmp_path / name for name in ('house', 'claude', 'codex'))
    outputs, _ = installer.desired_outputs(ROOT, ['claude', 'codex'], house, claude, codex, registry)
    key = 'technical-security-evidence-assessment'
    workflows = json.loads(outputs[str(house / 'workflows.json')])['workflows']
    contract = next(row for row in workflows if row['key'] == key)
    assert [step['step'] for step in contract['steps']] == [1, 2, 3, 4]
    assert str(house / 'tools/technical_security_evidence.py') in outputs
    for provider in (claude, codex):
        skill = provider / 'skills/it-role-workflows'
        assert f'(references/{key}.md)'.encode() in outputs[str(skill / 'SKILL.md')]
        assert str(skill / f'references/{key}.md') in outputs
        assert str(skill / 'references/technical-security-evidence-methods.v1.json') in outputs


def test_all_composed_roles_are_installed_and_discoverable(tmp_path):
    """Exercise exact runtime capture and both provider projections for every specialist."""
    from tools.compose_role_library import compose
    from governed_native_provider import _packaged_role_context

    compilation = compose(ROOT)
    registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
    house, claude, codex = (tmp_path / name for name in ('house', 'claude', 'codex'))
    outputs, _ = installer.desired_outputs(ROOT, {'claude', 'codex'}, house, claude, codex, registry)
    role_rows = json.loads(outputs[str(house / 'roles.json')])['roles']
    assert role_rows == compilation.registry['roles']
    for destination, raw in outputs.items():
        path = Path(destination)
        if path.is_relative_to(house) and (path.suffix == '.md' or path.name == 'role-composition.json'):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    instructions = {row['slug']: outputs[str(house / row['path'])] for row in role_rows}
    assert instructions == compilation.instructions
    references, _ = _packaged_role_context(house, house / 'skills', role_rows, instructions)
    assert any(path.endswith('/qradar-source-evidence.md') for path in references['qradar-siem-specialist'])
    for row in role_rows:
        if 'inherited_outputs' in row:
            for provider_home in (claude, codex):
                assert outputs[str(provider_home / row['path'])]
                skill = provider_home / 'skills' / row['skill'] / 'SKILL.md'
                assert row['name'].encode() in outputs[str(skill)]
                assert ('references/' + row['slug'] + '.md').encode() in outputs[str(skill)]

                for section in compilation.manifest['roles'][row['slug']]['context_sections']:
                    raw = instructions[row['slug']]
                    block = raw[section['start']:section['end']]
                    direct = outputs[str(provider_home / row['path'])]
                    if not section['scope']:
                        assert block in direct
                        continue
                    reference = section['reference']
                    if reference is None:
                        reference = f'direct/{row["slug"]}/{section["id"]}.md'
                    else:
                        reference = reference.removeprefix('knowledge/')
                    knowledge = provider_home / Path(row['path']).parent / 'knowledge'
                    index = outputs[str(knowledge / 'direct' / f'{row["slug"]}.md')]
                    assert ('../' + reference).encode() in index
                    assert block not in direct
                    if section['reference'] is None:
                        assert outputs[str(knowledge / reference)] == block
