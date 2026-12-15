-- SPDX-License-Identifier: BSD-4-Clause
-- Copyright (c) 2026 Leo Galambos and the Egothor team
-- https://www.egothor.org
-- Fictional purchasing tenant. All grant times use UTC.
PRAGMA foreign_keys = ON;
CREATE TABLE subjects (
    id TEXT PRIMARY KEY,
    employment TEXT NOT NULL CHECK (employment IN ('active', 'leaver'))
);
CREATE TABLE grants (
    subject_id TEXT NOT NULL REFERENCES subjects(id),
    entitlement TEXT NOT NULL,
    expires_at TEXT,
    PRIMARY KEY (subject_id, entitlement)
);
CREATE TABLE decisions (
    request_id TEXT PRIMARY KEY,
    reviewer TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('approved', 'denied')),
    reason TEXT NOT NULL
);
CREATE TABLE audit_events (
    event_id INTEGER PRIMARY KEY,
    subject_id TEXT NOT NULL REFERENCES subjects(id),
    entitlement TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('grant', 'revoke')),
    actor TEXT NOT NULL,
    event_time TEXT NOT NULL,
    request_id TEXT NOT NULL REFERENCES decisions(request_id)
);
INSERT INTO subjects VALUES ('ava', 'active'), ('ben', 'active'), ('casey', 'leaver');
INSERT INTO grants VALUES ('ava', 'requester', NULL), ('ben', 'iam-operator', NULL),
    ('casey', 'purchase-approver', NULL);
