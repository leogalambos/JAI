#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Shared canonical provider projections, used by installer and native runtime."""
from __future__ import annotations
import copy
import json
import re
from pathlib import Path

def split_frontmatter(text):
    """Return portable scalar frontmatter and the unchanged canonical body."""
    if not text.startswith('---\n'): return {},text
    end=text.find('\n---\n',4)
    if end<0: return {},text
    fm=text[4:end].splitlines(); d={}
    for line in fm:
        m=re.match(r'^([A-Za-z0-9_-]+):\s*(.*)$',line)
        if m: d[m.group(1)]=m.group(2).strip().strip('"')
    return d,text[end+5:]

def model_mapping(registry,provider,workload_class):
    """Copy the explicit captured provider/workload mapping; missing entries fail."""
    try: return copy.deepcopy(registry['providers'][provider]['classes'][workload_class])
    except KeyError as exc: raise SystemExit(f'error: no model mapping for {provider}/{workload_class}') from exc

def model_selector(registry,provider,workload_class):
    """Return the exact selector from the supplied registry, without ambient reads."""
    return model_mapping(registry,provider,workload_class)['model_selector']

def render_claude_agent(src,registry,*,workload_class=None,tool_ceiling=None):
    """Render declared author tools within the inherited native sandbox.

    Args:
        src: Canonical agent source file, preserving its behavioral body.
        registry: Trusted model routing configuration.
        workload_class: Explicit selected workload, otherwise canonical agent class.
        tool_ceiling: Optional common source tool intersection for this assignment.
    Returns:
        UTF-8 agent with role tools; Bash requires a source author/execute tier.
        Reviewer shell stays unavailable without a read-only host boundary.
        This does not
        replace host mount/network isolation or prove live provider enforcement.
    """
    text=Path(src).read_text(encoding='utf-8'); fm,_=split_frontmatter(text)
    workload=workload_class or fm.get('model_class',registry.get('fallback_class','standard')); selector=model_selector(registry,'claude',workload)
    line=re.compile(r'^model_class:\s*[^\n]+$',re.MULTILINE)
    replacement='' if selector=='inherit' else f'model: {selector}'
    effort=model_mapping(registry,'claude',workload).get('reasoning_effort')
    if effort:
        if effort not in {'low','medium','high','xhigh','max'}:
            raise ValueError('Unsupported Claude effort in agent projection')
        replacement += ('\n' if replacement else '') + f'effort: {effort}'
    text=line.sub(replacement,text)
    declared={tool.strip() for tool in fm.get('tools','').split(',')}
    permitted={'Read','Grep','Glob','Write','Edit'}|({'Bash'} if declared&{'Write','Edit'} else set())
    safe=[tool.strip() for tool in fm.get('tools','').split(',') if tool.strip() in permitted]
    if tool_ceiling is not None: safe=[tool for tool in safe if tool in tool_ceiling]
    text=re.sub(r'^tools:\s*[^\n]+$', 'tools: '+', '.join(safe), text, flags=re.MULTILINE)
    return text.encode()

def skill_doc(name,desc,body,source_kind,source_name,tools=''):
    """Render a source-preserving Codex skill with tool-ceiling guidance.

    Args:
        name: Native Codex skill identity.
        desc: Human-readable skill description, or an empty default request.
        body: Canonical behavioral text preserved in the projection.
        source_kind: Canonical agent, skill or command kind.
        source_name: Source identity; profile/stats have explicit Claude aliases.
        tools: Source tool ceiling rendered as guidance, never enforcement.
    Returns:
        UTF-8 Markdown skill bytes with portable identity frontmatter.
    """
    if source_kind=='command' and source_name in {'profile','stats'}:
        source_name='jai-'+source_name
    desc=desc or f"Universal AI IS/IT house {source_kind}: {source_name}."
    note=(f"> Rendered from the provider-neutral {source_kind} `{source_name}`. The canonical source is under "
          f"`~/.ai/it-role-house/{source_kind}s/`." if source_kind!='command' else
          f"> Rendered from provider-neutral workflow command `/{source_name}`. The canonical source is under `~/.ai/it-role-house/commands/`.")
    if tools:
        note += f"\n> Source tool ceiling: `{tools}`. This is behavioral guidance only: Codex skills do not enforce tools, mounts or network permissions. The effective native sandbox and host access controls enforce permissions; operator actions remain external."
    return f"---\nname: {name}\ndescription: {json.dumps(desc,ensure_ascii=False)}\n---\n\n{note}\n\n{body.lstrip()}".encode()

