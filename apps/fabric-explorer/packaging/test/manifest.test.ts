// SPDX-License-Identifier: BSD-4-Clause
// Copyright (c) 2026 Leo Galambos and the Egothor team
// https://www.egothor.org
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createHash,generateKeyPairSync,sign} from 'node:crypto';
import {runtimeExecutable, validateRelativePath} from '../manifest.ts';
import {encodeManifest,sha256,signatureKeyId,parseManifest,verifyManifest,parseInventory,validateLink,type AssetManifest} from '../manifest.ts';

test('key identity hashes the canonical Ed25519 public key independently of PEM line endings', () => {
  const {publicKey} = generateKeyPairSync('ed25519');
  const pem = publicKey.export({format:'pem', type:'spki'}).toString();
  const der = publicKey.export({format:'der', type:'spki'});
  const expected = createHash('sha256').update(der).digest('hex');
  assert.equal(signatureKeyId(pem), expected);
  assert.equal(signatureKeyId(pem.replaceAll('\n', '\r\n')), expected);
});
const manifest:AssetManifest={format:'jai.fabric-explorer.asset/1',status:'release',product:'jai-fabric-explorer',productVersion:'1.0.0',target:'linux-x64',sourceRevision:{commit:'a'.repeat(40),dirty:false,closureSha256:'e'.repeat(64)},signatureKeyId:'f'.repeat(64),notices:{fileName:'notices/third-party.txt',sha256:sha256(Buffer.from('{}'))},runtime:{name:'electron',version:'45.2.3',archiveSha256:'a'.repeat(64)},asset:{fileName:'viewer.tar.gz',byteLength:123,sha256:'b'.repeat(64)},inventory:{fileName:'inventory.json',byteLength:123,sha256:'c'.repeat(64)},sbom:{fileName:'notices/sbom.json',sha256:'d'.repeat(64)}};
test('signature binds exact bytes and fixed key',()=>{const {publicKey,privateKey}=generateKeyPairSync('ed25519');const key=publicKey.export({format:'pem',type:'spki'}).toString();const signed={...manifest,signatureKeyId:signatureKeyId(key)};const bytes=encodeManifest(signed);const sig=sign(null,bytes,privateKey);assert.deepEqual(verifyManifest(bytes,sig,key,false),signed);assert.throws(()=>verifyManifest(Buffer.concat([bytes,Buffer.from(' ')]),sig,key,false));assert.throws(()=>verifyManifest(bytes,sig,null,false));});
test('runtime executable addresses are relative and reject traversal', () => {
  const path = runtimeExecutable('darwin-arm64');
  assert.equal(path, 'runtime/Electron.app/Contents/MacOS/Electron');
  assert.doesNotThrow(() => validateRelativePath(path));
  assert.throws(() => validateRelativePath('runtime/../Electron'));
  assert.throws(() => validateRelativePath('runtime//electron'));
});

test('unsigned requires explicit development and flag',()=>{assert.throws(()=>verifyManifest(encodeManifest(manifest),null,null,true));const bytes=encodeManifest({...manifest,status:'development',signatureKeyId:null});assert.throws(()=>verifyManifest(bytes,null,null,false));assert.equal(verifyManifest(bytes,null,null,true).status,'development');});
test('closed schema and bounds reject unsupported metadata',()=>{assert.throws(()=>parseManifest(Buffer.from(JSON.stringify({...manifest,extra:true}))));assert.throws(()=>parseManifest(encodeManifest({...manifest,asset:{...manifest.asset,fileName:'../bad'}})));assert.throws(()=>parseManifest(Buffer.alloc(65537)));});
test('safe framework symlinks preserved and escapes rejected',()=>{validateLink('runtime/Electron.app/Frameworks/F.framework/F','Versions/Current/F');assert.throws(()=>validateLink('runtime/link','../../escape'));assert.throws(()=>validateLink('runtime/link','/host'));});
test('inventory requires unique ordered entries and complete shapes',()=>{const value={format:'jai.fabric-explorer.inventory/1',productVersion:'1',target:'linux-x64',entries:[{path:'app',kind:'directory',mode:493},{path:'app/main.cjs',kind:'file',size:0,sha256:'a'.repeat(64),mode:420}]};assert.equal(parseInventory(Buffer.from(JSON.stringify(value))).entries.length,2);assert.throws(()=>parseInventory(Buffer.from(JSON.stringify({...value,entries:[...value.entries].reverse()}))));assert.throws(()=>parseInventory(Buffer.from(JSON.stringify({...value,entries:[...value.entries,value.entries[1]]}))));});
test('relative path bounds and fixed runtime executable map',async()=>{const {validateRelativePath,runtimeExecutable}=await import('../manifest.ts');validateRelativePath('a'.repeat(4096));assert.throws(()=>validateRelativePath('a'.repeat(4097)));for(const path of ['','../a','/a','a\\b','C:a','a//b','a/./b'])assert.throws(()=>validateRelativePath(path));assert.equal(runtimeExecutable('linux-x64'),'runtime/electron');assert.equal(runtimeExecutable('linux-arm64'),'runtime/electron');assert.equal(runtimeExecutable('win32-x64'),'runtime/electron.exe');assert.equal(runtimeExecutable('darwin-x64'),'runtime/Electron.app/Contents/MacOS/Electron');assert.equal(runtimeExecutable('darwin-arm64'),'runtime/Electron.app/Contents/MacOS/Electron');});
test('manifest rejects declared inventory cap plus one before payload inspection',()=>{assert.throws(()=>encodeManifest({...manifest,inventory:{...manifest.inventory,byteLength:16*1024*1024+1}}));assert.equal(parseManifest(encodeManifest({...manifest,inventory:{...manifest.inventory,byteLength:16*1024*1024}})).inventory.byteLength,16*1024*1024);});

test('source-bound release verifies reviewed digest without a distributor key',()=>{
  const release:AssetManifest={...manifest,format:'jai.fabric-explorer.asset/2',releaseTag:'release@26.12.4',repository:'leogalambos/JAI',signatureKeyId:null};
  const bytes=encodeManifest(release);
  assert.deepEqual(verifyManifest(bytes,null,null,false,sha256(bytes)),release);
  assert.throws(()=>verifyManifest(bytes,null,null,true));
  assert.throws(()=>verifyManifest(Buffer.concat([bytes,Buffer.from(' ')]),null,null,false,sha256(bytes)));
  assert.throws(()=>verifyManifest(bytes,null,null,false,'0'.repeat(64)));
  assert.throws(()=>verifyManifest(bytes,Buffer.alloc(64),null,false,sha256(bytes)));
  assert.throws(()=>encodeManifest({...release,sourceRevision:{...release.sourceRevision,dirty:true}}));
  assert.throws(()=>encodeManifest({...release,repository:'other/JAI'}));
  assert.throws(()=>encodeManifest({...release,releaseTag:'release@latest'}));
  assert.throws(()=>encodeManifest({...release,status:'development'}));
});
