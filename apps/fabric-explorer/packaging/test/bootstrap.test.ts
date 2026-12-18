// SPDX-License-Identifier: BSD-4-Clause
// Copyright (c) 2026 Leo Galambos and the Egothor team
// https://www.egothor.org
import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as fs from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {posixBootstrap,powershellBootstrap} from '../bootstrap/generate.ts';
import {encodeManifest,sha256,type AssetManifest} from '../manifest.ts';
const asset=Buffer.from('not an archive; dry-run must not extract');
const manifest:AssetManifest={format:'jai.fabric-explorer.asset/1',status:'development',product:'jai-fabric-explorer',productVersion:'1',target:'linux-x64',sourceRevision:{commit:'a'.repeat(40),dirty:false,closureSha256:'a'.repeat(64)},signatureKeyId:null,notices:{fileName:'notices/third-party.txt',sha256:'a'.repeat(64)},runtime:{name:'electron',version:'45.2.3',archiveSha256:'a'.repeat(64)},asset:{fileName:'viewer.tar.gz',byteLength:asset.length,sha256:sha256(asset)},inventory:{fileName:'inventory.json',byteLength:1,sha256:'a'.repeat(64)},sbom:{fileName:'notices/sbom.json',sha256:'a'.repeat(64)}};

test('generated installers retain copyright and SPDX notices in script comments', () => {
  const notice = ['# SPDX-License-Identifier: BSD-4-Clause',
    '# Copyright (c) 2026 Leo Galambos and the Egothor team'];
  const posix = posixBootstrap({manifestBytes: encodeManifest(manifest), publicKey: null});
  assert.deepEqual(posix.split('\n').slice(0, 3), ['#!/bin/sh', ...notice]);
  const windows = powershellBootstrap({manifestBytes: encodeManifest({
    ...manifest, target: 'win32-x64', asset: {...manifest.asset, fileName: 'viewer.zip'},
  }), publicKey: null});
  assert.deepEqual(windows.split('\n').slice(0, 2), notice);
  assert.match(windows.split('\n')[2]!, /^param\(/);
});

test('actual shell dry-run reads verified files but creates nothing and runs no runtime',async()=>{const root=await fs.mkdtemp(join(tmpdir(),'viewer-bootstrap-'));try {const bytes=encodeManifest(manifest);await fs.writeFile(join(root,'viewer.tar.gz'),asset);await fs.writeFile(join(root,'viewer.tar.gz.manifest.json'),bytes);await fs.writeFile(join(root,'install.sh'),posixBootstrap({manifestBytes:bytes,publicKey:null}));const before=await fs.readdir(root);const syntax=spawnSync('/bin/sh',['-n',join(root,'install.sh')]);assert.equal(syntax.status,0,syntax.stderr.toString());const run=spawnSync('/bin/sh',[join(root,'install.sh'),'--dry-run','--allow-development'],{env:{PATH:process.env.PATH,HOME:join(root,'nonexistent-home'),XDG_DATA_HOME:join(root,'isolated-data'),TMPDIR:join(root,'nonexistent-temp')}});assert.equal(run.status,0,run.stderr.toString());assert.ok(run.stdout.toString().includes(join(root,'isolated-data','jai-fabric-explorer','install')));assert.deepEqual(await fs.readdir(root),before);const rejected=spawnSync('/bin/sh',[join(root,'install.sh'),'--dry-run']);assert.notEqual(rejected.status,0);await fs.writeFile(join(root,'viewer.tar.gz'),'bad');assert.notEqual(spawnSync('/bin/sh',[join(root,'install.sh'),'--dry-run','--allow-development']).status,0);}finally{await fs.rm(root,{recursive:true,force:true});}});
test('platform bootstrap rejects opposite target and includes no fetch route',()=>{assert.throws(()=>powershellBootstrap({manifestBytes:encodeManifest(manifest),publicKey:null}));assert.throws(()=>posixBootstrap({manifestBytes:encodeManifest({...manifest,target:'win32-x64'}),publicKey:null}));const windows=powershellBootstrap({manifestBytes:encodeManifest({...manifest,target:'win32-x64',asset:{...manifest.asset,fileName:'viewer.zip'}}),publicKey:null});assert.doesNotMatch(windows,/Invoke-WebRequest|DownloadString|npm /);assert.match(windows,/if \(\$DryRun\)/);});
test('actual POSIX extraction preserves declared file modes under private umask',async()=>{const root=await fs.mkdtemp(join(tmpdir(),'viewer-bootstrap-modes-'));try{const payload=join(root,'input');await fs.mkdir(join(payload,'runtime'),{recursive:true});await fs.mkdir(join(payload,'notices'));await fs.writeFile(join(payload,'notices','mode-fixture'),'mode',{mode:0o644});await fs.writeFile(join(payload,'runtime','electron'),'#!/bin/sh\nmode=$(stat -c %a "$(dirname "$0")/../notices/mode-fixture")\n[ "$mode" = 644 ] || { echo "EXTRACTION_MODE_$mode" >&2; exit 19; }\n',{mode:0o755});const archive=join(root,'viewer.tar.gz');const packed=spawnSync('tar',['-czf',archive,'-C',payload,'.']);assert.equal(packed.status,0,packed.stderr.toString());const bytes=await fs.readFile(archive);const metadata=encodeManifest({...manifest,asset:{...manifest.asset,byteLength:bytes.length,sha256:sha256(bytes)}});await fs.writeFile(archive+'.manifest.json',metadata);const script=join(root,'install.sh');await fs.writeFile(script,posixBootstrap({manifestBytes:metadata,publicKey:null}));const result=spawnSync('/bin/sh',[script,'--allow-development'],{timeout:5000,env:{PATH:process.env.PATH,HOME:process.env.HOME,XDG_DATA_HOME:join(root,'data'),XDG_CONFIG_HOME:join(root,'config'),TMPDIR:root}});assert.equal(result.status,0,result.stderr.toString());}finally{await fs.rm(root,{recursive:true,force:true});}});

test('source-bound bootstrap accepts exact release bytes without a signature or development flag',async()=>{
  const root=await fs.mkdtemp(join(tmpdir(),'viewer-source-release-'));
  try {
    const release:AssetManifest={...manifest,format:'jai.fabric-explorer.asset/2',status:'release',repository:'leogalambos/JAI',releaseTag:'release@26.12.4'};
    const bytes=encodeManifest(release);
    const script=posixBootstrap({manifestBytes:bytes,publicKey:null});
    assert.match(script,/--manifest-sha256=\$manifest_digest/);
    assert.doesNotMatch(script,/manifest\.sig|distributor-key\.pem/);
    await fs.writeFile(join(root,'viewer.tar.gz'),asset);
    await fs.writeFile(join(root,'viewer.tar.gz.manifest.json'),bytes);
    const scriptPath=join(root,'install.sh');await fs.writeFile(scriptPath,script);
    const run=()=>spawnSync('/bin/sh',[scriptPath,'--dry-run'],{env:{PATH:process.env.PATH,HOME:root}});
    assert.equal(run().status,0);
    await fs.writeFile(join(root,'viewer.tar.gz.manifest.json'),Buffer.concat([bytes,Buffer.from(' ')]));
    assert.notEqual(run().status,0);
    const windows=powershellBootstrap({manifestBytes:encodeManifest({...release,target:'win32-x64',asset:{...release.asset,fileName:'viewer.zip'}}),publicKey:null});
    assert.match(windows,/--manifest-sha256=[a-f0-9]{64}/);
    assert.doesNotMatch(windows,/manifest\.sig|distributor-key\.pem/);
  } finally {await fs.rm(root,{recursive:true,force:true});}
});
