// SPDX-License-Identifier: BSD-4-Clause
// Copyright (c) 2026 Leo Galambos and the Egothor team
/** Verify published bid inputs, capacity stress and invoice-to-receipt timing. */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { setImmediate as flush } from 'node:timers/promises';
import { calculate } from '../docs/demonstrations/managed-search/bid-model.mjs';

const data = JSON.parse(readFileSync(new URL('../docs/demonstrations/managed-search/calculator-data.json', import.meta.url)));

class SheetElement extends EventTarget {
    children = [];
    attributes = new Map();
    append(child) { this.children.push(child); }
    replaceChildren(child) { this.children = [child]; }
    setAttribute(name, value) { this.attributes.set(name, value); }
    getAttribute(name) { return this.attributes.get(name); }
    querySelectorAll() {
        return this.children.flatMap(child => [child, ...child.querySelectorAll()]);
    }
    focus() { this.focused = true; }
    click() { this.dispatchEvent(new Event('click')); }
}

function mountWorkbook(context) {
    const sheet = new SheetElement();
    const tabs = new SheetElement();
    const status = new SheetElement();
    const reset = new SheetElement();
    const nodes = { '#sheet': sheet, '#sheets': tabs, '#status': status, '#reset': reset };
    const original = { document: globalThis.document, Node: globalThis.Node, fetch: globalThis.fetch };
    context.after(() => {
        for (const [name, value] of Object.entries(original)) {
            if (value === undefined) delete globalThis[name];
            else globalThis[name] = value;
        }
    });
    globalThis.Node = SheetElement;
    globalThis.document = { querySelector: id => nodes[id], createElement: () => new SheetElement() };
    const fetch = context.mock.fn(async () => ({ ok: true, json: async () => data }));
    globalThis.fetch = fetch;
    return { sheet, tabs, status, reset, fetch };
}

const validControl = () => true;
const requestArguments = call => call.arguments;
const reviewedPrice = cell => cell.textContent === '240,262.48';
const targetMargin = node => node.getAttribute('aria-label') === 'Target margin (%)';

test('workbook renders verified prices and resets a local margin edit', async (context) => {
    const { sheet, tabs, status, reset, fetch } = mountWorkbook(context);
    await import('../docs/demonstrations/managed-search/workbook.mjs');
    await flush();
    assert.deepEqual(fetch.mock.calls.map(requestArguments), [['calculator-data.json']]);
    assert.equal(tabs.children.length, 6);
    tabs.children[4].click();
    assert.equal(sheet.children[0].textContent, 'Prices');
    assert.equal(tabs.children[4].getAttribute('aria-selected'), 'true');
    assert.ok(sheet.querySelectorAll().some(reviewedPrice));
    tabs.children[1].click();
    const control = sheet.querySelectorAll().find(targetMargin);
    const baseline = control.value;
    control.value = '10';
    control.valueAsNumber = 10;
    control.checkValidity = validControl;
    control.dispatchEvent(new Event('change'));
    assert.match(status.textContent, /Scenario edits are local/);
    tabs.children[4].click();
    assert.ok(!sheet.querySelectorAll().some(reviewedPrice));
    reset.click();
    assert.ok(sheet.querySelectorAll().some(reviewedPrice));
    assert.match(status.textContent, /Reviewed inputs loaded/);
    assert.equal(data.policy.margin * 100, baseline);
});

const neverBilled = row => row.ctb === 0 && row.rtb === 0 && row.receipt === 0;
const noMargin = row => row.total === 0 && row.margin === null && row.stressedMargin === null;

const zeroCost = {
    ...data,
    roles: data.roles.map(role => ({ ...role, rate: 0 })),
    support: data.support.map(tier => ({ ...tier, other: 0 })),
    policy: { ...data.policy, platform: 0, pilot: 0 },
};

test('a zero-cost scenario leaves margins undefined and never bills a customer', () => {
    const result = calculate(zeroCost);
    assert.equal(result.prices.length, 6);
    assert.equal(result.prices.every(noMargin), true);
    assert.equal(result.cash.every(neverBilled), true);
    assert.equal(result.prices[0].total, 0);
    assert.equal(result.prices[0].margin, null);
    assert.equal(result.prices[0].stressedMargin, null);
    assert.equal(result.cash.at(-1).balance, 0);
    assert.equal(result.cash.at(-1).receipt, 0);
});

test('missing workbook inputs leave controls unavailable and show the guide fallback', async (context) => {
    const sheet = new SheetElement();
    const tabs = new SheetElement();
    const status = new SheetElement();
    const reset = new SheetElement();
    reset.disabled = true;
    const nodes = { '#sheet': sheet, '#sheets': tabs, '#status': status, '#reset': reset };
    const previous = { document: globalThis.document, fetch: globalThis.fetch };
    context.after(() => {
        if (previous.document === undefined) delete globalThis.document;
        else globalThis.document = previous.document;
        globalThis.fetch = previous.fetch;
    });
    globalThis.document = { querySelector: id => nodes[id], createElement: () => new SheetElement() };
    globalThis.fetch = context.mock.fn(async () => ({ ok: false, status: 404 }));
    await import('../docs/demonstrations/managed-search/workbook.mjs?missing-inputs');
    await flush();
    assert.equal(status.textContent, 'The calculator could not load. The workbook guide provides the reviewed baseline.');
    assert.deepEqual(tabs.children, []);
    assert.deepEqual(sheet.children, []);
    assert.equal(reset.disabled, true);
});

test('all six prices agree with the reviewed delivery and support choices', () => {
    const result = calculate(data);
    assert.deepEqual(result.options.map(row => [row.id, row.months, row.days, row.peak, row.ctb]), [
        ['A', 4, 185, 2.8, 182022.40],
        ['B', 5, 199, 2.2, 196074.67],
        ['C', 6, 203, 1.95, 201868.80],
    ]);
    assert.deepEqual(result.prices.map(row => row.total),
        [240262.48, 295302.40, 254314.75, 309354.67, 260108.88, 315148.80]);
});

test('lower availability exposes the specified shortages without repricing unchanged effort', () => {
    const inputs = structuredClone(data);
    inputs.roles.find(role => role.name === 'Engineer').capacity = 14;
    const result = calculate(inputs);
    assert.deepEqual(result.effort.filter(row => row.headroom < 0).map(row => [row.option, row.headroom]),
        [['A', -2], ['A', -2], ['B', -1]]);
    assert.deepEqual(result.prices, calculate(data).prices);
});

test('each schedule collects all invoices exactly once, one period after billing', () => {
    const result = calculate(data);
    for (const price of result.prices) {
        const months = result.cash.filter(row => row.option === price.option && row.tier === price.tier);
        assert.equal(months[0].receipt, 0);
        assert.equal(months.at(-1).cost, 0);
        assert.equal(months.at(-1).ctb + months.at(-1).rtb, 0);
        assert.equal(months.reduce((sum, row) => sum + Math.round(row.receipt * 100), 0),
            Math.round(price.total * 100));
        for (let index = 1; index < months.length; index += 1) {
            assert.equal(Math.round(months[index].receipt * 100),
                Math.round((months[index - 1].ctb + months[index - 1].rtb) * 100));
        }
    }
});
