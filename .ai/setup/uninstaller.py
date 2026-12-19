#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Remove only AI IS/IT house outputs still matching the recorded install state."""
from __future__ import annotations
import argparse,json,os,re,shutil,sys,time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / 'web'))
from managed_config import hook_cmds as cmds, remove_recorded_json as remove_recorded
from distribution_naming import distribution_version

def sha(p):
 import hashlib
 try:
  h=hashlib.sha256()
  with open(p,'rb') as f:
   for c in iter(lambda:f.read(1024*1024),b''): h.update(c)
  return h.hexdigest()
 except OSError:return None

def atomic(path,text):
 import tempfile
 path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
 fd,tmp=tempfile.mkstemp(prefix='.'+path.name+'.',dir=str(path.parent))
 with os.fdopen(fd,'w',encoding='utf-8') as f:f.write(text)
 os.replace(tmp,path)

def load(p,default):
 try:return json.loads(Path(p).read_text(encoding='utf-8'))
 except FileNotFoundError:return default

def remove_block(text,b,e):
 if b not in text or e not in text:return text
 a,x=text.split(b,1);_,c=x.split(e,1)
 return (a.rstrip()+('\n\n' if a.strip() and c.strip() else '')+c.lstrip()).rstrip()+('\n' if a.strip() or c.strip() else '')

_MODULAR_PROFILE = 'JAI Lite Modular'
from modular_export import CHECKSUMS as _MODULAR_CHECKSUMS, checksum_entries as _modular_entries


def _remove_modular_export(destination, *, dry_run):
    """Clean every version/platform checksum collection while preserving conflicts."""
    from modular_export import _read, _recover, digest, export_lock

    try:
        if destination.is_symlink() or not destination.is_dir():
            raise ValueError('a real export directory with its checksum manifest is required')
        with export_lock(destination, dry_run=dry_run) as destination:
            _recover(destination, dry_run=dry_run)
            candidates = sorted(path for path in destination.iterdir() if _MODULAR_CHECKSUMS.fullmatch(path.name))
            if not candidates:
                raise ValueError('expected a versioned Modular export checksum manifest')
            collections = {}
            seen = set()
            for checksums in candidates:
                if checksums.is_symlink() or not checksums.is_file():
                    raise ValueError(f'a regular {checksums.name} file is required')
                entries = _modular_entries(checksums, _read(checksums, 1024 * 1024))
                if seen & entries.keys():
                    raise ValueError('conflicting Modular export ownership manifests')
                seen.update(entries)
                collections[checksums] = entries
            for checksums, entries in collections.items():
                modified = False
                for name, expected in entries.items():
                    path = destination / name
                    if not os.path.lexists(path):
                        continue
                    try:
                        verified = digest(_read(path)) == expected
                    except (OSError, ValueError):
                        verified = False
                    if not verified:
                        print(f'Preserving modified file: {path}')
                        modified = True
                        continue
                    print(f'{"Would remove" if dry_run else "Removing"}: {path}')
                    if not dry_run:
                        path.unlink(missing_ok=True)
                if not modified:
                    print(f'{"Would remove" if dry_run else "Removing"}: {checksums}')
                    if not dry_run:
                        checksums.unlink()
            if not dry_run and not any(destination.iterdir()):
                destination.rmdir()
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'{_MODULAR_PROFILE} export cleanup failed: {error}', file=sys.stderr)
        return 1
    return 0


def _read_export_checksums(checksums, profile):
    """Read the exact flat checksum layout for the selected export product."""
    if profile == _MODULAR_PROFILE:
        from modular_export import _read
        return [(digest, name) for name, digest in _modular_entries(checksums, _read(checksums, 1024 * 1024)).items()]
    limit = 1024
    with checksums.open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f'invalid {profile} export checksum manifest')
    pattern = r'([a-f0-9]{64})  ([a-z0-9.-]+)'
    rows = [re.fullmatch(pattern, line) for line in raw.decode('ascii').splitlines()]
    if not all(rows):
        raise ValueError(f'invalid {profile} export checksum manifest')
    entries = [(row[1], row[2]) for row in rows]
    names = {name for _, name in entries}
    family = {
        'Lite': 'lite-complete',
        'Read-only': 'read-only-mcp',
        'Persistent Workflow Management': 'persistent-workflow-management',
        'Governed Workflow Execution preview': 'governed-workflow-execution-preview',
        'Governed Workflow Execution': 'governed-workflow-execution',
    }[profile]
    archives = {name for name in names if distribution_version(family, name) is not None}
    if len(archives) != 1:
        raise ValueError(f'invalid {profile} export checksum manifest')
    archive = archives.pop()
    if profile == 'Lite':
        stem = archive.removesuffix('.zip')
        sidecars = {f'{stem}.manifest.json', f'{stem}.envelope.json'}
    else:
        sidecars = {'manifest.json', 'envelope.json', 'sbom.cdx.json'}
    if len(entries) != len(sidecars) + 1 or names != {archive, *sidecars}:
        raise ValueError(f'invalid {profile} export checksum manifest')
    return entries


