#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Typed human handoff data, constrained render helper and local attestations.

No daemon, shell evaluator, elevation, Git mutation or external-system executor.
Signing is an explicit host operator action with a key outside agent mounts.
"""
from __future__ import annotations
import argparse, base64, hashlib, json, os, re, shlex, stat, subprocess, sys, tempfile, time, uuid
from pathlib import Path
from contextlib import contextmanager

from runtime_dependencies import jsonschema_status
from operator_keys import default_private_key, openssl_executable

CRYPTO_ENV={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','OPENSSL_CONF':'/dev/null'}

PURPOSE_CAPABILITIES = {
    'render': 'render', 'dependency-install': 'dependency-install',
    'git-maintenance': 'git-maintenance', 'fabric-authorise': 'authorise',
    'fabric-review': 'accept', 'lifecycle-update': 'lifecycle-update',
    'delivery-change': 'lifecycle-update', 'delivery-accept': 'accept',
    'delivery-release': 'release',
}
KINDS=set(PURPOSE_CAPABILITIES)
ASSURANCE='LOCAL_OPERATOR_ATTESTATION'
GOVERNED_DECISIONS={'delivery-change','delivery-accept','delivery-release'}
GOVERNED_ACTIONS = {
    'delivery-change': frozenset({'continue', 'reformulate', 'reinstate', 'terminate',
                                  'speculate', 'resolve_escalation', 'exclude_content'}),
    'delivery-accept': frozenset({'accept'}),
    'delivery-release': frozenset({'release'}),
}

def canonical(value):
    """Encode finite, deterministic request/receipt data."""
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()

def sha(data):
    """Return an exact byte digest."""
    return hashlib.sha256(data).hexdigest()

def regular(path):
    """Read at most 32 MiB from a nonsymlink single-link regular file.

    Args:
        path: Exact input file; symbolic links in any path component are refused.
    Returns:
        Bytes from the captured descriptor size, provided the file remains stable.
    Raises:
        ValueError: The file is oversized, nonregular, linked or changes while read.
        OSError: Secure opening or reading fails.
    """
    return _regular_bytes(path,32*1024*1024)

def journal_snapshot(path):
    """Read one finite snapshot of an append-only journal's regular file.

    Args:
        path: Exact journal file with the same link and type restrictions as regular.
    Returns:
        Exactly its captured descriptor size in bytes. The cumulative journal has
        no material-file size cap; transaction and material bounds remain separate.
        Atomic replacement of the path does not change this open-file snapshot.
    Raises:
        ValueError: File type, links, short read or an in-place change prevents a snapshot.
        OSError: Secure opening or reading fails.
    """
    return _regular_bytes(path,None)

@contextmanager
def regular_descriptor(path, flags=os.O_RDONLY):
    """Open one regular single-link file without following any path component."""
    p = Path(path).absolute()
    if '..' in p.parts or not hasattr(os, 'O_NOFOLLOW') or os.open not in os.supports_dir_fd:
        raise ValueError('secure local file adapter unavailable or path traversal denied')
    directory = os.open(p.anchor, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in p.parts[1:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = child
        fd = os.open(p.name, flags | os.O_NOFOLLOW, 0o600, dir_fd=directory)
    finally:
        os.close(directory)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError('single-link regular file required')
        yield fd
    finally:
        os.close(fd)


def _regular_bytes(path, maximum):
    """Share secure descriptor opening with a resource-specific aggregate bound."""
    with regular_descriptor(path) as fd:
        info = os.fstat(fd)
        if maximum is not None and info.st_size > maximum:
            raise ValueError('bounded single-link regular file required')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(info.st_size)
        after = os.fstat(fd)
        if len(raw) != info.st_size or (after.st_size, after.st_mtime_ns) != (info.st_size, info.st_mtime_ns):
            raise ValueError('regular file changed while reading')
        return raw


def request(kind,purpose,source,target,parameters,permissions='normal user',risk='local output only',ttl=1800,
            *, deadline=None):
    """Create immutable typed handoff data without granting execution authority.

    Args:
        kind: Exact operation identifier.
        purpose: Human-readable purpose.
        source: Exact review file whose bytes are bound to the request.
        target: Target locator for the typed operation.
        parameters: Operation-specific commitments.
        permissions: Human-readable permission summary.
        risk: Human-readable risk summary.
        ttl: Requested lifetime in seconds, between 1 and 3600.
        deadline: Optional absolute Unix time in seconds limiting the lifetime.
    Returns:
        Closed version 1 operator request with its canonical hash.
    Raises:
        ValueError, OSError: Unsupported operation, expired deadline or invalid source.
    """
    if kind not in KINDS or not 1<=ttl<=3600:raise ValueError('unsupported operation or lifetime')
    p=Path(source).absolute();now=time.time()
    expires = now + ttl if deadline is None else min(now + ttl, deadline)
    if expires <= now:
        raise ValueError('operator request deadline expired')
    value={'schema_version':1,'request_id':str(uuid.uuid4()),'kind':kind,'purpose':purpose,
        'source':{'path':str(p),'sha256':sha(regular(p))},'target':str(target),'parameters':parameters,
        'permissions':permissions,'risk':risk,'created_at':now,'expires_at':expires}
    value['request_hash']=sha(canonical(value));return value

def validate(value,live=True):
    """Validate exact schema, digest and bounded lifetime; unknown operations deny."""
    keys={'schema_version','request_id','kind','purpose','source','target','parameters','permissions','risk','created_at','expires_at','request_hash'}
    if not isinstance(value,dict) or set(value)!=keys or value['schema_version']!=1 or value['kind'] not in KINDS:raise ValueError('invalid operator request')
    if str(uuid.UUID(value['request_id']))!=value['request_id']:raise ValueError('invalid request identity')
    body=dict(value);body.pop('request_hash')
    if sha(canonical(body))!=value['request_hash']:raise ValueError('request modified')
    if not 0<value['expires_at']-value['created_at']<=3600:raise ValueError('invalid lifetime')
    if live and not value['created_at']-5<=time.time()<value['expires_at']:raise ValueError('request expired or not yet valid')
    return value

def operation_plan(agent_id,effect,target,workspace,*,sandbox='unknown',observed_error='',trust='approved-project',qa_output=None):
    """Describe an execution route, never grant permissions or execute a command.

    Args:
        agent_id: Registered actor contract; lookup is not caller authentication.
        effect: Known semantic effect, not an executable-name allowlist.
        target: Exact resource; local effects must remain inside workspace.
        workspace: Owner-authorized project root, not a sandbox configuration.
        sandbox: Observed available/blocked/provider-requested, or unknown to try.
        observed_error: Required actual evidence for a blocked/provider request.
        trust: Approved project or untrusted input; never an OS trust credential.
        qa_output: Optional explicitly native-writable diagnostic output location.
    Returns:
        Advisory route A/B/C, separate D authority requirement, or DENIED.
        Native containment remains mandatory and is not established by this data.
    """
    result={'schema_version':1,'agent_id':agent_id,'effect':effect,'execution_route':None,'formal_l0_required':False,'state':'DENIED','reason':'unknown actor/effect or unsupported mutation','host_verified':False}
    try:
        import agent_runtime
        contracts=agent_runtime.contracts();actor=contracts.get(agent_id)
    except (ImportError,OSError,ValueError,KeyError):return {**result,'reason':'required role/contract validation unavailable'}
    if actor is None or effect not in {'read','local-qa','workspace-edit','system-install','owner-git','formal-decision'}:return result
    if effect=='formal-decision':return {**result,'execution_route':'C','formal_l0_required':True,'state':'FORMAL_L0_REQUIRED','reason':'External signed exact-state decision required; never agent self-approval'}
    if effect=='system-install':return {**result,'execution_route':'C','state':'OPERATOR_ACTION_REQUIRED','reason':'System installation is an independent host operator action, not automatically L0'}
    root=Path(workspace).resolve();path=Path(target).absolute()
    if not path.resolve().is_relative_to(root) or '..' in path.parts:return {**result,'reason':'target outside authorized workspace'}
    if any(p.is_symlink() for p in [path,*path.parents] if p!=root.parent):return {**result,'reason':'ambiguous symlink target'}
    protected={'.git','.ssh','.gnupg','.codex','.claude','policy','policies','approvals','keys','secrets','.fabric','.findings'}
    if set(path.relative_to(root).parts)&{'.ssh','.gnupg','keys','secrets'} or path.name in {'.env','auth.json'}:return {**result,'reason':'credential/private resource is not an ordinary workspace target'}
    if effect in {'workspace-edit','local-qa'} and set(path.relative_to(root).parts)&protected:return {**result,'reason':'protected target; operator execution is not an override'}
    if effect=='owner-git':return {**result,'execution_route':'C','state':'OPERATOR_ACTION_REQUIRED','reason':'Owner-controlled Git; no agent metadata-write or release authorization grant'}
    operation='write' if effect=='workspace-edit' else 'validate' if effect=='local-qa' else 'read'
    allowed,reason=agent_runtime.authorize(actor,operation,'Bash' if effect=='local-qa' else None)
    if not allowed:return {**result,'reason':reason}
    if qa_output is not None:
        output=Path(qa_output).absolute()
        if any(p.is_symlink() for p in [output,*output.parents] if p!=root.parent):return {**result,'reason':'ambiguous QA output symlink'}
        scoped=output.resolve().is_relative_to(root/'build') if output.resolve().is_relative_to(root) else output.resolve().is_relative_to(Path(tempfile.gettempdir()))
        if not scoped or set(output.parts)&protected:return {**result,'reason':'QA output is not scoped build/temporary evidence'}
    if trust!='approved-project':return {**result,'execution_route':'C','state':'OPERATOR_ACTION_REQUIRED','reason':'Untrusted input needs separate containment/review; do not run active content as ordinary local QA'}
    if sandbox not in {'unknown','available','blocked','provider-requested'}:return {**result,'reason':'unknown effective sandbox status'}
    if sandbox in {'blocked','provider-requested'}:
        if not observed_error:raise ValueError('observed denial/provider requirement required; do not invent one')
        return {**result,'execution_route':'B' if sandbox=='provider-requested' else 'C','state':'PROVIDER_APPROVAL_REQUIRED' if sandbox=='provider-requested' else 'OPERATOR_ACTION_REQUIRED','reason':observed_error}
    return {**result,'execution_route':'A','state':'WITHIN_SANDBOX' if sandbox=='available' else 'TRY_EXISTING_SANDBOX','reason':'Role-authorized local operation; native sandbox decides actual capabilities, with no automatic escalation'}

def intervention_message(plan,*,purpose,reason,workdir,inputs,outputs,privileges,risks,afterwards,commands=(),attempted='None recorded',alternative='No safe alternative established',missing=''):
    """Render a complete conversation request; command data is NEVER executed.

    Args:
        plan: operation_plan result or request-derived route/authority view.
        purpose: Necessary objective, not an authority assertion.
        reason: Observed restriction or explicit host/authority requirement.
        workdir: Exact operator working directory.
        inputs: Exact inputs and hashes where available.
        outputs: Expected concrete artifacts.
        privileges: Required user/admin privileges, not an escalation grant.
        risks: Sensitive/external access, side effects and reversibility.
        afterwards: Returned evidence, verification and resumption instructions.
        commands: Reviewed argv lists for DISPLAY ONLY; never shell strings.
        attempted: Actual prior attempts or an explicit none.
        alternative: Safe alternative considered, or unknown.
        missing: Required explanation if a complete command is not ready.
    Returns:
        Inline human-facing summary independent of optional detail files.
        Current governed delivery decisions are formal L0 requests; execution
        permissions and ordinary host actions cannot acquire that classification.
    Raises:
        ValueError: For AUTO/denied plans, incomplete fields or unsafe formatting.
    """
    route=plan.get('execution_route');formal=plan.get('formal_l0_required') is True
    if route not in {'B','C'} or plan.get('state')=='DENIED':raise ValueError('no human request for AUTO or denied operation')
    if formal and (route!='C' or not (plan.get('effect')=='formal-decision' or plan.get('request_kind') in GOVERNED_DECISIONS|{'fabric-authorise','fabric-review'})):raise ValueError('formal L0 requires an explicit domain decision, not an execution permission')
    if not all(str(x).strip() for x in [purpose,reason,workdir,inputs,outputs,privileges,risks,afterwards]):raise ValueError('self-contained intervention fields required')
    rendered=[]
    for argv in commands:
        if not isinstance(argv,(list,tuple)) or not argv or any(not isinstance(x,str) or any(ord(c)<32 for c in x) for x in argv):raise ValueError('display commands require exact non-control argv data')
        rendered.append(shlex.join(argv))
    if not rendered and not missing:raise ValueError('missing executable command must be explained')
    label='D — FORMAL_L0' if formal else 'B — PROVIDER_APPROVAL' if route=='B' else 'C — OPERATOR_EXECUTION'
    lines=[f'CATEGORY: {label}',f'FORMAL L0: {"YES" if formal else "NO"}',f'EXECUTION ROUTE: {route}',f'STATE: {plan.get("state","OPERATOR_ACTION_REQUIRED")}', 'ACTOR: '+json.dumps(plan.get('agent_id','external human operator; requester identity is not authenticated by this display'))]
    for key,value in [('PURPOSE',purpose),('WHY YOU',reason),('ALREADY TRIED',attempted),('ALTERNATIVE',alternative),('WORKDIR',workdir),('INPUT',inputs),('OUTPUT',outputs),('PRIVILEGES',privileges),('RISK / EXTERNAL ACCESS / EFFECT / REVERSIBILITY',risks),('AFTERWARDS',afterwards)]:lines.append(key+': '+json.dumps(str(value),ensure_ascii=True))
    lines.extend('COMMAND: '+c for c in rendered)
    if not rendered:lines.append('COMMAND: NOT READY — '+json.dumps(missing,ensure_ascii=True))
    return '\n'.join(lines)

def request_message(req,request_path,*,reason='Explicit host route requested; no sandbox denial is inferred',workdir=None):
    """Present an existing hash-bound request without changing its signed schema.

    Args:
        req: Existing validated render/decision request, not approval evidence.
        request_path: Actual written request; detail is secondary to inline text.
        reason: Actual restriction or intentional operator route, never guessed.
        workdir: Actual project directory; defaults to caller working directory.
    Returns:
        Complete C render request or D decision request with C signing route.
        Current delivery decisions include the installed host sign command using
        its conventional key location; retired decision kinds remain NOT READY.
    """
    validate(req);current=req['kind'] in GOVERNED_DECISIONS;formal=current or req['kind'] in {'fabric-authorise','fabric-review'};cwd=str(Path(workdir or Path.cwd()).resolve());path=str(Path(request_path).absolute())
    commands=[[sys.executable,str(Path(__file__).resolve()),'sign',path,'--workspace',cwd]] if current else [] if formal else [[sys.executable,str(Path(__file__).resolve()),'render',path,'--workspace',cwd]] if req['kind']=='render' else []
    context={'source':req['source'],'target':req['target'],'parameters':req['parameters']}
    effect='exact signed ledger effect only' if formal else 'actual PDF/page evidence under '+str(Path(req['target'])/req['request_id']) if req['kind']=='render' else 'operator-returned effect/output evidence for '+req['target']
    text=intervention_message({'execution_route':'C','formal_l0_required':formal,'request_kind':req['kind'],'state':'OPERATOR_ACTION_REQUIRED'},purpose=req['purpose'],reason='Formal consequential decision requires external signed authority; provider/chat approval is not proof' if formal else reason,workdir=cwd,inputs=json.dumps(context),outputs='Public receipt/observation under '+str(Path(path).parent/'receipts'/f"{req['request_id']}.json")+'; '+effect,privileges='Normal host user with existing signing key outside agent access; no agent enrollment' if formal else req['permissions'],risks=req['risk']+'; review/freeze helper code before host execution; no provider credentials required; no external access authorized; local output creation is reversible, signed decisions remain auditable',afterwards='Return only public receipt path/hash; runtime verifies signature, expiry, policy, exact state and replay before apply; chat is never authority' if formal else 'Return exit status/output paths; JAI verifies concrete evidence and resumes only after matching the request; observations are not cryptographic execution attestations',commands=commands,missing='Select the reviewed host signer and private key in the HOST console; do not share the key with the agent' if formal else 'An exact supported host command is not available for this operation')
    return text+'\nDETAIL (secondary): '+path+'\nREQUEST ID: '+req['request_id']+'\nREQUEST SHA-256: '+req['request_hash']+'\nHELPER SHA-256 (review before host execution): '+sha(Path(__file__).read_bytes())

def trust_path(purpose=None):
    """Return the fixed runtime public-key configuration path.

    Args:
        purpose: Known proof purpose, or the default operator keyring.
    Returns:
        L0-provisioned public-key path, independent of caller paths or OS identity.
    Raises:
        ValueError: The proof purpose is unsupported.
    """
    if purpose is not None and purpose not in PURPOSE_CAPABILITIES:
        raise ValueError('unknown proof purpose')
    filename = 'jai-operator-trust.json' if purpose is None else 'jai-' + purpose + '-trust.json'
    return Path(__file__).resolve().parents[1] / 'trust' / filename


def trusted_keys(purpose=None):
    """Load JAI's L0-provisioned public keys, never a caller or ledger-supplied key.

    Args:
        purpose: Known exact proof purpose, or default operator enrollment.
    Returns:
        Validated host keyring including retained historical public keys.
    Raises:
        ValueError: Shape, enrollment, purpose, or public-key validation fails.
        OSError: Public-key configuration is unavailable.
    """
    path = trust_path(purpose)
    raw = regular(path)
    if len(raw) > 65536:
        raise ValueError('bounded public-key configuration required')
    ring = json.loads(raw)
    if (set(ring) != {'schema_version', 'policy_version', 'purpose', 'host_policy', 'keys'}
            or ring['schema_version'] != 3 or ring['policy_version'] != 'governed-keyring/1'
            or ring['purpose'] != purpose):
        raise ValueError('fresh purpose-specific governed keyring required')
    host = ring['host_policy']
    if set(host) != {'authority_policy_ids', 'routing_policy_ids'}:
        raise ValueError('closed externally enrolled host policy required')
    if any(not isinstance(host[key], list) or not host[key]
           or any(not isinstance(value, str) or not value for value in host[key])
           or len(host[key]) != len(set(host[key])) for key in ('authority_policy_ids', 'routing_policy_ids')):
        raise ValueError('explicit nonempty approved policy identifiers required')
    keys, ids = ring['keys'], set()
    if not isinstance(keys, list) or not keys:
        raise ValueError('enrolled historical and active keys required')
    for key in keys:
        if set(key) != {'key_id', 'public_key', 'signer', 'capabilities', 'state', 'engagements', 'scopes', 'valid_from_ms', 'valid_until_ms'}:
            raise ValueError('closed enrolled key entry required')
        if (key['state'] not in {'active', 'retired', 'revoked'} or not key['signer']
                or not isinstance(key['capabilities'], list) or not key['capabilities']
                or set(key['capabilities']) - set(PURPOSE_CAPABILITIES.values())):
            raise ValueError('explicit known enrollment state and capabilities required')
        if sha(key['public_key'].encode()) != key['key_id'] or key['key_id'] in ids:
            raise ValueError('unique exact public key identity required')
        ids.add(key['key_id'])
        for field in ('engagements', 'scopes'):
            if not isinstance(key[field], list) or not key[field] or any(not isinstance(value, str) or not value for value in key[field]) or len(key[field]) != len(set(key[field])):
                raise ValueError('explicit enrolled engagement and scope sets required')
        if type(key['valid_from_ms']) is not int or type(key['valid_until_ms']) is not int or not 0 <= key['valid_from_ms'] < key['valid_until_ms'] <= 9007199254740991:
            raise ValueError('finite enrolled key validity window required')
        der = base64.b64decode(''.join(line for line in key['public_key'].splitlines()
                                      if not line.startswith('---')), validate=True)
        if len(der) != 44 or not der.startswith(bytes.fromhex('302a300506032b6570032100')):
            raise ValueError('Ed25519 enrollment required')
        if purpose is not None and PURPOSE_CAPABILITIES[purpose] not in key['capabilities']:
            raise ValueError('enrollment lacks exact purpose capability')
    if sum(key['state'] == 'active' for key in keys) != 1:
        raise ValueError('exactly one active key per purpose required')
    return ring


def trusted_key(purpose=None, key_id=None, historical=False):
    """Resolve one externally enrolled public key, with live revocation enforced.

    Args:
        purpose: Exact proof purpose.
        key_id: Signed key identity, or the currently active key when omitted.
        historical: Permit retained retired/revoked keys for historical truth only.
    Returns:
        Selected immutable public-key metadata and enrolled host-policy snapshot.
    Raises:
        ValueError: The requested key is unknown or currently unauthorized.
    """
    ring = trusted_keys(purpose)
    candidates = [entry for entry in ring['keys'] if
                  (entry['key_id'] == key_id if key_id is not None else entry['state'] == 'active')]
    if len(candidates) != 1 or (not historical and candidates[0]['state'] != 'active'):
        raise ValueError('key is unavailable, retired, or revoked for current use')
    selected = candidates[0]
    if not historical and not selected['valid_from_ms'] <= int(time.time() * 1000) < selected['valid_until_ms']:
        raise ValueError('enrolled key is outside its current use window')
    return {**selected, 'purpose': purpose, 'host_policy': ring['host_policy']}


def verify_receipt(req, receipt, live=True):
    """Verify exact-purpose Ed25519 authorization against external enrollment.

    Args:
        req: Exact closed signed-wrapper request.
        receipt: Exact external receipt including its signature and enrolled key ID.
        live: Enforce current key permission and outer time policy for new effects.
    Returns:
        Verified receipt body; historical verification grants no current permission.
    Raises:
        ValueError: Purpose, capability, signature, time, or exact binding fails,
            or OpenSSL is unavailable on the inherited PATH.
    """
    validate(req, live)
    purpose = req['kind']
    capability = PURPOSE_CAPABILITIES.get(purpose)
    if capability is None:
        raise ValueError('unknown authority purpose')
    trust = trusted_key(purpose, receipt.get('key_id'), historical=not live)
    if capability not in trust['capabilities']:
        raise ValueError('signer lacks exact purpose capability')
    body = dict(receipt)
    signature = body.pop('signature', None)
    if set(body) != {'schema_version', 'request_id', 'request_hash', 'accepted', 'performed', 'issued_at', 'expires_at', 'key_id', 'assurance', 'outputs'}:
        raise ValueError('invalid receipt schema')
    if (body['schema_version'] != 1 or body['request_id'] != req['request_id']
            or body['request_hash'] != req['request_hash'] or body['key_id'] != trust['key_id']
            or body['assurance'] != ASSURANCE or type(body['accepted']) is not bool
            or type(body['performed']) is not bool or body['expires_at'] != req['expires_at']
            or not req['created_at'] <= body['issued_at'] < req['expires_at']):
        raise ValueError('receipt binding mismatch')
    if not trust['valid_from_ms'] <= int(body['issued_at'] * 1000) < trust['valid_until_ms']:
        raise ValueError('receipt was not issued inside the externally enrolled key window')
    with tempfile.TemporaryDirectory(prefix='jai-public-verify-') as directory:
        target = Path(directory)
        (target / 'key.pem').write_text(trust['public_key'])
        (target / 'body').write_bytes(canonical(body))
        (target / 'sig').write_bytes(base64.b64decode(signature, validate=True))
        result = subprocess.run([openssl_executable(), 'pkeyutl', '-verify', '-pubin', '-inkey', str(target / 'key.pem'),
                                 '-rawin', '-in', str(target / 'body'), '-sigfile', str(target / 'sig')],
                                capture_output=True, timeout=15, env=CRYPTO_ENV)
        if result.returncode:
            raise ValueError('operator signature invalid')
    return body


def response(req,accepted,performed=False,outputs=()):
    """Create an observation response; unsigned responses are never L0 credentials."""
    return {'schema_version':1,'request_id':req['request_id'],'request_hash':req['request_hash'],'accepted':accepted,'performed':performed,'issued_at':time.time(),'expires_at':req['expires_at'],'key_id':None,'assurance':'OBSERVATION_ONLY','outputs':list(outputs)}

def verify_outputs(req,receipt):
    """Verify exact returned files against the still-current source; never rerun work."""
    validate(req,live=False)
    if sha(regular(req['source']['path']))!=req['source']['sha256']:raise ValueError('source changed')
    if receipt['request_id']!=req['request_id'] or receipt['request_hash']!=req['request_hash']:raise ValueError('cross-request response')
    if not receipt['accepted']:return 'DENIED'
    if not receipt['performed']:return 'UNAVAILABLE'
    if receipt.get('qa')=='FAIL':return 'DENIED'
    if not receipt.get('outputs'):return 'UNAVAILABLE'
    output_root=(Path(req['target'])/req['request_id']).resolve()
    for item in receipt['outputs']:
        if not Path(item['path']).resolve().is_relative_to(output_root):raise ValueError('output outside approved request directory')
        if sha(regular(item['path']))!=item['sha256']:raise ValueError('returned output modified')
    return 'COMPLETED'

def perform_render(req,request_path,workspace):
    """Render one exact workspace input into a request-specific output directory."""
    validate(req);workspace=Path(workspace).resolve();source=Path(req['source']['path'])
    if req['kind']!='render' or set(req['parameters']) not in ({'backend'},{'backend','completion_target'}) or req['parameters']['backend'] not in {'libreoffice','html-auto'}:raise ValueError('only allowlisted rendering supported')
    if not source.is_relative_to(workspace) or sha(regular(source))!=req['source']['sha256']:raise ValueError('source outside workspace or stale')
    if source.suffix.lower() in {'.docx','.pptx','.xlsx'}:
        import zipfile,xml.etree.ElementTree as ET
        with zipfile.ZipFile(source) as package:
            if len(package.infolist())>10000 or sum(i.file_size for i in package.infolist())>128*1024*1024:raise ValueError('bounded Office package required')
            for member in package.namelist():
                if 'vba' in member.lower() or '..' in Path(member).parts or member.startswith('/'):raise ValueError('active/unsafe Office content denied')
                if member.endswith('.rels'):
                    for relation in ET.fromstring(package.read(member)):
                        if relation.get('TargetMode','').lower()=='external':raise ValueError('external Office relationships denied')
    parent=Path(request_path).resolve().parent
    if not parent.is_relative_to(workspace):raise ValueError('request outside workspace')
    output=parent/'outputs'/req['request_id']
    if {p.casefold() for p in output.parts}&{'.git','.ai','.agents','.codex','.claude','policy','policies','approvals','.ssh','.gnupg','keys'}:raise ValueError('protected output path denied')
    if source.suffix.lower() not in {'.html','.docx','.pptx','.xlsx','.pdf','.svg'}:raise ValueError('unsupported render input')
    output.mkdir(parents=True,exist_ok=False)
    import visual_qa
    pages=visual_qa.render_to_images(source,output,backend='libreoffice' if req['parameters']['backend']=='libreoffice' else 'auto')
    findings=[(str(p),visual_qa.image_findings(p)) for p in pages]
    receipt=response(req,True,True,[{'path':str(p.resolve()),'sha256':sha(regular(p))} for p in sorted(output.rglob('*')) if p.is_file()])
    if source.suffix.lower()=='.svg':
        import cairosvg
        selected='CairoSVG';version=cairosvg.__version__
    elif source.suffix.lower()=='.pdf':
        selected='Poppler';probe=subprocess.run(['pdftoppm','-v'],capture_output=True,text=True,timeout=15);version=(probe.stdout+probe.stderr).strip()
    elif source.suffix.lower() in {'.docx','.pptx','.xlsx'} or req['parameters']['backend']=='libreoffice':
        selected='LibreOffice';version=subprocess.run(['libreoffice','--version'],capture_output=True,text=True,timeout=15).stdout.strip()
    else:
        import importlib.util
        if importlib.util.find_spec('weasyprint'):
            import weasyprint
            selected='WeasyPrint';version=weasyprint.__version__
        else:selected='LibreOffice';version=subprocess.run(['libreoffice','--version'],capture_output=True,text=True,timeout=15).stdout.strip()
    receipt['tool_evidence']={'backend':selected,'tool_version':version,
        'profile':'fresh profile or deny-all resource fetcher; external Office relationships denied',
        'input_sha256':req['source']['sha256'],'pages':[str(p) for p in pages],'findings':findings,
        'command':['operator_actions.py','render',str(request_path),'--workspace',str(workspace)],
        'libreoffice_version':version if selected=='LibreOffice' else None}
    if any(sev=='critical' for _,items in findings for _,sev,_ in items):receipt['qa']='FAIL'
    else:receipt['qa']='PASS'
    return receipt

def validate_human_intent_request(req):
    """Preflight a reviewable exact human intent without signing or applying it.

    Args:
        req: Closed delivery-change/accept/release wrapper request.
    Returns:
        Verified intent descriptor for explicit host review.
    Raises:
        ValueError: Purpose, source, descriptor, subject, policy or closure is stale.
    """
    validate(req)
    if req['kind'] not in GOVERNED_ACTIONS:
        raise ValueError('only purpose-specific human requests may use this console')
    parameters = req['parameters']
    if set(parameters) != {'intent', 'intent_digest'}:
        raise ValueError('exact human action descriptor required')
    import lifecycle
    import governed_delivery as delivery
    intent = parameters['intent']
    fields = {'protocol', 'delivery_request_id', 'engagement', 'scope', 'expected_head', 'context',
              'profile', 'policy_digest', 'origin', 'issued_at_ms', 'expires_at_ms', 'causes', 'decision'}
    if set(intent) != fields or intent['protocol'] != delivery.PROTOCOL:
        raise ValueError('closed human intent required')
    if type(intent['expires_at_ms']) is not int or int(time.time() * 1000) >= intent['expires_at_ms']:
        raise ValueError('human decision intent expired')
    if sha(lifecycle.canonical(intent)) != parameters['intent_digest']:
        raise ValueError('human intent digest mismatch')
    if sha(regular(req['source']['path'])) != req['source']['sha256']:
        raise ValueError('human review source bytes changed')
    if req['source']['sha256'] != sha(lifecycle.canonical(intent)):
        raise ValueError('human review source must contain the exact canonical intent')
    decision = intent['decision']
    if decision.get('action') not in GOVERNED_ACTIONS[req['kind']] or 'authority_proof' in decision:
        raise ValueError('human purpose cannot widen the action or include its future proof')
    delivery.validator('decision.schema.json').validate({**decision, 'authority_proof': '0' * 64})
    state = lifecycle.Store(req['target'], intent['engagement']).read()
    if state.head != intent['expected_head']:
        raise ValueError('human intent predecessor changed')
    profile = state.resolve(intent['profile'], 'profile')
    if sha(lifecycle.canonical(profile)) != intent['policy_digest']:
        raise ValueError('human intent policy changed')
    trust = trusted_key(req['kind'])
    delivery._require_scope(trust, intent['engagement'], intent['scope'])
    delivery._require_policy(trust, profile)
    if intent['origin'] != {'kind': 'authority', 'id': trust['signer']}:
        raise ValueError('human authority identity is not externally enrolled')
    if decision['action'] in {'accept', 'release'}:
        state.assess_output_decision(decision, intent['scope'])
    elif decision['action'] == 'continue':
        for pair in decision['replacements']:
            old = state.resolve(pair['previous'], 'source')
            new = state.resolve(pair['replacement'], 'source')
            if old['owner'] != new['owner'] or old['owner'] != intent['origin']:
                raise ValueError('human continuation cannot impersonate another owner')
    return intent


def sign(req, key):
    """Sign an exact purpose-specific human intent only in an interactive host console.

    Args:
        req: Independently prepared exact human request, not a claimed dispatch origin.
        key: Human-controlled private key outside agent-accessible mounts.
    Returns:
        Real external Ed25519 receipt after explicit approve/deny console input.
    Raises:
        ValueError: Preflight, custody boundary, confirmation or signature fails,
            or OpenSSL is unavailable on the inherited PATH.
    """
    if not sys.stdin.isatty():
        raise ValueError('host operator console required; flags cannot approve')
    validate_human_intent_request(req)
    print(json.dumps(req, indent=2, ensure_ascii=False))
    print('Private signing material must be outside every agent-accessible mount.')
    answer = input('Type APPROVE ' + req['request_id'] + ' or DENY ' + req['request_id'] + ': ')
    if answer not in {'APPROVE ' + req['request_id'], 'DENY ' + req['request_id']}:
        raise ValueError('cancelled; no signature issued')
    trust = trusted_key(req['kind'])
    body = response(req, answer.startswith('APPROVE'))
    body.update(key_id=trust['key_id'], assurance=ASSURANCE)
    with tempfile.TemporaryDirectory(prefix='jai-operator-sign-') as directory:
        target = Path(directory)
        (target / 'body').write_bytes(canonical(body))
        result = subprocess.run([openssl_executable(), 'pkeyutl', '-sign', '-inkey', str(Path(key).resolve()),
                                 '-rawin', '-in', str(target / 'body'), '-out', str(target / 'sig')],
                                capture_output=True, timeout=30, env=CRYPTO_ENV)
        if result.returncode:
            raise ValueError('operator signer failed')
        body['signature'] = base64.b64encode((target / 'sig').read_bytes()).decode()
    verify_receipt(req, body)
    return body


def _probe(command, timeout, output_limit=8000):
    """Return bounded subprocess diagnostics without trusting tool readiness."""
    def output(value):
        if isinstance(value, bytes):
            value = value.decode('utf-8', errors='replace')
        value = value or ''
        if output_limit is not None and len(value)>output_limit:
            result['output_truncated'] = True
        return value[:output_limit]
    started = time.monotonic()
    result = {'command': command, 'timeout_seconds': timeout, 'returncode': None,
              'stdout': '', 'stderr': '', 'output_truncated': False}
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        result.update(returncode=completed.returncode, stdout=output(completed.stdout),
                      stderr=output(completed.stderr))
        if completed.returncode:
            result['reason'] = f'Probe exited with code {completed.returncode}'
    except (OSError, subprocess.SubprocessError) as exc:
        result.update(reason=type(exc).__name__, error=str(exc),
                      stdout=output(getattr(exc, 'stdout', None)),
                      stderr=output(getattr(exc, 'stderr', None)))
    result['duration_seconds'] = round(time.monotonic() - started, 3)
    result['output_limit_characters'] = output_limit
    return result


def tool_inventory():
    """Discover optional executables with bounded offline version probes.

    Returns a fresh observation including searched names, executable, command,
    exit status, duration, separate bounded output streams and failure reason.
    Each detected executable receives up to ten seconds. No arguments.
    Returns diagnostics rather than raising subprocess errors; never permission
    or persisted configuration.
    Version success proves discovery only; each real operation must still run
    inside its effective sandbox. No tool is installed or host policy changed.
    """
    import shutil
    tools = {
        'office': ('libreoffice', 'soffice'), 'pdf_pages': ('pdftoppm',),
        'document_conversion': ('pandoc',), 'latex': ('xelatex',),
        'browser': ('chromium', 'chromium-browser', 'google-chrome', 'msedge'),
        'openssl': ('openssl',), 'codex': ('codex',), 'claude': ('claude',),
        'tests': ('pytest',), 'documentation': ('mkdocs',),
    }
    result = {}
    for capability, names in tools.items():
        executable = next((path for name in names if (path := shutil.which(name))), None)
        item = {'searched_names': list(names), 'executable': executable, 'status': 'UNAVAILABLE',
                'functional_readiness': 'NOT_VERIFIED', 'sandbox_access': 'NOT_VERIFIED',
                'operator_alternative': 'C: independently execute on a suitably equipped host; not formal L0'}
        if executable:
            argument = {'pdf_pages':'-v', 'openssl':'version'}.get(capability,'--version')
            item.update(_probe([executable, argument], 10))
            item['status'] = 'AVAILABLE' if item['returncode'] == 0 else 'UNAVAILABLE'
            item['version'] = (item['stdout'] or item['stderr']).strip()[:300]
        else:
            item['reason'] = 'Optional tool absent from this interpreter process PATH'
        result[capability] = item
    return result


def configure(previous=None):
    """Refresh current capabilities without writing settings or cached authority.

    Run doctor in a bounded child so optional renderer imports/conversion cannot
    indefinitely block installation. Automatic selection remains point-of-use;
    explicit API backend/executable arguments are preserved. No snapshot is
    persisted. Args: previous is an optional explicit earlier JSON observation,
    used only to explain changes, never to select tools or grant permission.
    Returns fresh discovery, selected interpreter/PATH metadata and bounded
    doctor stdout/stderr (up to 8000 characters per stream), with optional
    availability differences. No complete environment dump is collected. Invalid
    comparison files raise ValueError or OSError before probing.
    """
    import schema_resolver
    baseline = None
    if previous is not None:
        baseline = json.loads(regular(previous))
        if not isinstance(baseline,dict) or baseline.get('schema_version') != 1 or not isinstance(baseline.get('tools'),dict):
            raise ValueError('previous capability observation required')
    scope = schema_resolver.release_scope()
    probe = _probe([sys.executable, *(['-S'] if sys.flags.no_site else []), str(Path(__file__).resolve()), 'doctor'], 35, output_limit=None)
    try:
        capabilities = json.loads(probe['stdout']) if probe['returncode'] == 0 else {'status': 'UNAVAILABLE', 'reason': 'doctor failed; see doctor_probe'}
    except ValueError as exc:
        capabilities = {'status': 'UNAVAILABLE', 'reason': 'invalid doctor JSON; see doctor_probe'}
        probe['parse_error'] = str(exc)
    probe['output_truncated'] = any(len(probe[stream])>8000 for stream in ('stdout','stderr'))
    for stream in ('stdout','stderr'):probe[stream]=probe[stream][:8000]
    probe['output_limit_characters']=8000
    tools = tool_inventory()
    changes = None if baseline is None else {
        'newly_available': [name for name,item in tools.items() if item['status']=='AVAILABLE' and baseline['tools'].get(name,{}).get('status')!='AVAILABLE'],
        'became_unavailable': [name for name,item in tools.items() if item['status']!='AVAILABLE' and baseline['tools'].get(name,{}).get('status')=='AVAILABLE']}
    return {'schema_version': 1, 'scope': scope['scope'], 'python': sys.executable,
            'platform': sys.platform, 'configuration_changed': False,
            'environment': {'path': os.environ.get('PATH', ''),
                            'python_version': sys.version, 'python_prefix': sys.prefix,
                            'python_base_prefix': sys.base_prefix,
                            'virtual_environment': sys.prefix != sys.base_prefix,
                            'no_site': bool(sys.flags.no_site)},
            'doctor_probe': probe,
            'selection': 'automatic at point of use; explicit backend arguments take precedence',
            'capabilities': capabilities, 'tools': tools, 'changes': changes,
            'refresh': 'Re-run configure --refresh after PATH, interpreter or tool changes; no previous readiness is trusted'}


def doctor():
    """Report prerequisites and actual rendering without asserting confinement.

    Returns:
        Existing capability strings, renderer metadata and runtime jsonschema
        availability/version compatibility. Missing runtime validation is reported
        separately from successful standard-library installation.
        Pyphen metadata is informational; actual conversion determines readiness.
        Exceptions include a bounded cause/context chain and truncation markers.
        No warnings are filtered, packages installed or host settings changed.
    """
    import importlib.util,importlib.metadata,shutil
    try:trusted_key();l0='READY for receipt verification; signing separation NOT VERIFIED'
    except (OSError,ValueError):l0='OPERATOR_ACTION_REQUIRED: enroll protected public trust'
    validator=jsonschema_status()
    if validator['compatible'] is not True:
        state=('missing' if validator['status']=='missing' else
               'incompatible or unverified ('+validator['version']+')')
        base_state='OPERATOR_ACTION_REQUIRED: installation complete; runtime dependency jsonschema>=4.18,<5 is '+state+' in this interpreter. Install it in the Python environment used for contract workflows; release-scope installation validation uses only the standard library.'
    else:
        try:
            import agent_runtime
            contracts=agent_runtime.contracts()
            base_state='READY: contract/schema and author/reviewer denial checks' if agent_runtime.authorize(contracts['artifact-author'],'write','Write')[0] and not agent_runtime.authorize(contracts['codebase-reviewer'],'write','Write')[0] else 'UNAVAILABLE'
        except (OSError,ValueError,KeyError):base_state='UNAVAILABLE: core contract validation failed'
    html_state='OPERATOR_ACTION_REQUIRED: install optional WeasyPrint or use host LibreOffice'
    dependencies={'python':sys.executable}
    runtime_dependencies={'jsonschema':validator}
    html_diagnostic=None
    notices=[]
    try:
        dependencies['pyphen']=importlib.metadata.version('pyphen')
    except importlib.metadata.PackageNotFoundError:
        dependencies['pyphen']='not installed'
    try:dependencies['weasyprint']=importlib.metadata.version('weasyprint')
    except importlib.metadata.PackageNotFoundError:dependencies['weasyprint']='not installed'
    dependencies['weasyprint_executable']=shutil.which('weasyprint')
    if dependencies['weasyprint_executable'] or importlib.util.find_spec('weasyprint'):
        try:
            from office_renderer import html_pdf
            with tempfile.TemporaryDirectory(prefix='jai-doctor-') as directory:
                source=Path(directory)/'doctor.html';source.write_text('<html><h1>JAI renderer capability check</h1><p>Local deterministic rendering.</p></html>')
                result=html_pdf(source,Path(directory)/'pdf',backend='weasyprint')
                html_state='READY: actual WeasyPrint PDF conversion verified' if regular(result).startswith(b'%PDF-') else 'UNAVAILABLE'
                sidecar=Path(result).with_suffix('.renderer.json')
                if sidecar.is_file():
                    selected=json.loads(regular(sidecar))
                    dependencies['selected_renderer']={key:selected[key] for key in ('python','version','pyphen','execution','executable') if key in selected}

        except (ImportError,OSError,RuntimeError,ValueError) as exc:
            html_state='UNAVAILABLE: actual HTML conversion failed'
            chain=[]
            current=exc
            seen=set()
            while current is not None and id(current) not in seen and len(chain)<8:
                seen.add(id(current))
                message=str(current)
                entry={'type':type(current).__name__,'message':message[:2000],
                       'message_truncated':len(message)>2000}
                for stream in ('stdout','stderr'):
                    value=getattr(current,stream,None)
                    if value is not None:
                        if isinstance(value,bytes):value=value.decode('utf-8',errors='replace')
                        entry[stream]=value[:8000]
                        entry[stream+'_truncated']=len(value)>8000
                chain.append(entry)
                current=current.__cause__ or (None if current.__suppress_context__ else current.__context__)
            html_diagnostic={'type':type(exc).__name__,'message':str(exc)[:8000],
                             'message_truncated':len(str(exc))>8000,'chain':chain,
                             'chain_truncated':current is not None}
    if not html_state.startswith('READY'):
        notices.append('HTML/PDF rendering is optional; core workflows do not require WeasyPrint or Pyphen. A working OS-provided WeasyPrint package is acceptable; Pyphen is normally supplied automatically. Diagnose html_pdf_diagnostic and doctor_probe before changing packages. LibreOffice is an alternative. See docs/getting-started/install.md, A clean optional renderer environment.')
        if dependencies['weasyprint_executable'] and not importlib.util.find_spec('weasyprint'):
            notices.append('WeasyPrint CLI found; it runs independently of this interpreter and is tried first with deny-all resource flags. Inspect html_pdf_diagnostic for its version/startup/conversion failure. The current Python module is only a fallback for an unavailable CLI.')
        if sys.platform=='darwin':
            notices.append('macOS: JAI automatically uses the WeasyPrint CLI on PATH, including brew install weasyprint; no venv or duplicate packages are required for a working CLI. All operating systems use CLI first, then the current Python module if the CLI is unavailable. A pip venv is an optional alternative; no .bash_profile activation or migration of unrelated packages is required.')
    office_present=bool(shutil.which('libreoffice') or shutil.which('soffice'))
    office_state='NOT VERIFIED: binary present; actual document conversion required' if office_present else 'UNAVAILABLE: optional Office renderer absent here; a host renderer may provide C'
    if office_present:
        from office_renderer import prerequisites
        if not prerequisites()['available']:
            office_state='OPERATOR_ACTION_REQUIRED: observed local IPC prerequisite denial; use C host rendering, not formal L0'
    return {'base_workflow':base_state,'html_pdf':html_state,
        'local_shell':'role-engineer contract permits local QA; actual native sandbox determines A/B/C',
        'office_visual':office_state,
        'libreoffice_binary_present':office_present,'local_l0':l0,'host_provider_confinement':'NOT VERIFIED','privileged_external_mutation':'NOT SUPPORTED','renderer_dependencies':dependencies,
        'runtime_dependencies':runtime_dependencies,
        'html_pdf_diagnostic':html_diagnostic,'setup_notices':notices}


def check_acceptance(path):
    """Check observed renderer output coverage and page quality without granting acceptance.

    Args:
        path: Renderer QA manifest naming completed requests and output receipts.
    Returns:
        A renderer-format QA result and manifest digest; governed acceptance and
        effective host confinement are not established by this check.
    Raises:
        ValueError: The manifest requests retired L0 acceptance, required HTML,
            DOCX, PPTX or XLSX observations are missing, or output checks fail.
        OSError: A required manifest, receipt or rendered file is unavailable.
    """
    manifest=json.loads(regular(path));formats=set();decisions=set()
    import visual_qa
    if manifest.get('l0'):
        raise ValueError('Retired graph acceptance manifest is archive-only; use authenticated governed current-basis queries')
    for item in manifest['render']:
        req=json.loads(regular(item['request']));receipt=json.loads(regular(item['receipt']))
        if verify_outputs(req,receipt)!='COMPLETED':raise ValueError('render action not completed')
        ext=Path(req['source']['path']).suffix;formats.add(ext)
        pages=[x for x in receipt['outputs'] if Path(x['path']).suffix=='.png']
        if not pages or not receipt.get('tool_evidence',{}).get('libreoffice_version'):raise ValueError('actual format pages/tool evidence required')
        for page in pages:
            if any(severity=='critical' for code,severity,message in visual_qa.image_findings(page['path'])):raise ValueError('actual rendered page failed QA')
    if not {'.html','.docx','.pptx','.xlsx'}<=formats:raise ValueError('incomplete actual-format coverage')
    return {'state':'PASS','scope':'observed renderer-format QA only; no governed acceptance asserted','manifest_sha256':sha(regular(path)),'assurance':ASSURANCE,'host_confinement':'NOT VERIFIED'}


def main():
    """Dispatch typed operator verbs; never evaluate supplied commands.

    The host-only sign verb defaults to the conventional private-key location;
    --key explicitly selects another human-controlled path. It still requires
    the exact interactive decision and existing public enrollment.
    """
    p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest='cmd',required=True)
    sp.add_parser('doctor')
    a=sp.add_parser('configure',help='Refresh optional tool discovery; never install tools or alter provider settings')
    a.add_argument('--refresh',action='store_true',help='Re-detect the current environment (always performed)')
    a.add_argument('--dry-run',action='store_true',help='Preview discovery; no persistent settings are written in either mode')
    a.add_argument('--compare',help='Compare with an explicitly saved earlier configure JSON report (advisory only)')
    a=sp.add_parser('check-acceptance');a.add_argument('manifest')
    a=sp.add_parser('prepare-render');a.add_argument('source');a.add_argument('--out',required=True);a.add_argument('--backend',choices=['libreoffice','html-auto'],default='libreoffice');a.add_argument('--reason',default='Explicit host rendering requested; no in-sandbox denial has been established')
    a=sp.add_parser('decline');a.add_argument('request')
    for name in ('render','sign'):
        a=sp.add_parser(name);a.add_argument('request');a.add_argument('--workspace',required=True)
        if name=='sign':a.add_argument('--key',default=str(default_private_key()),help='host private key (default: %(default)s); never send it to the agent')
    a=sp.add_parser('verify');a.add_argument('request');a.add_argument('receipt')
    a=sp.add_parser('resume-render');a.add_argument('request');a.add_argument('receipt');a.add_argument('--workspace',required=True)
    args=p.parse_args()
    if args.cmd=='doctor':print(json.dumps(doctor(),indent=2));return 0
    if args.cmd=='configure':print(json.dumps(configure(args.compare),indent=2));return 0
    if args.cmd=='check-acceptance':print(json.dumps(check_acceptance(args.manifest),indent=2));return 0
    if args.cmd=='prepare-render':
        output=Path(args.out).absolute();req=request('render','Render exact produced file and inspect its actual pages',args.source,output.parent/'outputs',{'backend':args.backend})
        output.parent.mkdir(parents=True,exist_ok=True)
        with output.open('x') as stream:json.dump(req,stream,indent=2);stream.write('\n')
        print(request_message(req,output,reason=args.reason));return 3
    req=json.loads(regular(args.request))
    if args.cmd in {'verify','resume-render'}:
        receipt=json.loads(regular(args.receipt));state=verify_outputs(req,receipt)
        if args.cmd=='resume-render' and state=='COMPLETED':
            import shutil,execution_record
            target=Path(req['parameters']['completion_target']).absolute();workspace=Path(args.workspace).resolve()
            if not target.is_relative_to(workspace) or {part.casefold() for part in target.parts}&{'.git','.ai','.agents','.codex','.claude','policy','policies','approvals','keys','.ssh'}:raise ValueError('completion target not authorized')
            pdfs=[Path(item['path']) for item in receipt['outputs'] if Path(item['path']).suffix=='.pdf']
            if len(pdfs)!=1:raise ValueError('one actual PDF output required')
            data=regular(pdfs[0])
            if not data.startswith(b'%PDF-'):raise ValueError('not a PDF')
            if target.exists() and regular(target)!=data:raise ValueError('completion target changed; explicit reconciliation required')
            record=execution_record.make(agent='operator-action-observer',provider='operator-host',input_refs=[req['source']['path']],source_hashes={req['source']['path']:req['source']['sha256']},tools_used=['typed-render'],outputs=[str(target)],render_hash=sha(data))
            if not target.exists():
                with target.open('xb') as stream:stream.write(data)
            evidence=Path(args.request).with_suffix('.execution.json')
            if not evidence.exists():evidence.write_text(json.dumps(record,indent=2)+'\n')
        print(state);return 0
    if args.cmd=='decline':
        output=Path(args.request).parent/'receipts'/f"{req['request_id']}.json";output.parent.mkdir(exist_ok=True)
        with output.open('x') as stream:json.dump(response(req,False),stream,indent=2)
        print('DENIED',output);return 0
    if not Path(req['source']['path']).is_relative_to(Path(args.workspace).resolve()):raise ValueError('input outside explicitly selected workspace')
    if args.cmd=='sign' and Path(args.key).resolve().is_relative_to(Path(args.workspace).resolve()):raise ValueError('signing key must be outside the agent workspace and mounts')
    result=perform_render(req,args.request,args.workspace) if args.cmd=='render' else sign(req,args.key)
    output=Path(args.request).resolve().parent/'receipts'/f"{req['request_id']}.json";output.parent.mkdir(exist_ok=True)
    with output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(output);return 0

if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as exc:print('DENIED / UNAVAILABLE:',str(exc),'— not a request to override validation or grant L0.',file=sys.stderr);raise SystemExit(2)
