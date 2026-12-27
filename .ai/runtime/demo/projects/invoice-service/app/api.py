# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Request handlers. Each takes the authenticated user and the request parameters."""
from app import invoices, storage


def create_invoice(user, invoice_id, lines):
    """Return the persisted total and propagate invalid input or database failures."""
    amount = invoices.total(lines)
    storage.save(invoice_id, user, amount)
    return {"status": "created", "amount": amount}


def get_invoice(user, invoice_id):
    """Return a single invoice only to its authenticated owner."""
    row = storage.get(invoice_id)
    if row is None or row[1] != user:
        return {"status": "not found"}
    return {"id": row[0], "customer": row[1], "amount": row[2]}


def list_invoices(user, customer):
    """Return only the authenticated customer's invoices."""
    if user != customer:
        return []
    return [{"id": r[0], "amount": r[2]} for r in storage.find_by_customer(user)]


def delete_invoice(user, invoice_id):
    """Delete an owned invoice without disclosing whether a foreign invoice exists."""
    if not storage.delete(invoice_id, user):
        return {"status": "not found"}
    return {"status": "deleted"}