def _remove_portable_export(destination, *, dry_run, profile):
    """Remove only unmodified, checksum-owned files from one profile's export."""
    if profile == _MODULAR_PROFILE:
        return _remove_modular_export(destination, dry_run=dry_run)
    try:
        if destination.is_symlink() or not destination.is_dir():
            raise ValueError('a real export directory with its checksum manifest is required')
        checksums = destination / 'SHA256SUMS'
        if checksums.is_symlink() or not checksums.is_file():
            raise ValueError(f'a regular {checksums.name} file is required')
        entries = _read_export_checksums(checksums, profile)
        modified = False
        for digest, name in entries:
            path = destination / name
            if not os.path.lexists(path):
                continue
            if path.is_symlink() or not path.is_file() or sha(path) != digest:
                print(f'Preserving modified file: {path}')
                modified = True
                continue
            print(f'{"Would remove" if dry_run else "Removing"}: {path}')
            if not dry_run:
                path.unlink(missing_ok=True)
        if not modified:
            print(f'{"Would remove" if dry_run else "Removing"}: {checksums}')
            if not dry_run:
                checksums.unlink()
                if not any(destination.iterdir()):
                    destination.rmdir()
    except (OSError, ValueError) as error:
        print(f'{profile} export cleanup failed: {error}', file=sys.stderr)
        return 1
    return 0


