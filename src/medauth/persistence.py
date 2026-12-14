"""Atomic workflow writes and metadata-only audit events for the local API."""

import sqlite3
from contextlib import contextmanager

from medauth.schemas import WorkflowResult


def setup_audit(db: sqlite3.Connection) -> None:
    db.executescript("""
        CREATE TABLE IF NOT EXISTS audit_events (
            event_id INTEGER PRIMARY KEY,
            occurred_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            request_id TEXT NOT NULL,
            event TEXT NOT NULL CHECK (event IN (
                'SUBMITTED', 'RETRIEVAL_COMPLETED', 'REVIEW_PAUSED', 'REVIEWED', 'FAILED'
            )),
            decision TEXT,
            error_code TEXT
        );
        CREATE INDEX IF NOT EXISTS audit_by_request ON audit_events(request_id, event_id);
    """)


@contextmanager
def transaction(db: sqlite3.Connection):
    # With Python 3.12 autocommit=True, the saver's Connection.commit() calls
    # are no-ops. Explicit SQL keeps graph writes and audit rows together.
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    finally:
        if db.in_transaction:
            db.execute("ROLLBACK")


def record_submission(db: sqlite3.Connection, result: WorkflowResult, *, retrieved: bool) -> None:
    events = [("SUBMITTED", None)]
    if retrieved:
        events.append(("RETRIEVAL_COMPLETED", None))
    if result.errors:
        events.extend(("FAILED", code) for code in result.errors)
    else:
        events.append(("REVIEW_PAUSED", None))
    db.executemany(
        "INSERT INTO audit_events (request_id, event, error_code) VALUES (?, ?, ?)",
        [(result.request_id, event, code) for event, code in events],
    )


def record_review(db: sqlite3.Connection, result: WorkflowResult) -> None:
    if result.reviewer_decision is None:
        raise ValueError("Review did not complete")
    db.execute(
        "INSERT INTO audit_events (request_id, event, decision) VALUES (?, 'REVIEWED', ?)",
        (result.request_id, result.reviewer_decision.decision),
    )
