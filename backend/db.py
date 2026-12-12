"""The SQLite database: its schema and queries. Amounts are stored in cents."""

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

from backend.models import Claim, ClaimSummary, Handler, PaymentStatus

DEFAULT_PATH = Path(__file__).parent / "undercover.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    payout_approval_limit INTEGER NOT NULL,
    policy_wording TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS records (
    kind TEXT NOT NULL,
    id TEXT NOT NULL,
    record TEXT NOT NULL,
    PRIMARY KEY (kind, id)
);
CREATE TABLE IF NOT EXISTS claims (
    position INTEGER PRIMARY KEY,
    claim_id TEXT NOT NULL UNIQUE,
    record TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    claim_id TEXT PRIMARY KEY,
    outcome TEXT NOT NULL,
    payout INTEGER NOT NULL,
    calculation TEXT NOT NULL,
    reason TEXT NOT NULL,
    policy_section INTEGER NOT NULL,
    decided_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS payments (
    claim_id TEXT PRIMARY KEY,
    amount INTEGER NOT NULL,
    paid_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sign_offs (
    claim_id TEXT PRIMARY KEY,
    handler_id TEXT NOT NULL,
    handler_name TEXT NOT NULL,
    signed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    event_id INTEGER PRIMARY KEY,
    claim_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
)
"""

CLEAR = """
DELETE FROM settings;
DELETE FROM records;
DELETE FROM claims;
DELETE FROM decisions;
DELETE FROM payments;
DELETE FROM sign_offs;
DELETE FROM events
"""


@contextmanager
def transaction(mode: str = "IMMEDIATE") -> Iterator[sqlite3.Connection]:
    """Open a connection for one transaction, which an exception rolls back."""
    path = os.getenv("DATABASE_PATH") or DEFAULT_PATH
    with closing(sqlite3.connect(path, isolation_level=None)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute(f"BEGIN {mode}")
        yield db


def list_claims(db: sqlite3.Connection) -> list[ClaimSummary]:
    rows = db.execute("SELECT record, status FROM claims ORDER BY position")
    return [
        ClaimSummary(**json.loads(row["record"]), status=row["status"]) for row in rows
    ]


def list_handlers(db: sqlite3.Connection) -> list[Handler]:
    rows = db.execute("SELECT record FROM records WHERE kind = 'handler' ORDER BY id")
    return [Handler(**json.loads(row["record"])) for row in rows]


def get_claim(db: sqlite3.Connection, claim_id: str) -> Claim | None:
    row = db.execute(
        "SELECT record, status FROM claims WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if row is None:
        return None
    claim = json.loads(row["record"])
    policy = _record(db, "policy", claim["policy_id"])
    decision = _row(db, "SELECT * FROM decisions WHERE claim_id = ?", claim_id)
    payment = _row(db, "SELECT * FROM payments WHERE claim_id = ?", claim_id)
    events = db.execute(
        "SELECT * FROM events WHERE claim_id = ? ORDER BY event_id", (claim_id,)
    )
    return Claim.model_validate(
        claim
        | {
            "status": row["status"],
            "policy": policy,
            "plan": _record(db, "plan", policy["plan"]),
            "add_ons": [_record(db, "add_on", name) for name in policy["add_ons"]],
            "customer": _record(db, "customer", claim["customer_id"]),
            "decision": decision and decision | {"payout": decision["payout"] / 100},
            "payment_status": _payment_status(row["status"], decision, payment),
            "payment": payment and payment | {"amount": payment["amount"] / 100},
            "sign_off": _row(
                db, "SELECT * FROM sign_offs WHERE claim_id = ?", claim_id
            ),
            "events": [dict(event) for event in events],
        }
    )


def policy_wording(db: sqlite3.Connection) -> str:
    return db.execute("SELECT policy_wording FROM settings").fetchone()[0]


def _record(db: sqlite3.Connection, kind: str, record_id: str) -> dict[str, Any]:
    row = db.execute(
        "SELECT record FROM records WHERE kind = ? AND id = ?", (kind, record_id)
    ).fetchone()
    return json.loads(row["record"])


def _row(db: sqlite3.Connection, query: str, claim_id: str) -> dict[str, Any] | None:
    row = db.execute(query, (claim_id,)).fetchone()
    return dict(row) if row else None


def _payment_status(
    status: str, decision: dict[str, Any] | None, payment: dict[str, Any] | None
) -> PaymentStatus:
    if payment:
        return "paid"
    if decision is None or decision["outcome"] != "approve":
        return "none"
    return "on_hold" if status == "waiting_for_sign_off" else "due"
