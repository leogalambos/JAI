# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the educational invoice service using isolated local SQLite data."""
from contextlib import closing
from pathlib import Path
import sqlite3

import pytest

DEMO = Path(__file__).resolve().parents[1] / '.ai/runtime/demo/projects/invoice-service'


@pytest.fixture
def store(monkeypatch, tmp_path):
    """Point the sample service at a fresh database for one test."""
    monkeypatch.syspath_prepend(str(DEMO))
    from app import storage
    monkeypatch.setattr(storage, 'DATABASE_PATH', str(tmp_path / 'fixture.sqlite'))
    with closing(storage.connect()) as db:
        db.execute('CREATE TABLE invoices (id TEXT PRIMARY KEY, customer TEXT, amount REAL)')
    return storage


def test_gateway_simulates_the_selected_delay_before_approval(monkeypatch):
    """Control the demo's simulated latency without real time or a payment provider."""
    monkeypatch.syspath_prepend(str(DEMO))
    from app import payments
    observed = []
    monkeypatch.setattr(payments.random, 'uniform', lambda low, high: (low + high) / 2)
    monkeypatch.setattr(payments.time, 'sleep', observed.append)
    assert payments.Gateway().authorise(25) == 'approved'
    assert observed == [(0.02 + 0.15) / 2]


@pytest.mark.integration
def test_invoice_lifecycle_and_owner_lookup(store):
    """Check persisted totals, owner-scoped lookup, collection and deletion."""
    from app import api
    lines = [{'quantity': 2, 'unit_price': 500}]
    assert api.create_invoice('Dana', 'A', lines) == {'status': 'created', 'amount': 1000}
    assert store.get('A') == ('A', 'Dana', 1000)
    assert api.get_invoice('Taylor', 'A') == {'status': 'not found'}
    assert api.get_invoice('Dana', 'A') == {'id': 'A', 'customer': 'Dana', 'amount': 1000}
    assert api.list_invoices('Dana', 'Dana') == [{'id': 'A', 'amount': 1000}]
    assert api.delete_invoice('Dana', 'A') == {'status': 'deleted'}
    assert api.get_invoice('Dana', 'A') == {'status': 'not found'}


@pytest.mark.integration
def test_storage_duplicate_rollback_and_isolation(store):
    """A rejected duplicate cannot replace existing data or affect another customer."""
    store.save('A', 'Dana', 3)
    store.save('B', 'Taylor', 4)
    with pytest.raises(sqlite3.IntegrityError):
        store.save('A', 'Taylor', 9)
    assert store.find_by_customer('Dana') == [('A', 'Dana', 3)]
    assert not store.delete('A', 'Taylor')
    assert store.delete('A', 'Dana')
    assert store.get('A') is None and store.get('B') == ('B', 'Taylor', 4)


def test_invoice_arithmetic(monkeypatch):
    """Check the discount threshold and the unweighted unit price."""
    monkeypatch.syspath_prepend(str(DEMO))
    from app import invoices
    lines = [{'quantity': 2, 'unit_price': 500}, {'quantity': 1, 'unit_price': 10}]
    assert invoices.line_total(2, 500) == 1000
    assert invoices.total(lines) == 959.5
    assert invoices.average_unit_price(lines) == 255


@pytest.mark.integration
def test_invoice_foreign_and_missing_records_are_indistinguishable(store):
    """Reject foreign collection and deletion without disclosing or modifying records."""
    from app import api
    store.save('A', 'Dana', 3)
    store.save('B', 'Taylor', 4)
    assert api.list_invoices('Taylor', 'Dana') == []
    assert api.list_invoices('Taylor', 'Taylor') == [{'id': 'B', 'amount': 4}]
    assert api.delete_invoice('Taylor', 'A') == {'status': 'not found'}
    assert api.delete_invoice('Taylor', 'missing') == {'status': 'not found'}
    assert store.get('A') == ('A', 'Dana', 3)
    assert api.delete_invoice('Dana', 'A') == {'status': 'deleted'}
    assert api.delete_invoice('Dana', 'A') == {'status': 'not found'}
    assert store.get('B') == ('B', 'Taylor', 4)


@pytest.mark.integration
def test_invoice_customer_name_is_literal(store):
    """A quoted customer name must match only the exact stored identity."""
    from app import api
    store.save('A', "O'Brien", 3)
    store.save('B', 'Taylor', 4)
    assert api.list_invoices("O'Brien", "O'Brien") == [{'id': 'A', 'amount': 3}]
    assert api.list_invoices('Taylor', "O'Brien") == []


@pytest.mark.integration
def test_invoice_creation_propagates_failures_without_false_success(store):
    """Preserve existing data after a duplicate insert or invalid line item."""
    from app import api
    store.save('A', 'Dana', 3)
    with pytest.raises(sqlite3.IntegrityError):
        api.create_invoice('Taylor', 'A', [{'quantity': 1, 'unit_price': 9}])
    with pytest.raises(KeyError, match='unit_price'):
        api.create_invoice('Taylor', 'B', [{'quantity': 1}])
    assert store.get('A') == ('A', 'Dana', 3)
    assert store.get('B') is None
