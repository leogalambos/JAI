// SPDX-License-Identifier: BSD-4-Clause
// Copyright (c) 2026 Leo Galambos and the Egothor team
// https://www.egothor.org
/** Source-entry planning and fail-fast contracts; no dependency installation or product compilation. */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, existsSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve, join } from 'node:path';
import { spawnSync } from 'node:child_process';
import { currentTarget, sourceOptions, sourcePlan, installFromSource, npmCli } from '../install-from-source.mjs';
const root = resolve(import.meta.dirname, '../../../..');
const ports = overrides => ({ root, node: '/host path/node', npm: '/host path/npm/bin/npm-cli.js', nodeVersion: '24.22.2', npmVersion: '11.21.2', output: join(tmpdir(), `source-viewer-unwritten-${process.pid}`), log() {}, ...overrides });
test('a Windows source plan selects one exact archive and preserves consent and paths', () => {
  const target = currentTarget('win32', 'x64');
  assert.equal(target, 'win32-x64');
  assert.deepEqual(sourceOptions(['--build', '--allow-development', '--dry-run']), { dryRun: true });
  assert.throws(() => sourceOptions(['--build']), /explicit --build --allow-development/);
  const host = ports({ target, output: join(tmpdir(), 'viewer output') });
  const plan = sourcePlan(host);
  assert.deepEqual(plan[7], {
    program: host.node,
    args: [join(root, 'apps/fabric-explorer/packaging/package.mjs'), target, host.output],
    cwd: root,
  });
  assert.equal(plan.at(-1).program, 'powershell.exe');
  assert.match(plan.at(-1).args[2], /win32-x64\.zip\.install\.ps1$/);
  assert.equal(plan.at(-1).args[3], '-AllowDevelopment');
});