def render_codex_skill(src,kind,name,registry,*,workload_class=None,tool_ceiling=None):
    """Project canonical agent, skill or command bytes with explicit model policy.

    Args:
        src: Canonical UTF-8 source path.
        kind: Agent, skill or command projection kind.
        name: Stable source identity.
        registry: Explicit effective or captured model registry.
        workload_class: Explicit local selection, otherwise canonical agent class.
        tool_ceiling: Optional common assignment source tool intersection.
    Returns:
        UTF-8 Codex skill bytes preserving the canonical behavioral body.
    Raises:
        OSError, SystemExit: Source or required model mapping unavailable.
    """
    text=Path(src).read_text(encoding='utf-8')
    fm,body=split_frontmatter(text)
    if tool_ceiling is not None:
        for key in ('tools','allowed-tools'):
            if key in fm: fm[key]=', '.join(tool.strip() for tool in fm[key].split(',') if tool.strip() in tool_ceiling)
    if kind=='skill':
        # OpenAI skill frontmatter retains portable identity/description; provider-specific tool declarations stay in the canonical source.
        nm=fm.get('name',name); desc=fm.get('description',f"AI IS/IT house skill {nm}.")
        return skill_doc(nm,desc,body,'skill',name,fm.get('allowed-tools',''))
    if kind=='agent':
        nm='agent-'+name; desc=fm.get('description',f"Provider-neutral operator contract for {name}.")
        workload=workload_class or fm.get('model_class',registry.get('fallback_class','standard')); mapping=model_mapping(registry,'codex',workload); selector=mapping['model_selector']
        effort=mapping.get('reasoning_effort'); behaviour=('the active Codex/session model' if selector=='inherit' else f'the configured Codex model `{selector}`')
        fallbacks=', '.join(x.get('model_selector','?') for x in mapping.get('fallbacks',[])) or 'none'
        extra=(f"\n\n## Provider adaptation\n\nWorkload class: `{workload}`. Project-managed routing selects {behaviour}" + (f" with reasoning effort `{effort}`" if effort else '') + f". Ordered fallbacks: `{fallbacks}`. `selection_strategy` is an AI IT House policy label, not an OpenAI API enum. Change provider/model mappings in the model registry override; do not edit this generated skill.")
        return skill_doc(nm,desc,body+extra,'agent',name,fm.get('tools',''))
    nm='workflow-'+name; desc=fm.get('description',f"Provider-neutral workflow /{name}.")
    body=body.replace('$ARGUMENTS','the user-provided workflow arguments')
    if name == 'layered':
        body = ("""## Installed Codex entry

The Codex App Server carrier is the maintained launcher for this workflow. Resolve the installed Codex executable and use the installed common runtime. Prepare the private task file using the native-parent delivery intent procedure. Resolve the requested final product from the current workflow and registered catalogue before launching. The parent creates and passes the task file for direct and implicit layered activation from any profile. For a decision or actionable product, pass the private receiver acceptance criteria using --criteria FILE; retain the exact task in --task FILE. Identify the project files needed for the operator’s request and pass each one with --input FILE. Select only files in the authorised scope. Then run `tools/governed_codex_carrier.py --codex ABSOLUTE_EXECUTABLE --json start --home JOURNAL_DIRECTORY --engagement ID --work-item ID --task FILE` through Python. For a continuation use `--codex ABSOLUTE_EXECUTABLE --json resume --session LOCATOR`. For governed SABSA work include `--sabsa-row-mode deterministic` unless the operator selects another mode. Optional `--sabsa-row-modes FILE` and `--question-dependencies FILE` take exact operator-provided row overrides. Capture JSON stdout to private evidence or parse it internally. Show the operator only concise human-readable updates. The carrier defaults to three concurrent ready turns. Carry the machine-generated locator forward internally. For an operator-requested operational limit use --slice-ms or --slice-tokens at start or resume. On slice-paused ask for the next limit and resume the same locator only on instruction. A slice stops new dispatch and lets issued turns settle. If a governing local budget has also expired, follow its existing exact operator extension process before resuming. Resume launches a replacement App Server when necessary and reuses the existing Store. The operator supplies ordinary task text or asks to resume. Preserve the role boundaries and let the launcher own the App Server processes and relay. When the carrier publishes an operator_action of kind authenticated-host-launch, pause local execution. Ask the operator to run its exact command in an authenticated host terminal outside the current Codex sandbox. Keep the parent task active once the operator has launched the host. Use the installed carrier observe-host --session LOCATOR --wait-seconds 20 internally, repeating bounded waits while it reports active. An idle observation before the host has been seen active or confirmed started still awaits launch. Use carrier exit, an explicit stopping notice, or operator confirmation of termination to establish that the host has stopped. If observation returns a nonempty l0_notice, use the existing read-only human_handoff operation for the exact episode and scope. Verify that the dossier is still open, requires L0 and refers to the current package before presenting the requested decision, options and evidence. Remember the notice ID and use --after ID on later observations. Keep watching while the carrier is active, including after notifying L0. Only the human can provide authority. A read-only audit is a snapshot. Its complete status describes the audit. If it contains running work, report it as progress and continue observing. Audit the same engagement when the carrier stops and distinguish a final result, an operator gate and an interrupted attempt. Read the carrier_outcome returned after stop. Use its operator notices and the runtime checkpoint to identify any paused work budget and show the exact pending operator decision. If the outcome remains running after the lock was released, treat it as interrupted and reconcile before continuing. Keep the failed invocation and its evidence. The host launcher issues fresh work only when the current Store allows it. If worker controls are unavailable, report that observed boundary and preserve the journal.

""" + body)
    return skill_doc(nm,desc,body,'command',name,fm.get('allowed-tools',''))

