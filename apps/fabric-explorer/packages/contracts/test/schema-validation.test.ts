// SPDX-License-Identifier: BSD-4-Clause
// Copyright (c) 2026 Leo Galambos and the Egothor team
// https://www.egothor.org
import { expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { assertShape } from '../src/schema-validation.js';

it('preserves the project licence notices in generated validators and declarations', () => {
  for (const file of ['validators.js', 'validators.d.ts']) {
    const source = readFileSync(new URL(`../generated/${file}`, import.meta.url), 'utf8');
    expect(source.split('\n').slice(0, 2)).toEqual([
      '// SPDX-License-Identifier: BSD-4-Clause',
      '// Copyright (c) 2026 Leo Galambos and the Egothor team',
    ]);
  }
});

it('runs the generated closed schema without coercion or extra-field removal', () => {
  const identity = { kind: 'finding', projectId: 'p', ledgerId: 'ledger', findingId: 'F-0001' };
  expect(() => assertShape('elementIdentity', identity)).not.toThrow();
  expect(() => assertShape('elementIdentity', { ...identity, authorityGranted: true })).toThrow();
  expect(() => assertShape('elementIdentity', { ...identity, findingId: 1 })).toThrow();
  expect(identity).toEqual({ kind: 'finding', projectId: 'p', ledgerId: 'ledger', findingId: 'F-0001' });
});