test('all five exact targets retain arguments with spaces and only package the current combination', () => {
  for (const [platform, architecture] of [['linux','x64'],['linux','arm64'],['darwin','x64'],['darwin','arm64'],['win32','x64']]) {
    const target = currentTarget(platform, architecture); const plan = sourcePlan(ports({ target }));
    const packaging = plan.find(row => row.args[0].endsWith('/package.mjs')); assert.equal(packaging.args[1], target); assert(!packaging.args.includes('all'));
    assert(plan.some(row => row.args[0].endsWith('/check-built-contracts.mjs'))); assert(!plan.some(row => row.args[0].endsWith('/prepare-sigma.mjs'))); assert.equal(plan[0].program, '/host path/node'); assert.equal(plan[0].args[0], '/host path/npm/bin/npm-cli.js'); assert(plan[0].args.includes('--ignore-scripts'));
    assert.equal(plan.at(-1).program, platform === 'win32' ? 'powershell.exe' : 'sh'); assert(plan.at(-1).args.some(arg => arg.includes('.install.')));
  }
});
test('unsupported targets and missing explicit flags stop before execution', () => {
  for (const pair of [['win32','arm64'],['freebsd','x64'],['linux','ia32']]) assert.throws(() => currentTarget(...pair), /Unsupported/);
  for (const args of [[],['--build'],['--allow-development'],['--build','--allow-development','--uninstall'],['--build','--allow-development','--build']]) assert.throws(() => sourceOptions(args));
});
test('dry run writes nothing and invokes neither build commands nor prerequisite probes', () => {
  let called = 0; const host = ports({ platform: 'linux', architecture: 'x64', run() { called++; }, probe() { called++; } });
  const result = installFromSource(['--build','--allow-development','--dry-run'], host);
  assert.equal(result.dryRun, true); assert.equal(called, 0); assert.equal(existsSync(host.output), false);
});
test('source builds accept the minimum, Fedora tools and newer stable toolchains', () => {
  for (const [nodeVersion, npmVersion] of [['24.0.0','11.0.0'], ['24.18.0','11.16.0'], ['24.22.2','11.21.2'], ['24.22.3','11.21.3'], ['26.0.0','12.0.0'], ['24.100.0','11.100.0']]) {
    let ran = 0;
    const result = installFromSource(['--build','--allow-development'], ports({ nodeVersion, npmVersion, probe: () => 'GNU tar available', run() { ran++; } }));
    assert.equal(result.development, true); assert.equal(ran, result.commands.length);
  }
});
test('unsupported, malformed and prerelease toolchains reject before probes or build writes', () => {
  for (const versions of [{ nodeVersion: '23.99.99' }, { npmVersion: '10.99.99' }, { nodeVersion: '24.0' }, { npmVersion: '11.invalid.0' }, { nodeVersion: '26.0.0-rc.1' }, { npmVersion: '12.0.0-beta.1' }]) {
    let calls = 0;
    assert.throws(() => installFromSource(['--build','--allow-development'], ports({ ...versions, probe() { calls++; }, run() { calls++; } })), /requires/);
    assert.equal(calls, 0);
  }
});
test('clone source dry-run accepts the actual host Node and npm without installing', { skip: process.platform === 'win32' }, () => {
  const result = spawnSync('/bin/sh', [join(root, 'install-viewer.sh'), '--build', '--allow-development', '--dry-run'], { encoding: 'utf8', env: { ...process.env, JAI_VIEWER_NODE: process.execPath } });
  assert.equal(result.status, 0, result.stderr); assert.equal(JSON.parse(result.stdout).dryRun, true);
});
test('wrong host versions and missing prerequisites reject before the first build write', () => {
  for (const versions of [{ nodeVersion: '23.99.99' }, { npmVersion: '10.99.99' }]) assert.throws(() => installFromSource(['--build','--allow-development'], ports(versions)), /requires/);
  let ran = 0; assert.throws(() => installFromSource(['--build','--allow-development'], ports({ platform: 'darwin', architecture: 'arm64', probe: program => program === 'tar' ? 'bsdtar' : 'available', run() { ran++; } })), /GNU tar/); assert.equal(ran, 0);
  assert.throws(() => installFromSource(['--build','--allow-development'], ports({ probe() { throw new Error('missing tool'); }, run() { ran++; } })), /missing tool/); assert.equal(ran, 0);
});
test('the first failed build command stops all later packaging and installation commands', () => {
  const calls = []; assert.throws(() => installFromSource(['--build','--allow-development'], ports({ probe: () => 'GNU tar available', run(program,args) { calls.push({program,args}); throw new Error('npm rejected lockfile'); } })), /npm rejected/); assert.equal(calls.length, 1); assert.equal(calls[0].args[1], 'ci');
});
test('host npm override resolves an existing JavaScript CLI without shell quoting', () => {
  const directory = mkdtempSync(join(tmpdir(), 'viewer npm & path-')); try { const cli = join(directory, 'npm-cli.js'); writeFileSync(cli, ''); assert.equal(npmCli({ env: { JAI_VIEWER_NPM_CLI: cli }, node: '/unused/node' }), cli); assert.throws(() => npmCli({ env: { JAI_VIEWER_NPM_CLI: join(directory, 'missing.js') } }), /missing/); } finally { rmSync(directory, { recursive: true }); }
});
test('POSIX prebuilt route is Node-free, preserves path metacharacters and dry-run never executes the sidecar', { skip: process.platform === 'win32' }, () => {
  const base = mkdtempSync(join(tmpdir(), 'viewer-entry-')); try {
    const packages = join(base, 'packages & literal'); mkdirSync(packages); const marker = join(base, 'called');
    const sidecar = join(packages, `jai-fabric-explorer-test-${process.platform}-${process.arch}.tar.gz.install.sh`); writeFileSync(sidecar, `#!/bin/sh\nprintf '%s\\n' "$@" > '${marker}'\n`);
    const args = [join(root, 'install-viewer.sh'), '--package-dir', packages, '--allow-development'];
    const dry = spawnSync('/bin/sh', [...args, '--dry-run'], { encoding: 'utf8', env: { ...process.env, JAI_VIEWER_NODE: '/missing/node' } }); assert.equal(dry.status, 0, dry.stderr); assert(!existsSync(marker));
    const install = spawnSync('/bin/sh', args, { encoding: 'utf8', env: { ...process.env, JAI_VIEWER_NODE: '/missing/node' } }); assert.equal(install.status, 0, install.stderr); assert(existsSync(marker));
    const missing = spawnSync('/bin/sh', [join(root, 'install-viewer.sh')], { encoding: 'utf8' }); assert.equal(missing.status, 2); assert.match(missing.stderr, /--build/);
  } finally { rmSync(base, { recursive: true }); }
});
