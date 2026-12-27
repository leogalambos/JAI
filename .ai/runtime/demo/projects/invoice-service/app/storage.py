# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""SQLite storage for invoices."""
from contextlib import closing
import sqlite3

from app.config import DATABASE_PATH


def connect():
    """Open the configured database for the caller to close."""
    return sqlite3.connect(DATABASE_PATH)


def save(invoice_id, customer, amount):
    """Insert a new invoice and roll back any unsuccessful write."""
    with closing(connect()) as db, db:
        db.execute("INSERT INTO invoices VALUES (?, ?, ?)", (invoice_id, customer, amount))


def find_by_customer(customer):
    """Match the exact customer identifier as a bound value."""
    with closing(connect()) as db:
        return db.execute("SELECT id, customer, amount FROM invoices WHERE customer = ?",
                          (customer,)).fetchall()


def get(invoice_id):
    """Read one invoice or return None for an unknown identifier."""
    with closing(connect()) as db:
        return db.execute("SELECT id, customer, amount FROM invoices WHERE id = ?", (invoice_id,)).fetchone()


def delete(invoice_id, customer):
    """Check ownership and delete in a single statement, returning whether a row changed."""
    with closing(connect()) as db, db:
        result = db.execute("DELETE FROM invoices WHERE id = ? AND customer = ?",
                            (invoice_id, customer))
        return result.rowcount > 0
