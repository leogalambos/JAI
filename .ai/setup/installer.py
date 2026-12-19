#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Transactional installer/upgrader for the provider-neutral AI IS/IT house.

The package source is canonical under .ai/. Provider-facing Claude/Codex artefacts are
rendered from it. State records SHA-256 for every owned output so upgrades can distinguish
an untouched package file from a locally modified file. Nothing is overwritten or removed
on a conflict unless --force is explicit; forced changes are backed up first.
"""
from __future__ import annotations
import argparse, copy, hashlib, json, os, re, shlex, shutil, subprocess, sys, tempfile, time
from functools import partial
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime/tools'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from managed_config import hook_cmds, merge_snippet, remove_recorded_json
from schema_resolver import release_scope
from runtime_dependencies import jsonschema_status
from operator_keys import provision_operator_key
from guide_alias import GUIDE_ALIAS, GUIDE_SOURCE, guide_bytes
from provider_projection import (split_frontmatter, model_mapping, model_selector,
                                 skill_doc, render_claude_agent, render_codex_skill)

SCHEMA=1
LITE_EXPORT_PATH = Path('exports/chatgpt-lite')
MODULAR_EXPORT_PATH = Path('exports/jai-lite-modular')
SABSA_DRAFT_EXPORT_PATH = Path('exports/jai-sabsa-draft')
B_READ_EXPORT_PATH = Path('exports/chatgpt-mcp-b-read')
WORKFLOW_EXPORT_PATH = Path('exports/chatgpt-persistent-workflow-management')
GOVERNED_PREVIEW_EXPORT_PATH = Path('exports/jai-governed-workflow-execution-preview')
GOVERNED_EXPORT_PATH = Path('exports/jai-governed-workflow-execution')
MARKERS={
 "claude":("<!-- BEGIN ai-it-house:claude -->","<!-- END ai-it-house:claude -->"),
 "codex":("<!-- BEGIN ai-it-house:codex -->","<!-- END ai-it-house:codex -->"),
}
LEGACY_MARKERS=("<!-- BEGIN it-role-library -->","<!-- END it-role-library -->")


def sha_bytes(b): return hashlib.sha256(b).hexdigest()
def sha_file(p):
    try:
        h=hashlib.sha256()
        with open(p,'rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
        return h.hexdigest()
    except OSError: return None

def atomic_write(path,data,mode=None):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.'+path.name+'.',dir=str(path.parent))
    try:
        with os.fdopen(fd,'wb') as f: f.write(data)
        if mode is not None: os.chmod(tmp,mode)
        os.replace(tmp,path)
    except Exception:
        try: os.unlink(tmp)
        except OSError: pass
        raise

def backup_one(path, backup):
    path=Path(path)
    if not path.exists(): return False
    rel=Path(str(path).lstrip('/\\').replace(':','_'))
    dest=Path(backup)/rel; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(path,dest)
    return True

def files_under(root):
    root=Path(root)
    return sorted([p for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts])

def deep_merge(base,override):
    if not isinstance(base,dict) or not isinstance(override,dict): return copy.deepcopy(override)
    out=copy.deepcopy(base)
    for k,v in override.items():
        out[k]=deep_merge(out[k],v) if k in out and isinstance(out[k],dict) and isinstance(v,dict) else copy.deepcopy(v)
    return out

def load_model_registry(pkg,override=None):
    base=json_load(pkg/'.ai/runtime/models/model-registry.json',{})
    path=Path(os.path.expanduser(override)).resolve() if override else None
    if path is None:
        env=base.get('configuration',{}).get('override_environment','AI_HOUSE_MODEL_CONFIG')
        configured=os.environ.get(env) or base.get('configuration',{}).get('override_file_default')
        path=Path(os.path.expanduser(configured)).resolve() if configured else None
    reg=deep_merge(base,json_load(path,{}) if path and path.is_file() else {})
    classes=reg.get('workload_classes',{}); providers=reg.get('providers',{})
    if reg.get('fallback_class') not in classes: raise SystemExit('error: invalid model registry fallback_class')
    for provider,spec in providers.items():
        missing=set(classes)-set(spec.get('classes',{}))
        if missing: raise SystemExit(f'error: model registry provider {provider} missing classes {sorted(missing)}')
    for required in ('claude','codex'):
        if required not in providers: raise SystemExit(f'error: model registry missing provider {required}')
    return reg,path if path and path.is_file() else None

def provider_contract_config(contract,provider,registry,content_profile=None,scope_root=None):
    """Render a detached provider projection preserving canonical JAI obligations.

    Args:
        contract: Canonical AgentContract including its runtime JAI binding.
        provider: Supported adapter, codex or claude.
        registry: Effective install-time model routing registry.
        scope_root: Trusted package root; defaults to this installer package.
        content_profile: Optional canonical content-profile mapping from the
            package being installed. None reads this source package's mapping.
            Only recognized profile-reference metadata may extend the projection.
    Returns:
        Role-scoped, network-denied projection with the exact JAI binding.
        Authorized local QA can remain autonomous under the actual native sandbox;
        only unavailable execution needs an operator. Projection is not enforcement.
    Raises:
        ValueError: Unsupported provider or missing canonical JAI binding.
        SystemExit: Registry lacks the requested workload mapping.
    """
    if provider not in ('codex', 'claude') or not isinstance(contract.get('jai'), dict) or not contract['jai']:
        raise ValueError('supported provider and canonical JAI binding required')
    workload=contract.get('workload_class',registry.get('fallback_class','standard')); mapping=model_mapping(registry,provider,workload); selector=mapping['model_selector']
    common={'name':contract['id'],'provider':provider,'jai':copy.deepcopy(contract['jai']),'workload_class':workload,'selection_strategy':registry['providers'][provider].get('selection_strategy'),'strategy_scope':registry['providers'][provider].get('strategy_scope','project-internal'),'model_selector':selector}
    if content_profile is None:
        profile_path=Path(__file__).resolve().parents[1]/'runtime/jai/profiles/content-profile.json'
        content_profile=json.loads(profile_path.read_text(encoding='utf-8')) if profile_path.exists() else {}
    extensions=content_profile.get('agent_bindings',{}).get(contract['id'],{})
    if extensions:
        if extensions!={'content_profile_ref':'jai/profiles/content-profile.json'}:
            raise ValueError('unsupported or unsafe provider profile extension')
        common.update(copy.deepcopy(extensions))
    scope=release_scope(scope_root or Path(__file__).resolve().parents[2])
    common['runtime_boundary']={'scope':scope['scope'],'live_verified':False,
        'hardened_privileged_enabled':scope['hardened_privileged']['enabled'],'protected_resources':'deny',
        'git_authority':'human','enforcement':'effective-provider-sandbox-and-host'}
    if mapping.get('reasoning_effort'): common['reasoning_effort']=mapping['reasoning_effort']
    if mapping.get('fallbacks'): common['fallbacks']=copy.deepcopy(mapping['fallbacks'])
    author=bool(contract['mutation_allowed'])
    shell_allowed='Bash' in contract['allowed_tools'] and 'Bash' not in contract['denied_tools'] and (author or provider=='codex')
    permitted={'Read','Grep','Glob'}|({'Write','Edit'} if author else set())|({'Bash'} if shell_allowed else set())
    safe_tools=[tool for tool in contract['allowed_tools'] if tool in permitted and tool not in contract['denied_tools']]
    denied_tools=sorted(set(contract['denied_tools'])|{'Agent','WebFetch'}|(set() if shell_allowed else {'Bash','Shell'})|(set() if author else {'Write','Edit'}))
    common['local_execution']={'requires_effective_native_sandbox':True,'contract_is_host_enforcement':False,
        'reviewer_source_write':False,'qa_output':'only explicitly native-writable scratch; never widen source access',
        'shell_available':shell_allowed,'host_mount_isolation_required':True,'limitation':'Claude reviewer shell requires an independently established read-only boundary' if not author and provider=='claude' else 'Native settings must actually be loaded; no live confinement claim'}
    mode='workspace-write' if author else 'read-only'
    if provider=='codex':
        common.update({'sandbox_mode':mode,'workspace_write':author,'network':False,'allowed_tools':safe_tools,'denied_tools':denied_tools,'approval_required_for':contract.get('approval_required_for',[])})
        common['native_codex']={'model':selector if selector!='inherit' else 'inherit-session','model_reasoning_effort':mapping.get('reasoning_effort'),'sandbox_mode':mode,'approval_policy':'on-request'}
        return common
    common.update({'tools':safe_tools,'deny':denied_tools,'sandbox':{'mode':mode,'workspace_write':author,'network':False},'approval_required_for':contract.get('approval_required_for',[])})
    common['native_claude']={'model':selector,'effort':mapping.get('reasoning_effort'),'permissionMode':'default','allowedTools':safe_tools,'disallowedTools':denied_tools,'sandbox':{'enabled':True,'failIfUnavailable':True,'autoAllowBashIfSandboxed':False,'allowUnsandboxedCommands':False,'excludedCommands':[]}}
    return common

def render_placeholders(obj,ai_house):
    if isinstance(obj,str): return obj.replace('{AI_HOUSE}',str(ai_house))
    if isinstance(obj,list): return [render_placeholders(x,ai_house) for x in obj]
    if isinstance(obj,dict): return {k:render_placeholders(v,ai_house) for k,v in obj.items()}
    return obj

def json_load(path,default):
    try: return json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError: return copy.deepcopy(default)
    except json.JSONDecodeError as e: raise SystemExit(f"error: {path} is not valid JSON: {e}")

def managed_block(existing,begin,end,content,legacy=False):
    block=begin+'\n'+content.strip()+'\n'+end
    text=existing
    if legacy and LEGACY_MARKERS[0] in text and LEGACY_MARKERS[1] in text:
        a,b=text.split(LEGACY_MARKERS[0],1); _,c=b.split(LEGACY_MARKERS[1],1); text=(a+c).strip('\n')
    if begin in text and end in text:
        a,b=text.split(begin,1); _,c=b.split(end,1); return a+block+c
    if not text.strip(): return block+'\n'
    return text.rstrip()+"\n\n"+block+'\n'

def remove_block(text,begin,end):
    if begin not in text or end not in text: return text
    a,b=text.split(begin,1); _,c=b.split(end,1)
    return (a.rstrip()+('\n\n' if a.strip() and c.strip() else '')+c.lstrip()).rstrip()+('\n' if (a.strip() or c.strip()) else '')

def validate_package(pkg):
    errs=[]
    for p in (pkg/'.ai/skills').glob('*/SKILL.md'):
        fm,_=split_frontmatter(p.read_text(encoding='utf-8'))
        if not fm.get('name') or not fm.get('description'): errs.append(f"missing skill identity: {p}")
    names=[]
    for p in (pkg/'.ai/skills').glob('*/SKILL.md'):
        fm,_=split_frontmatter(p.read_text(encoding='utf-8')); names.append(fm.get('name'))
    if len(names)!=len(set(names)): errs.append('duplicate skill names')
    pys=[str(p) for p in files_under(pkg/'.ai/runtime') if p.suffix=='.py']
    if pys:
        r=subprocess.run([sys.executable,'-m','py_compile',*pys],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        if r.returncode: errs.append('python compile failed:\n'+r.stdout)
    if errs: raise SystemExit('error: package validation failed:\n  '+'\n  '.join(errs))

def _project_infrastructure_guidance(pkg, providers, ai_house, claude_home, codex_home, outputs, modes):
    """Apply compiled supplements only to owned, exact-baseline role references."""
    source = pkg / '.ai/runtime/knowledge/infrastructure-role-guidance.json'
    if not source.is_file():
        return
    guidance = json.loads(source.read_text(encoding='utf-8'))
    if (guidance.get('schema_version') != 1 or not isinstance(guidance.get('roles'), dict)
            or not isinstance(guidance.get('references'), dict)):
        raise ValueError('Invalid infrastructure role guidance schema')
    provider_homes = {'claude': claude_home, 'codex': codex_home}
    homes = [ai_house, *(provider_homes[provider] for provider in providers)]
    for relative, reference in guidance['references'].items():
        if (not re.fullmatch(r'skills/it-roles-[a-z0-9-]+/references/knowledge/(?:[a-z0-9-]+/)*[a-z0-9-]+\.md', relative)
                or not isinstance(reference, str) or not reference):
            raise ValueError('Invalid deferred infrastructure reference')
        for home in homes:
            destination = str(home / relative)
            if destination in outputs:
                raise ValueError(f'Deferred infrastructure reference collides with a packaged file: {relative}')
            outputs[destination] = reference.encode('utf-8')
            modes[destination] = 0o644
    for relative, overlay in guidance['roles'].items():
        if (not re.fullmatch(r'skills/it-roles-[a-z0-9-]+/references/[a-z0-9-]+\.md', relative)
                or not isinstance(overlay, dict) or set(overlay) - {'context_sections'} != {'baseline', 'supplement', 'references'}
                or not isinstance(overlay['supplement'], str) or not overlay['supplement']):
            raise ValueError('Invalid infrastructure role guidance entry')
        for home in homes:
            destination = str(home / relative)
            baseline = outputs.get(destination)
            if baseline is None or sha_bytes(baseline) != overlay['baseline']:
                raise ValueError(f'Infrastructure role baseline changed: {relative}')
            supplement = overlay['supplement'].encode('utf-8')
            if home == ai_house or not overlay.get('context_sections'):
                outputs[destination] = baseline + supplement
                continue
            # The provider-host role file is loaded outside JAI's scoped broker.
            # Publish a single discovery link there and keep exact runtime bytes in the house.
            role = Path(relative).stem
            index_name = f'knowledge/direct/{role}.md'
            index = Path(relative).parent / index_name
            index_destination = str(home / index)
            if index_destination in outputs:
                raise ValueError(f'Direct role knowledge index collides: {index}')
            outputs[index_destination] = (
                '# Task-specific professional knowledge\n\n'
                'Read a reference only if the assigned work needs its exact scope.\n\n'
                + '\n'.join(f'- [{Path(name).stem}](../{name.removeprefix("knowledge/")})'
                            for name in sorted(overlay['references']))
                + '\n'
            ).encode('utf-8')
            modes[index_destination] = 0o644
            outputs[destination] = baseline + (
                '\n\nIf the assignment needs technology-specific guidance, first consult '
                f'[the reference index]({index_name}).\n'
            ).encode('utf-8')


def _project_role_library(pkg, providers, ai_house, claude_home, codex_home, outputs, modes):
    """Install build-time composition into the runtime and enabled provider skills."""
    source = pkg / '.ai/setup/role-projection.json'
    if not source.is_file():
        if (pkg / '.ai/role-library').is_dir():
            raise ValueError('Missing packaged role projection. Rebuild the installation package.')
        _project_infrastructure_guidance(pkg, providers, ai_house, claude_home, codex_home, outputs, modes)
        return
    projection = json.loads(source.read_text(encoding='utf-8'))
    runtime_paths = {'roles.json', 'role-composition.json',
                     'role-indexes/by-role-slug.json', 'role-indexes/facets.json'}
    sections = ('runtime', 'skills', 'provider', 'discovery')
    if (not isinstance(projection, dict) or projection.get('schema_version') != 1
            or any(not isinstance(projection.get(section), dict) for section in sections)
            or set(projection['runtime']) != runtime_paths):
        raise ValueError('Invalid packaged role projection')
    for relative, value in projection['runtime'].items():
        destination = str(ai_house / relative)
        outputs[destination] = (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        modes[destination] = 0o644

    provider_homes = {'claude': claude_home, 'codex': codex_home}
    homes = [ai_house, *(provider_homes[provider] for provider in providers)]
    for home in homes:
        references = projection['skills']
        if home != ai_house:
            references = {**references, **projection['provider']}
        for relative, value in references.items():
            if (not isinstance(value, str)
                    or not re.fullmatch(r'skills/it-roles-[a-z0-9-]+/references/(?:[a-z0-9-]+/)*[a-z0-9-]+\.md', relative)):
                raise ValueError(f'Invalid packaged role reference path: {relative}')
            destination = str(home / relative)
            outputs[destination] = value.encode('utf-8')
            modes[destination] = 0o644
        for relative, links in projection['discovery'].items():
            if (not isinstance(links, list) or any(not isinstance(link, str) for link in links)
                    or not re.fullmatch(r'skills/it-roles-[a-z0-9-]+/SKILL\.md', relative)
                    or str(home / relative) not in outputs):
                raise ValueError(f'Invalid packaged role category path: {relative}')
            destination = str(home / relative)
            discovery = '\n\n## Specialist roles\n\n' + '\n'.join(links) + '\n'
            outputs[destination] += discovery.encode('utf-8')


def _project_role_discovery(ai_house, outputs, modes):
    # Derive search records from the effective installed registry, including composed roles.
    registry = outputs.get(str(ai_house / 'roles.json'))
    if registry is None:
        return
    fields = ('slug', 'name', 'category', 'category_index', 'archetype', 'aliases', 'mission',
              'primary_deliverables', 'tool_tier', 'operator_agent', 'path')
    rows = sorted(json.loads(registry)['roles'], key=lambda row: row['slug'])
    destination = str(ai_house / 'role-indexes/discovery.jsonl')
    outputs[destination] = ''.join(
        json.dumps({field: row[field] for field in fields}, ensure_ascii=False,
                   separators=(',', ':')) + '\n' for row in rows
    ).encode('utf-8')
    modes[destination] = 0o644


def desired_outputs(pkg,providers,ai_house,claude_home,codex_home,model_registry):
    """Prepare owned regular installation outputs from a valid source package.

    Args:
        pkg: Package root with its validated release scope and canonical sources.
        providers: Provider names whose native projections should be included.
        ai_house: Destination shared runtime directory, not written here.
        claude_home: Destination Claude directory, not written here.
        codex_home: Destination Codex directory, not written here.
        model_registry: Explicit effective model registry used for projections.
    Returns:
        Output bytes and modes keyed by destination path. GUIDE bytes always
        come from the canonical public page, including Git's Windows link stub.
    Raises:
        OSError, ValueError: Package sources, the GUIDE alias or release scope are invalid.
    """
    release_scope(pkg)  # Required before producing any installation output.
    out={}; modes={}
    # Shared runtime + canonical sources; setup source is not installed into the protected runtime.
    for section in ('runtime','skills','agents','commands'):
        root=pkg/'.ai'/section
        for p in files_under(root):
            rel=p.relative_to(root)
            if section=='runtime' and rel==Path('GUIDE.md'):
                continue
            if section=='runtime' and (rel.parts[0]=='deployments' or
                    (rel.parent==Path('tools') and rel.name in {
                        'runtime_security.py','runtime_linux.py','runtime_service.py',
                        'operator_approval.py','runtime_staging.py','runtime_qualification.py',
                        'git_operation.py'})):
                continue
            dest=ai_house/(rel if section=='runtime' else Path(section)/rel)
            out[str(dest)]=p.read_bytes()
            modes[str(dest)]=0o755 if p.suffix in ('.py','.sh') else 0o644
    if (pkg/GUIDE_SOURCE).is_file() or (pkg/GUIDE_ALIAS).exists() or (pkg/GUIDE_ALIAS).is_symlink():
        out[str(ai_house/'GUIDE.md')]=guide_bytes(pkg)
        modes[str(ai_house/'GUIDE.md')]=0o644
    out[str(ai_house/'RELEASE-SCOPE.json')]=(pkg/'RELEASE-SCOPE.json').read_bytes()
    modes[str(ai_house/'RELEASE-SCOPE.json')]=0o644
    # Install-time effective model routing and provider-native agent configs.
    effective=json.dumps(model_registry,indent=2,ensure_ascii=False)+'\n'
    out[str(ai_house/'models/effective-model-registry.json')]=effective.encode(); modes[str(ai_house/'models/effective-model-registry.json')]=0o644
    contracts=json_load(pkg/'.ai/runtime/agents/agent-contracts.json',{}).get('contracts',[])
    content_profile=json_load(pkg/'.ai/runtime/jai/profiles/content-profile.json',{})
    for contract in contracts:
        for provider in ('claude','codex'):
            dest=ai_house/'providers'/provider/(contract['id']+'.json')
            out[str(dest)]=(json.dumps(provider_contract_config(contract,provider,model_registry,content_profile,pkg),indent=2,ensure_ascii=False)+'\n').encode(); modes[str(dest)]=0o644
    if 'claude' in providers:
        for section in ('skills','agents','commands'):
            root=pkg/'.ai'/section
            for p in files_under(root):
                rel=p.relative_to(root)
                if section=='commands' and rel.as_posix() in {'profile.md','stats.md'}:
                    rel=Path('jai-'+rel.name)
                dest=claude_home/section/rel
                out[str(dest)]=render_claude_agent(p,model_registry) if section=='agents' and p.suffix=='.md' else p.read_bytes(); modes[str(dest)]=0o755 if p.suffix in ('.py','.sh') else 0o644
    if 'codex' in providers:
        for d in sorted((pkg/'.ai/skills').iterdir()):
            if d.is_dir() and (d/'SKILL.md').is_file():
                for p in files_under(d):
                    rel=p.relative_to(d); dest=codex_home/'skills'/d.name/rel
                    out[str(dest)]=render_codex_skill(p,'skill',d.name,model_registry) if rel.as_posix()=='SKILL.md' else p.read_bytes()
                    modes[str(dest)]=0o755 if p.suffix in ('.py','.sh') else 0o644
        for p in sorted((pkg/'.ai/agents').glob('*.md')):
            name=p.stem; dest=codex_home/'skills'/('agent-'+name)/'SKILL.md'
            out[str(dest)]=render_codex_skill(p,'agent',name,model_registry); modes[str(dest)]=0o644
        for p in sorted((pkg/'.ai/commands').glob('*.md')):
            name=p.stem; dest=codex_home/'skills'/('workflow-'+name)/'SKILL.md'
            out[str(dest)]=render_codex_skill(p,'command',name,model_registry); modes[str(dest)]=0o644
    _project_role_library(pkg, providers, ai_house, claude_home, codex_home, out, modes)
    _project_role_discovery(ai_house, out, modes)
    # Generated common manifest used by the live-tree guard.
    rels=[]
    for path in out:
        try: rels.append(str(Path(path).relative_to(ai_house)).replace(os.sep,'/'))
        except ValueError: pass
    manifest=(f"# ai-it-house package-owned common files; generated by installer\n"+'\n'.join(sorted(rels))+"\n").encode()
    out[str(ai_house/'MANIFEST')]=manifest; modes[str(ai_house/'MANIFEST')]=0o644
    return out,modes

def runtime_setup_instructions(ai_house, capabilities):
    """Print the final platform-appropriate runtime verification/setup block.

    Args:
        ai_house: Installed runtime path used in the exact refresh command.
        capabilities: Independent local observation with runtime_dependencies.jsonschema.
    Returns:
        None. Ready dependencies emit no redundant steps. Missing/incompatible
        dependencies receive setup advice; unknown status is explicitly not verified
        and asks for verification before optional setup. macOS receives quoted
        user-venv/provider PATH commands; other platforms receive concise notices.
        Does not execute or persist commands.
    """
    dependency=capabilities.get('runtime_dependencies',{}).get('jsonschema',{})
    if dependency.get('compatible') is True:return
    unknown=(dependency.get('status')=='unknown' or
             (dependency.get('available') is not False and dependency.get('compatible') is not False))
    if unknown:
        print('Runtime readiness NOT VERIFIED: the jsonschema>=4.18,<5 observation is unknown; this does not mean the package is missing. Verify with the selected interpreter before changing packages.')
    else:
        print('Runtime setup required: provide jsonschema>=4.18,<5 in the Python used by contract workflows, then refresh. Installation is complete; contract workflows are not ready yet.')
    if sys.platform!='darwin':return
    venv=Path.home()/'.venvs/jai';python=venv/'bin/python'
    if unknown:
        verify=[sys.executable,*(['-S'] if sys.flags.no_site else []),str(ai_house/'tools/operator_actions.py'),'configure','--refresh']
        print('macOS: verify first with this command:')
        print('  '+shlex.join(verify))
        print('Only if the runtime validator is missing or incompatible, use the optional setup below; a ready result needs no package changes.')
    commands=[[sys.executable,'-m','venv',str(venv)],
              [str(python),'-m','pip','install','jsonschema>=4.18,<5'],
              [str(python),str(ai_house/'tools/operator_actions.py'),'configure','--refresh']]
    print('macOS: run these commands in your terminal (only the runtime validator and its dependencies are installed):')
    for command in commands:print('  '+shlex.join(command))
    print('Then start a NEW provider session with that venv first on PATH (choose the provider you use):')
    for provider in ('codex','claude'):
        print('  PATH='+shlex.quote(str(venv/'bin'))+':"$PATH" '+provider)
    print('Provider python3 hooks inherit this PATH. JAI_PYTHON selects the installer only and does not persist a runtime interpreter. Do not move unrelated packages or edit .bash_profile; for GUI sessions, use an environment with the same PATH.')


def optional_discovery(ai_house):
    """Print advisory discovery and diagnostic data for the installed runtime.

    Args:
        ai_house: Installed runtime directory containing tools/operator_actions.py.
    Returns:
        None. Prints selected interpreter, PATH, complete capability JSON and any
        outer probe errors; never changes configuration or aborts installation.
        Each tool has ten seconds, doctor has 35, and the outer budget is 150.
    """
    refresh=[sys.executable,*(['-S'] if sys.flags.no_site else []),str(ai_house/'tools/operator_actions.py'),'configure','--refresh']
    print('Discovery environment: '+json.dumps({'python':sys.executable,
          'python_version':sys.version,'platform':sys.platform,
          'path':os.environ.get('PATH',''),'python_prefix':sys.prefix,
          'python_base_prefix':sys.base_prefix,'no_site':bool(sys.flags.no_site)},ensure_ascii=True))
    started=time.monotonic()
    try:
        probe=subprocess.run(refresh,capture_output=True,text=True,timeout=150)
        print('Discovery process: '+json.dumps({'command':refresh,'returncode':probe.returncode,
              'duration_seconds':round(time.monotonic()-started,3),'timeout_seconds':150}))
        if probe.stderr:print('Discovery stderr: '+json.dumps(probe.stderr,ensure_ascii=True))
        if probe.returncode:raise ValueError('configure exited with code '+str(probe.returncode))
        report=json.loads(probe.stdout)
        capabilities=report.get('capabilities',{})
        for label,key in [('Core workflows','base_workflow'),('HTML/PDF','html_pdf'),
                          ('Office visual QA','office_visual'),('Local L0','local_l0'),
                          ('Host confinement','host_provider_confinement'),
                          ('Privileged mutations','privileged_external_mutation')]:
            print(f'{label}: {capabilities.get(key,"UNAVAILABLE: optional discovery incomplete")}')
        for name,item in report.get('tools',{}).items():
            print(f'{name}: {item["status"]} (functional/sandbox readiness NOT VERIFIED)')
        for notice in capabilities.get('setup_notices',[]):print('Optional renderer: '+notice)
        print('Capability diagnostics (JSON; includes local paths; review before sharing):')
        print(json.dumps(report,indent=2,ensure_ascii=True))
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        print('Optional capability discovery unavailable; core installation remains complete.')
        detail={'type':type(exc).__name__,'message':str(exc),
                'duration_seconds':round(time.monotonic()-started,3),'timeout_seconds':150}
        for stream in ('stdout','stderr'):
            value=getattr(exc,stream,None)
            if value is None and 'probe' in locals():value=getattr(probe,stream,None)
            if isinstance(value,bytes):value=value.decode('utf-8',errors='replace')
            detail[stream]=(value or '')[:100000]
        print('Discovery failure: '+json.dumps(detail,ensure_ascii=True))
    print('Refresh optional capabilities with: '+(subprocess.list2cmdline(refresh) if os.name=='nt' else shlex.join(refresh)))


def _installation_homes():
    """Return the resolved common configuration home and installation house."""
    ai_home = Path(os.path.expanduser(os.environ.get('AI_IT_HOME', '~/.ai'))).resolve()
    ai_house = Path(os.path.expanduser(os.environ.get('AI_IT_HOUSE', str(ai_home / 'it-role-house')))).resolve()
    return ai_home, ai_house


def _build_lite_export(pkg):
    """Return the release version and managed files from the Lite builder."""
    from distribution_naming import distribution_filename
    from lite_package import build_lite

    package = build_lite(pkg)
    version = json.loads(package.manifest)['release']
    stem = distribution_filename('lite-complete', version).removesuffix('.zip')
    files = {
        stem + '.zip': package.archive,
        stem + '.manifest.json': package.manifest,
        stem + '.envelope.json': package.envelope,
    }
    files['SHA256SUMS'] = ''.join(
        f'{sha_bytes(data)}  {name}\n' for name, data in files.items()).encode('ascii')
    return version, files


def _build_mcp_export(pkg, *, profile, governed_candidate=False):
    """Return the release version and managed files for the selected MCP package."""
    from mcp_package import _filename, _sidecars, package_plan
    from packaging_archive import build

    plan, adapter, options = package_plan(pkg, profile=profile, governed_candidate=governed_candidate)
    package = build(plan, adapter, **options)
    name = _filename(adapter)
    return adapter.version, {name: package.archive, **_sidecars(package, adapter)}


def _build_sabsa_draft_export(pkg, *, target, development):
    """Return the version and verification files for a portable draft skill."""
    from sabsa_draft_package import build_export

    return build_export(pkg, development=development, targets=(target,))


def _export_packages(pkg, destination, *, dry_run, default_house, profile, slug, build, verify_staged,
                     host='ChatGPT Work'):
    """Build and stage one or more ZIPs and verification files as one export.

    Explicit destinations require an existing parent. An implicit destination
    stays within the resolved default_house and may need parent directories.
    The build callable returns the release version and managed file bytes for
    the selected profile. The host label is shown when supplied.
    When verify_staged is enabled, compare each staged file to the built bytes.
    Return two for an occupied destination, one for other failures, and zero on
    success. A dry run performs the build without creating directories.
    """
    created_parents = []
    published = False
    try:
        destination = destination.absolute()
        if os.path.lexists(destination):
            raise FileExistsError(destination)
        destination = destination.parent.resolve(strict=default_house is None) / destination.name
        if default_house is not None and not destination.is_relative_to(default_house):
            raise ValueError(f'default {profile} export must stay within {default_house}')
        if destination.is_relative_to(pkg) and destination.relative_to(pkg).parts[0] not in {
            'out', 'build', 'dist',
        }:
            raise ValueError('use a destination outside the source tree or under out/, build/ or dist/')
        missing_parents = []
        parent = destination.parent
        while not parent.is_dir():
            if default_house is None or os.path.lexists(parent):
                raise NotADirectoryError(parent)
            missing_parents.append(parent)
            parent = parent.parent

        web_path = str(pkg / '.ai/setup/web')
        sys.path.insert(0, web_path)
        try:
            version, files = build(pkg)
        finally:
            sys.path.remove(web_path)
        if not dry_run:
            for parent in reversed(missing_parents):
                try:
                    parent.mkdir(mode=0o700)
                except FileExistsError:
                    if not parent.is_dir():
                        raise NotADirectoryError(parent)
                else:
                    created_parents.append(parent)
            with tempfile.TemporaryDirectory(prefix=f'.jai-{slug.removeprefix("chatgpt-")}-',
                                             dir=destination.parent) as stage:
                staged = Path(stage) / destination.name
                staged.mkdir(mode=0o700)
                for name, data in files.items():
                    atomic_write(staged / name, data)
                if verify_staged:
                    for name, data in files.items():
                        if sha_file(staged / name) != sha_bytes(data):
                            raise ValueError(f'Checksum verification failed for {name}')
                # Reserve the name exclusively before the POSIX directory rename.
                destination.mkdir(mode=0o700)
                try:
                    staged.replace(destination)
                except BaseException:
                    destination.rmdir()
                    raise
                published = True
    except FileExistsError as error:
        print(f'{profile} export conflict: {error}. Use --export-{slug} DIRECTORY with a fresh directory.',
              file=sys.stderr)
        return 2
    except (ImportError, OSError, ValueError, RecursionError, subprocess.SubprocessError) as error:
        print(f'{profile} export failed: {error}', file=sys.stderr)
        return 1
    finally:
        if not published:
            for parent in reversed(created_parents):
                try:
                    parent.rmdir()
                except OSError:
                    pass

    print(' '.join(part for part in (host, profile, version) if part))
    if dry_run:
        print('Dry run: package built and validated; no export files written.')
    elif verify_staged:
        if 'SHA256SUMS' in files:
            print('Checksum verification passed for the ZIP, sidecars and SHA256SUMS.')
        else:
            print(f'Checksum verification passed for all staged {profile.removeprefix("JAI Lite ").removeprefix("JAI ")} export files.')
    else:
        print('Export complete.')
    for name in files:
        if name.endswith('.zip'):
            print(f'ZIP: {destination / name}')
    for name in files:
        if not name.endswith('.zip'):
            print(f'  {destination / name}')
    return 0


def _export_chatgpt_lite(pkg, destination, *, dry_run, default_house=None):
    """Build or preview a Work Lite export and print the private upload steps."""
    result = _export_packages(pkg, destination, dry_run=dry_run, default_house=default_house,
                              profile='Lite', slug='chatgpt-lite', build=_build_lite_export, verify_staged=False)
    if result == 0 and not dry_run:
        print('In an eligible ChatGPT Work workspace, open plugin management and upload the ZIP as a private plugin.')
        print('Keep the verification files locally, then select the jai-lite skill in ChatGPT Work.')
    return result


def _export_sabsa_draft(pkg, destination, *, dry_run, target, development, default_house=None):
    """Export the selected advisory draft layout using the common staged exporter."""
    if os.name != 'posix':
        print('JAI SABSA Draft export requires a POSIX filesystem. On Windows, use WSL.', file=sys.stderr)
        return 1
    result = _export_packages(pkg, destination, dry_run=dry_run, default_house=default_house,
                              profile='JAI SABSA Draft', slug='jai-sabsa-draft',
                              build=partial(_build_sabsa_draft_export, target=target, development=development),
                              verify_staged=True, host=None)
    if result == 0:
        print('DRAFT / INCOMPLETE — NOT GOVERNED')
        print('Use private plugin installation in ChatGPT Work.' if target == 'chatgpt' else
              'Use Claude custom skill installation where available; live interoperability remains unverified.')
    return result


def _export_lite_modular(pkg, destination, *, dry_run, modules, target, policy_path, default_house=None,
                         agent_mode=None, force=False):
    """Build and incrementally publish a thematic Modular skill and agent selection.

    Verified checksum-owned artifacts may be replaced; an unowned or modified
    artifact is a conflict. The destination collection is merged under a common
    export/cleanup lock, with changes staged and verified before publication.
    """
    if os.name != 'posix':
        print('JAI Lite Modular export requires a POSIX filesystem. On Windows, use WSL.', file=sys.stderr)
        return 1

    try:
        destination = destination.absolute()
        if default_house is not None and not destination.is_relative_to(default_house):
            raise ValueError(f'default JAI Lite Modular export must stay within {default_house}')
        if destination.is_relative_to(pkg) and (
            destination == pkg or destination.relative_to(pkg).parts[0] not in {'out', 'build', 'dist'}
        ):
            raise ValueError('use a destination outside the source tree or under out/, build/ or dist/')
        from modular_export import export_collection
        web_path = str(pkg / '.ai/setup/web')
        sys.path.insert(0, web_path)
        try:
            from lite_modular import build_export

            options = {'modules': modules, 'target': target, 'policy_path': policy_path}
            if agent_mode is not None:
                options['agent_mode'] = agent_mode
            version, files = build_export(pkg, **options)
            files = export_collection(destination, files, dry_run=dry_run, atomic_write=atomic_write, force=force)
        finally:
            sys.path.remove(web_path)
    except FileExistsError as error:
        print(f'JAI Lite Modular export conflict: {error}. Use --force for backed-up regular-file replacements or choose another destination.',
              file=sys.stderr)
        return 2
    except (ImportError, OSError, ValueError, KeyError, TypeError, RecursionError, subprocess.SubprocessError) as error:
        print(f'JAI Lite Modular export failed: {error}', file=sys.stderr)
        return 1
    print(f'JAI Lite Modular {version}')
    print('Dry run: package built and validated; no export files written.' if dry_run else
          'Checksum verification passed for all staged Modular export files.')
    catalogue = next(data for name, data in files.items() if name.endswith('.catalogue.json'))
    for row in json.loads(catalogue)['modules']:
        if row['capacity_warning']:
            print(f'Capacity warning: {row["archive"]} contains {row["members"]} ZIP members.')
    for name in sorted(files):
        print(f'{"ZIP: " if name.endswith(".zip") else "  "}{destination / name}')
    if not dry_run:
        print('See the generated catalogue for installation instructions.')
    return 0


def _export_chatgpt_mcp(pkg, destination, *, dry_run, profile, label, slug, guide, default_house=None,
                        governed_candidate=False):
    """Build or preview an unbound Work MCP distribution on a POSIX filesystem."""
    if profile == 'B1' and sys.platform != 'linux':
        print(f'{label} export requires Linux. On Windows, use WSL.', file=sys.stderr)
        return 1
    if os.name != 'posix':
        print(f'{label} export requires a POSIX filesystem. On Windows, use WSL.', file=sys.stderr)
        return 1
    result = _export_packages(pkg, destination, dry_run=dry_run, default_house=default_house,
                              profile=label, slug=slug, build=partial(_build_mcp_export, profile=profile,
                                  **({'governed_candidate': True} if governed_candidate else {})),
                              verify_staged=True, host=None if profile == 'B1' else 'ChatGPT Work')
    if result == 0:
        if governed_candidate:
            print('The unbound candidate cannot activate a deployment. Separate deployment admission is required.')
        elif profile == 'B1':
            print('The offline preview cannot be bound or activated.')
        else:
            print(f'The ZIP is unbound. See the JAI {guide} deployment guide for setup and binding.')
    return result


def main():
    """Install/update native providers or explicitly export a portable distribution.

    Returns:
        Zero after successful installation, export or dry run; two for output
        conflicts, and one for other export failures. Native same-byte mode
        drift is backed up and corrected without rewriting
        content; dry runs change neither bytes nor permissions. Uses sys.argv
        for installer options. Successful real installs print runtime setup and
        optional portable export instructions after provider notices.
        Operator-key setup requires an interactive confirmation; --force-genkey
        only offers backed-up replacement, independently of managed-file --force.
        Declined/unavailable key setup does not undo completed software installation.
    Raises:
        SystemExit: Invalid CLI options or package validation failure.
        OSError, ValueError: Required resources or managed outputs cannot be used.
    """
    ap=argparse.ArgumentParser(description='Install/update JAI for Claude Code and Codex or export a portable distribution')
    g=ap.add_mutually_exclusive_group(); g.add_argument('--claude-only',action='store_true'); g.add_argument('--codex-only',action='store_true')
    g.add_argument('--export-chatgpt-lite', nargs='?', default=argparse.SUPPRESS, type=Path,
                   metavar='DIRECTORY',
                   help='export a private Work Lite candidate to a fresh directory '
                        '(default: AI_IT_HOUSE/exports/chatgpt-lite). Supports --dry-run.')
    g.add_argument('--export-jai-lite-modular', nargs='?', default=argparse.SUPPRESS, type=Path,
                   metavar='DIRECTORY',
                   help='export or update thematic JAI Lite ZIPs in a directory '
                        '(default: AI_IT_HOUSE/exports/jai-lite-modular). Supports --dry-run.')
    g.add_argument('--export-jai-sabsa-draft', nargs='?', default=argparse.SUPPRESS, type=Path,
                   metavar='DIRECTORY', help='export a SABSA Draft skill to a fresh directory '
                        '(default: AI_IT_HOUSE/exports/jai-sabsa-draft). Supports --dry-run.')
    ap.add_argument('--sabsa-draft-target', choices=('chatgpt', 'claude'),
                    help='select the SABSA Draft platform (default: chatgpt)')
    ap.add_argument('--sabsa-draft-release-names', action='store_true',
                    help='use distribution filenames without the development marker; no publication authorization')
    ap.add_argument('--module', action='append', metavar='ID',
                    help='select a module for JAI Lite Modular export (repeatable, defaults to all modules)')
    ap.add_argument('--modular-target', choices=('chatgpt', 'claude', 'copilot', 'chatgpt-work', 'standalone-skill'),
                    help='select the Modular platform (default: chatgpt; historical selectors also accepted)')
    ap.add_argument('--modular-policy', type=Path, metavar='FILE', help='use a custom Modular packaging policy')
    ap.add_argument('--modular-agent', choices=('selected', 'recommended'),
                    help='also build a complete Copilot agent for selected modules, or all recommended agents')
    g.add_argument('--export-chatgpt-mcp-read-only', dest='export_chatgpt_mcp_b_read',
                   nargs='?', default=argparse.SUPPRESS, type=Path, metavar='DIRECTORY',
                   help='export a read-only ChatGPT Work package before connecting it to JAI. '
                        'Use a fresh directory. Supports --dry-run.')
    g.add_argument('--export-chatgpt-persistent-workflow-management',
                   nargs='?', default=argparse.SUPPRESS, type=Path, metavar='DIRECTORY',
                   help='export an unbound persistent workflow management package to a fresh directory '
                        '(default: AI_IT_HOUSE/exports/chatgpt-persistent-workflow-management). '
                        'Supports --dry-run.')
    g.add_argument('--export-jai-governed-workflow-execution-preview',
                   nargs='?', default=argparse.SUPPRESS, type=Path, metavar='DIRECTORY',
                   help='export a Linux offline preview with governed execution sources and no runtime tools. '
                        'Supports --dry-run.')
    g.add_argument('--export-jai-governed-workflow-execution',
                   nargs='?', default=argparse.SUPPRESS, type=Path, metavar='DIRECTORY',
                   help='export the unbound Linux governed workflow execution candidate. Supports --dry-run.')
    modular_prefix = '--export-jai-'
    g.add_argument(*(modular_prefix[:end] for end in range(len('--export-j'), len(modular_prefix) + 1)),
                   dest='export_jai_lite_modular', nargs='?', default=argparse.SUPPRESS, type=Path,
                   help=argparse.SUPPRESS)
    # Keep the prefixes that uniquely selected the earlier read-only option.
    read_export_prefix = '--export-chatgpt-mcp-'
    g.add_argument('--export-chatgpt-mcp-b-read',
                   *(read_export_prefix[:end] for end in range(len('--export-chatgpt-m'), len(read_export_prefix) + 1)),
                   dest='export_chatgpt_mcp_b_read',
                   nargs='?', default=argparse.SUPPRESS, type=Path, help=argparse.SUPPRESS)
    # Prefixes that previously selected Lite retain that meaning when both exports share them.
    shared_export_prefix = '--export-chatgpt-'
    g.add_argument(*(shared_export_prefix[:end] for end in range(3, len(shared_export_prefix) + 1)),
                   dest='export_chatgpt_lite', nargs='?', default=argparse.SUPPRESS, type=Path,
                   help=argparse.SUPPRESS)
    ap.add_argument('--dry-run',action='store_true',help='validate and report planned outputs without writing them'); ap.add_argument('--force',action='store_true',help='back up and replace locally modified/colliding managed files')
    ap.add_argument('--force-genkey',action='store_true',help='offer operator key replacement with confirmation and a private backup; never changes public trust')
    ap.add_argument('--no-claude-md',action='store_true'); ap.add_argument('--no-codex-agents',action='store_true'); ap.add_argument('--no-hooks',action='store_true'); ap.add_argument('--model-config',help='JSON override for provider/workload-class model routing')
    # These prefixes selected model-config before the Modular options were added.
    ap.add_argument('--m', '--mo', '--mod', dest='model_config', help=argparse.SUPPRESS)
    a=ap.parse_args()
    if not hasattr(a, 'export_jai_sabsa_draft') and (a.sabsa_draft_target is not None or a.sabsa_draft_release_names):
        ap.error('--sabsa-draft-target and --sabsa-draft-release-names require --export-jai-sabsa-draft')
    modular_selected = hasattr(a, 'export_jai_lite_modular')
    if not modular_selected and any(value is not None for value in (
        a.module, a.modular_target, a.modular_policy, a.modular_agent
    )):
        ap.error('--module, --modular-target, --modular-policy and --modular-agent require --export-jai-lite-modular')
    if a.modular_agent is not None and a.modular_target != 'copilot':
        ap.error('--modular-agent requires --modular-target copilot')
    if a.modular_agent == 'selected' and not a.module:
        ap.error('--modular-agent selected requires at least one --module')
    if a.modular_agent == 'recommended' and a.module:
        ap.error('--modular-agent recommended requires the complete module family')
    pkg=Path(__file__).resolve().parents[2]
    exports = (
        ('export_chatgpt_lite', '--export-chatgpt-lite', LITE_EXPORT_PATH, _export_chatgpt_lite),
        ('export_jai_lite_modular', '--export-jai-lite-modular', MODULAR_EXPORT_PATH,
         partial(_export_lite_modular, modules=tuple(a.module or ()), target=a.modular_target or 'chatgpt',
                 policy_path=a.modular_policy, agent_mode=a.modular_agent, force=a.force)),
        ('export_jai_sabsa_draft', '--export-jai-sabsa-draft', SABSA_DRAFT_EXPORT_PATH,
         partial(_export_sabsa_draft, target=a.sabsa_draft_target or 'chatgpt',
                 development=not a.sabsa_draft_release_names)),
        ('export_chatgpt_mcp_b_read', '--export-chatgpt-mcp-read-only', B_READ_EXPORT_PATH,
         partial(_export_chatgpt_mcp, profile='B-read', label='Read-only',
                 slug='chatgpt-mcp-read-only', guide='read-only')),
        ('export_chatgpt_persistent_workflow_management', '--export-chatgpt-persistent-workflow-management',
         WORKFLOW_EXPORT_PATH, partial(_export_chatgpt_mcp, profile='B0', label='Persistent Workflow Management',
                                       slug='chatgpt-persistent-workflow-management',
                                       guide='persistent workflow management')),
        ('export_jai_governed_workflow_execution_preview', '--export-jai-governed-workflow-execution-preview',
         GOVERNED_PREVIEW_EXPORT_PATH, partial(_export_chatgpt_mcp, profile='B1',
                                               label='JAI Governed Workflow Execution offline preview',
                                               slug='jai-governed-workflow-execution-preview', guide=None)),
        ('export_jai_governed_workflow_execution', '--export-jai-governed-workflow-execution',
         GOVERNED_EXPORT_PATH, partial(_export_chatgpt_mcp, profile='B1', governed_candidate=True,
                                      label='JAI Governed Workflow Execution candidate',
                                      slug='jai-governed-workflow-execution', guide=None)),
    )
    for selection, flag, default_path, export in exports:
        if not hasattr(a, selection):
            continue
        if any((a.force and not modular_selected, a.force_genkey, a.no_claude_md, a.no_codex_agents, a.no_hooks,
                a.model_config is not None)):
            message = ('cannot be used with native installation options' if modular_selected
                       else 'accepts only --dry-run alongside the destination')
            ap.error(f'{flag} {message}')
        destination = getattr(a, selection)
        if destination is not None:
            return export(pkg, destination, dry_run=a.dry_run)
        _, ai_house = _installation_homes()
        return export(pkg, ai_house / default_path, dry_run=a.dry_run, default_house=ai_house)
    validate_package(pkg)
    model_registry,model_config_source=load_model_registry(pkg,a.model_config)
    providers={'claude','codex'}
    if a.claude_only: providers={'claude'}
    if a.codex_only: providers={'codex'}
    home=Path(os.path.expanduser('~'))
    ai_home, ai_house = _installation_homes()
    claude_home=Path(os.path.expanduser(os.environ.get('CLAUDE_HOME','~/.claude'))).resolve()
    codex_home=Path(os.path.expanduser(os.environ.get('CODEX_HOME','~/.codex'))).resolve()
    state_path=ai_house/'install-state.json'
    state=json_load(state_path,{}) if state_path.exists() else {}
    oldfiles=state.get('files',{}) if state.get('schema')==SCHEMA else {}
    desired,modes=desired_outputs(pkg,providers,ai_house,claude_home,codex_home,model_registry)
    # Preserve outputs of a provider omitted in a partial update; partial install must not uninstall the other provider.
    for path,h in oldfiles.items():
        pp=Path(path)
        if ('claude' not in providers and str(pp).startswith(str(claude_home)+os.sep)) or ('codex' not in providers and str(pp).startswith(str(codex_home)+os.sep)):
            if pp.exists(): desired[path]=pp.read_bytes(); modes[path]=pp.stat().st_mode & 0o777
    conflicts=[]; add=[]; update=[]; same=[]; mode_only=[]
    for path,data in desired.items():
        actual=sha_file(path); want=sha_bytes(data); prior=oldfiles.get(path)
        if actual is None: add.append(path)
        elif actual==want:
            if Path(path).stat().st_mode & 0o777 != modes.get(path,0o644): mode_only.append(path)
            else: same.append(path)
        elif prior:
            if actual==prior: update.append(path)
            else: conflicts.append((path,'locally modified managed file'))
        else: conflicts.append((path,'pre-existing unowned file'))
    stale=[]
    for path,prior in oldfiles.items():
        if path in desired: continue
        actual=sha_file(path)
        if actual is None: continue
        if actual==prior: stale.append(path)
        else: conflicts.append((path,'locally modified obsolete managed file'))
    version=(pkg/'.ai/VERSION').read_text().strip()
    print(f"AI IS/IT house {version}: providers={','.join(sorted(providers))}")
    print(f"  model routing: {model_config_source if model_config_source else 'package defaults'}")
    print(f"  common {ai_house}\n  claude {claude_home}\n  codex  {codex_home}")
    print(f"  delta: {len(add)} new, {len(update)} changed, {len(mode_only)} mode-only, {len(same)} unchanged, {len(stale)} obsolete, {len(conflicts)} conflict(s)")
    if conflicts:
        print('\nConflicts:')
        for p,why in conflicts[:40]: print(f"  {why}: {p}")
        if not a.force:
            print('\nNothing was written. Re-run with --force to back up and replace/remove conflicting managed paths.')
            return 2
    if a.dry_run:
        provision_operator_key(force=a.force_genkey,dry_run=True)
        print('\nDry run: package validated; nothing written.')
        return 0
    ts=time.strftime('%Y%m%d-%H%M%S'); backup=ai_home/'backups'/ts
    touched=set(update+mode_only+stale+[p for p,_ in conflicts])
    if touched:
        for pstr in sorted(touched):
            backup_one(pstr, backup)
        print(f"  backup: {backup}")
    # Apply managed-file delta.
    conflict_paths={p for p,_ in conflicts}
    for path in stale:
        try: Path(path).unlink()
        except FileNotFoundError: pass
    for path,data in desired.items():
        if path in same: continue
        if path in mode_only:
            # Converge executable/read permissions without replacing unchanged
            # content or disturbing its inode and modification timestamp.
            Path(path).chmod(modes.get(path,0o644))
            continue
        atomic_write(path,data,modes.get(path,0o644))
    # Remove forced stale conflicts only if they are truly no longer desired.
    if a.force:
        for path,_ in conflicts:
            if path not in desired:
                try: Path(path).unlink()
                except FileNotFoundError: pass
    oldmutable=state.get('mutable',{}) if state.get('schema')==SCHEMA else {}
    newmutable={}
    # Claude settings merge.
    if 'claude' in providers:
        sp=claude_home/'settings.json'; cur=json_load(sp,{})
        if oldmutable.get('claude_settings'): cur=remove_recorded_json(cur,oldmutable['claude_settings'])
        if not a.no_hooks:
            snip=render_placeholders(json_load(pkg/'.ai/adapters/claude/settings.snippet.json',{}),ai_house); snip.pop('$comment',None)
            cur,rec=merge_snippet(cur,snip); newmutable['claude_settings']=rec
        elif oldmutable.get('claude_settings'): newmutable['claude_settings']={}
        newbytes=(json.dumps(cur,indent=2,ensure_ascii=False)+'\n').encode()
        if (sp.read_bytes() if sp.exists() else b'') != newbytes:
            backup_one(sp,backup); atomic_write(sp,newbytes,0o644)
        if not a.no_claude_md:
            mp=claude_home/'CLAUDE.md'; existing=mp.read_text(encoding='utf-8') if mp.exists() else ''
            b,e=MARKERS['claude']; content=(pkg/'.ai/adapters/claude/CLAUDE.snippet.md').read_text(encoding='utf-8')
            newbytes=managed_block(existing,b,e,content,legacy=True).encode()
            if (mp.read_bytes() if mp.exists() else b'') != newbytes:
                backup_one(mp,backup); atomic_write(mp,newbytes,0o644)
            newmutable['claude_md']=True
    else:
        for k,v in oldmutable.items():
            if k.startswith('claude_'): newmutable[k]=v
    # Codex hooks + AGENTS.
    if 'codex' in providers:
        hp=codex_home/'hooks.json'; cur=json_load(hp,{})
        if oldmutable.get('codex_hooks'): cur=remove_recorded_json(cur,oldmutable['codex_hooks'])
        if not a.no_hooks:
            snip=render_placeholders(json_load(pkg/'.ai/adapters/codex/hooks.snippet.json',{}),ai_house); snip.pop('$comment',None)
            cur,rec=merge_snippet(cur,snip); newmutable['codex_hooks']=rec
            newbytes=(json.dumps(cur,indent=2,ensure_ascii=False)+'\n').encode()
            if (hp.read_bytes() if hp.exists() else b'') != newbytes:
                backup_one(hp,backup); atomic_write(hp,newbytes,0o644)
        elif hp.exists():
            newbytes=(json.dumps(cur,indent=2,ensure_ascii=False)+'\n').encode()
            if hp.read_bytes()!=newbytes:
                backup_one(hp,backup); atomic_write(hp,newbytes,0o644)
        if not a.no_codex_agents:
            mp=codex_home/'AGENTS.md'; existing=mp.read_text(encoding='utf-8') if mp.exists() else ''
            b,e=MARKERS['codex']; content=(pkg/'.ai/adapters/codex/AGENTS.snippet.md').read_text(encoding='utf-8')
            newbytes=managed_block(existing,b,e,content).encode()
            if (mp.read_bytes() if mp.exists() else b'') != newbytes:
                backup_one(mp,backup); atomic_write(mp,newbytes,0o644)
            newmutable['codex_agents']=True
    else:
        for k,v in oldmutable.items():
            if k.startswith('codex_'): newmutable[k]=v
    # Prune empty directories left by obsolete managed outputs.
    prune_roots=[ai_house, claude_home/'it-role-library', claude_home/'skills', claude_home/'agents', claude_home/'commands', codex_home/'skills']
    for root in prune_roots:
        if not root.exists(): continue
        for dp,dirs,fs in os.walk(root,topdown=False):
            try:
                if not os.listdir(dp): os.rmdir(dp)
            except OSError:
                pass

    # Key material is not a managed software output or an enrollment grant.
    key_created=state.get('key_created')
    # State is last: if we fail earlier, old state continues to describe the previous owned hashes.
    newstate={
      'schema':SCHEMA,'version':version,'installed_at':ts,'providers':sorted(set(state.get('providers',[])) | providers),
      'files':{p:sha_bytes(d) for p,d in sorted(desired.items())},'mutable':newmutable,
      'key_created':key_created if key_created else None,'backup_last':str(backup) if backup.exists() else None
    }
    atomic_write(state_path,(json.dumps(newstate,indent=2,ensure_ascii=False)+'\n').encode(),0o600)
    print('\nInstallation/update complete.')
    try:
        provision_operator_key(force=a.force_genkey)
    except (OSError,ValueError,subprocess.SubprocessError) as error:
        print('Software installation is complete; operator signing key setup is unavailable: '+str(error),file=sys.stderr)
    optional_discovery(ai_house)
    if 'codex' in providers and not a.no_hooks:
        print('Codex: review/approve the installed hook configuration in Codex before relying on enforcement.')
    runtime_setup_instructions(ai_house,{'runtime_dependencies':{'jsonschema':jsonschema_status()}})
    print('\nOptional ChatGPT Work exports:')
    if os.name == 'nt':
        print('Run these commands from the JAI source directory in Windows Subsystem for Linux (WSL).')
    else:
        print('Run these commands from the JAI source directory.')
    print('  JAI Lite: ./install.sh --export-chatgpt-lite')
    print('  JAI Lite Modular: ./install.sh --export-jai-lite-modular')
    print('  JAI SABSA Draft: ./install.sh --export-jai-sabsa-draft --sabsa-draft-target chatgpt')
    print('  JAI with read-only access: ./install.sh --export-chatgpt-mcp-read-only')
    print('For dependencies and setup, see docs/getting-started/deployment-options.md.')
    print('The read-only package connects to a separately configured private JAI service.')
    if os.name != 'nt':
        print(f'Default Lite export: {ai_house / LITE_EXPORT_PATH}')
    return 0

if __name__=='__main__': raise SystemExit(main())
