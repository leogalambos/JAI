// SPDX-License-Identifier: BSD-4-Clause
// Copyright (c) 2026 Leo Galambos and the Egothor team
// https://www.egothor.org
/** Document-bound sender authentication and fixed preload channel regressions. */
import { describe, expect, it, vi } from 'vitest';
import { authenticateSender, assertSafeArguments, CONTENT_SECURITY_POLICY, installSessionPolicy } from '../src/shell/security.js';
import type { SessionPolicyPort } from '../src/shell/security.js';
import { createBridge, CHANNELS } from '../src/shell/bridge.js';
describe('desktop policy', () => {
  it('authenticates exact sender, main frame, session and URL before payload work', () => {
    const sender = {}; const frame = {}; const session = {}; const trusted = { sender, frame, session, url: 'file:///application/index.html' }; const actual = { session, url: trusted.url, destroyed: false };
    expect(() => authenticateSender({ sender, senderFrame: frame }, trusted, actual)).not.toThrow();
    expect(() => authenticateSender({ sender: {}, senderFrame: frame }, trusted, actual)).toThrow('Sender rejected');
    expect(() => authenticateSender({ sender, senderFrame: {} }, trusted, actual)).toThrow('Sender rejected');
    expect(() => authenticateSender({ sender, senderFrame: frame }, trusted, { ...actual, session: {} })).toThrow();
    expect(() => authenticateSender({ sender, senderFrame: frame }, trusted, { ...actual, url: 'file:///other' })).toThrow();
    expect(() => authenticateSender({ sender, senderFrame: frame }, trusted, { ...actual, destroyed: true })).toThrow();
  });
  it('rejects boundary-weakening launch switches and restrictive CSP has no unsafe directives', () => {
    expect(() => assertSafeArguments(['app', '--no-sandbox'])).toThrow();
    expect(() => assertSafeArguments(['app', '--remote-debugging-port=9222'])).toThrow();
    expect(() => assertSafeArguments(['app', '--disable-web-security'])).toThrow();
    expect(() => assertSafeArguments(['app', '--inspect'])).toThrow();
    expect(() => assertSafeArguments(['app'])).not.toThrow(); expect(CONTENT_SECURITY_POLICY).toContain("connect-src 'none'"); expect(CONTENT_SECURITY_POLICY).not.toMatch(/unsafe-inline|unsafe-eval|https:/);
  });
  it('allows only exact immutable packaged assets and denies permissions and downloads', () => {
    const port = {
      resource: vi.fn<SessionPolicyPort['resource']>(),
      permissions: vi.fn<SessionPolicyPort['permissions']>(),
      downloads: vi.fn<SessionPolicyPort['downloads']>(),
    };
    const assets = new Set(['file:///app/index.html']);
    expect(() => installSessionPolicy(port, assets)).not.toThrow();
    const resource = port.resource.mock.calls[0]![0];
    const permission = port.permissions.mock.calls[0]![0];
    const download = port.downloads.mock.calls[0]![0];
    assets.add('https://example.test'); expect(resource('file:///app/index.html')).toBe(true);
    expect(resource('https://example.test')).toBe(false);
    expect(resource('file:///source.jsonl')).toBe(false);
    expect(resource('file:///app/index.html?x=1')).toBe(false);
    expect(resource('data:text/html,test')).toBe(false);
    expect(permission()).toBe(false); expect(download()).toBe(false);
  });
  it('exports frozen named methods and cannot choose arbitrary IPC channels', async () => {
    const invoke = vi.fn().mockResolvedValue({});
    const bridge = createBridge({ invoke });
    expect(bridge).toHaveProperty('getState');
    expect(Object.isFrozen(bridge)).toBe(true); expect(Object.keys(bridge).sort()).toEqual(['cancelRequest', 'cancelSelection', 'closeRoots', 'counts', 'details', 'dropQuery', 'filterProjection', 'getState', 'groups', 'importSnapshot', 'layout', 'lookup', 'neighbours', 'pageSource', 'path', 'pickRoots', 'refreshSnapshot', 'search', 'searchFindings', 'updatePreferences']);
    await bridge.getState(); expect(invoke.mock.calls).toEqual([[CHANNELS.state]]);
  });
});