def main():
 """Remove recorded native outputs or clean up one explicitly selected portable export."""
 ap=argparse.ArgumentParser();ap.add_argument('--dry-run',action='store_true');ap.add_argument('--force',action='store_true');ap.add_argument('--remove-key',action='store_true')
 exports=ap.add_mutually_exclusive_group()
 exports.add_argument('--remove-chatgpt-lite-export',type=Path,metavar='DIRECTORY',
                      help='remove unchanged files owned by the selected Lite export checksum manifest')
 exports.add_argument('--remove-jai-lite-modular-export',type=Path,metavar='DIRECTORY',
                      help='remove unchanged files owned by the selected Modular export checksum manifest')
 exports.add_argument('--remove-chatgpt-mcp-read-only-export',dest='remove_chatgpt_mcp_b_read_export',
                      type=Path,metavar='DIRECTORY',
                      help='remove unchanged files listed in the read-only export checksum manifest')
 exports.add_argument('--remove-chatgpt-persistent-workflow-management-export',
                      type=Path,metavar='DIRECTORY',
                      help='remove unchanged files listed in the persistent workflow management export checksum manifest')
 exports.add_argument('--remove-jai-governed-workflow-execution-preview-export', type=Path, metavar='DIRECTORY',
                      help='remove unchanged files listed in the governed execution preview checksum manifest')
 exports.add_argument('--remove-jai-governed-workflow-execution-export', type=Path, metavar='DIRECTORY',
                      help='remove unchanged files listed in the governed execution candidate checksum manifest')
 modular_prefix='--remove-jai-'
 exports.add_argument(*(modular_prefix[:end] for end in range(len('--remove-j'), len(modular_prefix)+1)),
                      dest='remove_jai_lite_modular_export', type=Path, help=argparse.SUPPRESS)
 # Keep the prefixes that uniquely selected the earlier read-only option.
 read_export_prefix='--remove-chatgpt-mcp-'
 exports.add_argument('--remove-chatgpt-mcp-b-read-export',
                      *(read_export_prefix[:end] for end in range(len('--remove-chatgpt-m'), len(read_export_prefix)+1)),
                      dest='remove_chatgpt_mcp_b_read_export',
                      type=Path,help=argparse.SUPPRESS)
 # Shorter prefixes already overlapped --remove-key before B-read was added.
 shared_export_prefix='--remove-chatgpt-'
 exports.add_argument(*(shared_export_prefix[:end] for end in range(len('--remove-c'), len(shared_export_prefix)+1)),
                      dest='remove_chatgpt_lite_export',type=Path,help=argparse.SUPPRESS)
 a=ap.parse_args()
 for destination, flag, profile in (
     (a.remove_chatgpt_lite_export, '--remove-chatgpt-lite-export', 'Lite'),
     (a.remove_jai_lite_modular_export, '--remove-jai-lite-modular-export', _MODULAR_PROFILE),
     (a.remove_chatgpt_mcp_b_read_export, '--remove-chatgpt-mcp-read-only-export', 'Read-only'),
     (a.remove_chatgpt_persistent_workflow_management_export,
      '--remove-chatgpt-persistent-workflow-management-export', 'Persistent Workflow Management'),
     (a.remove_jai_governed_workflow_execution_preview_export,
      '--remove-jai-governed-workflow-execution-preview-export', 'Governed Workflow Execution preview'),
     (a.remove_jai_governed_workflow_execution_export,
      '--remove-jai-governed-workflow-execution-export', 'Governed Workflow Execution'),
 ):
  if destination is None:
   continue
  if a.force or a.remove_key:
   ap.error(f'{flag} accepts only --dry-run alongside the directory')
  return _remove_portable_export(destination, dry_run=a.dry_run, profile=profile)
 ai_home=Path(os.path.expanduser(os.environ.get('AI_IT_HOME','~/.ai'))).resolve(); house=Path(os.path.expanduser(os.environ.get('AI_IT_HOUSE',str(ai_home/'it-role-house')))).resolve(); statep=house/'install-state.json'
 if not statep.exists(): print(f'No install state at {statep}; nothing removed.');return 0
 st=load(statep,{}); files=st.get('files',{}); modified=[]; removable=[]
 for p,h in files.items():
  actual=sha(p)
  if actual is None:continue
  (removable if actual==h else modified).append(p)
 print(f"AI IS/IT house {st.get('version','?')} uninstall: {len(removable)} owned file(s), {len(modified)} locally modified managed file(s)")
 if modified:
  print('Locally modified managed files:')
  for p in modified[:40]:print('  '+p)
  if not a.force: print('They will be preserved. Use --force to back them up and remove them too.')
 if a.dry_run: print('Dry run: nothing written.');return 0
 ts=time.strftime('%Y%m%d-%H%M%S'); backup=ai_home/'backups'/('uninstall-'+ts)
 if a.force and modified:
  for ps in modified:
   p=Path(ps); dest=backup/Path(str(p).lstrip('/\\').replace(':','_'));dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
  print(f'Backed up modified managed files to {backup}')
  removable+=modified
 for ps in removable:
  try:Path(ps).unlink()
  except FileNotFoundError:pass
 # Exact mutable additions only.
 mut=st.get('mutable',{}); ch=Path(os.path.expanduser(os.environ.get('CLAUDE_HOME','~/.claude'))).resolve(); co=Path(os.path.expanduser(os.environ.get('CODEX_HOME','~/.codex'))).resolve()
 for p,key in ((ch/'settings.json','claude_settings'),(co/'hooks.json','codex_hooks')):
  if p.exists() and mut.get(key):
   cur=load(p,{});cur=remove_recorded(cur,mut[key]);atomic(p,json.dumps(cur,indent=2,ensure_ascii=False)+'\n')
 for p,key,b,e in ((ch/'CLAUDE.md','claude_md','<!-- BEGIN ai-it-house:claude -->','<!-- END ai-it-house:claude -->'),(co/'AGENTS.md','codex_agents','<!-- BEGIN ai-it-house:codex -->','<!-- END ai-it-house:codex -->')):
  if p.exists() and mut.get(key):
   old=p.read_text(encoding='utf-8');new=remove_block(old,b,e)
   if new.strip():atomic(p,new)
   else:p.unlink()
 if a.remove_key and st.get('key_created'):
  kp=Path(st['key_created'])
  try:kp.unlink();print('Removed package-created authority key.')
  except FileNotFoundError:pass
 # State last, then prune empty package-created directories only.
 try:statep.unlink()
 except FileNotFoundError:pass
 roots=[house,ch/'skills',ch/'agents',ch/'commands',co/'skills']
 for root in roots:
  if not root.exists():continue
  for d,dirs,fs in os.walk(root,topdown=False):
   try:
    if not os.listdir(d):os.rmdir(d)
   except OSError:pass
 print('Uninstall complete. User-created/untracked files were not removed.')
 return 0
if __name__=='__main__':raise SystemExit(main())
