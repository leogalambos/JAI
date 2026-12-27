// SPDX-License-Identifier: BSD-4-Clause
// Copyright (c) 2026 Leo Galambos and the Egothor team
// https://www.egothor.org
/** Controlled UI polling prevents overlapping state reads and drops stale completions. */
import { afterEach, expect, it, vi } from 'vitest';
import { pollImportProgress } from '../src/renderer/import-progress.js';
import type { ImportProgress } from '../src/import/progress.js';
afterEach(() => vi.useRealTimers());
it('polls the existing state at one-second intervals with at most one read pending', async () => {
  vi.useFakeTimers(); let release!: (value: ImportProgress | undefined) => void;
  const read = vi.fn(() => new Promise<ImportProgress | undefined>(resolve => { release = resolve; })); const accept = vi.fn(); const stop = pollImportProgress(read, accept);
  expect(read).toHaveBeenCalledTimes(1); await vi.advanceTimersByTimeAsync(5000); expect(read).toHaveBeenCalledTimes(1);
  release(undefined); await Promise.resolve(); await vi.advanceTimersByTimeAsync(1000); expect(read).toHaveBeenCalledTimes(2); stop(); release(undefined);
});
function pendingProgress() {
  let release!: (value: ImportProgress) => void;
  const pending = new Promise<ImportProgress>(resolve => { release = resolve; });
  return { pending, release };
}

it('ignores late reads after cancellation or replacement and removes its timer', async () => {
  vi.useFakeTimers();
  const { pending, release } = pendingProgress();
  const read = vi.fn().mockReturnValue(pending);
  const accept = vi.fn();
  const stop = pollImportProgress(read, accept);
  expect(stop).toEqual(expect.any(Function));
  expect(read).toHaveBeenCalledOnce();
  expect(vi.getTimerCount()).toBe(1);
  stop(); stop(); release({ phase: 'complete', bytesRead: 0, totalBytes: 0, records: 0, factsProcessed: 0, sourcesCompleted: 1, totalSources: 1 }); await Promise.resolve();
  await vi.advanceTimersByTimeAsync(1000);
  expect(read).toHaveBeenCalledOnce(); expect(accept).not.toHaveBeenCalled(); expect(vi.getTimerCount()).toBe(0);
});
it('retains the owning request failure path when an observational poll fails', async () => {
  vi.useFakeTimers(); const accept = vi.fn(); const read = vi.fn(async () => { throw Error('State unavailable'); }); const stop = pollImportProgress(read, accept);
  await Promise.resolve(); await vi.advanceTimersByTimeAsync(1000); stop(); expect(read).toHaveBeenCalledTimes(2); expect(accept).not.toHaveBeenCalled();
});
