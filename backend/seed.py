"""Seeds the database from UnderCover's records. `-m backend.seed` resets the queue."""

import json
import sqlite3
from pathlib import Path
from typing import Any

from backend.db import CLEAR, SCHEMA, cents, transaction

DATA = Path(__file__).parents[1] / "data"


def prepare(data: Path = DATA) -> None:
    """Create the tables and seed them, unless they already hold a queue."""
    with transaction() as db:
        _create_tables(db)
        if db.execute("SELECT 1 FROM claims").fetchone() is None:
            _seed(db, data)


def reset(data: Path = DATA) -> None:
    """Return every claim to the state it was seeded in."""
    with transaction() as db:
        _create_tables(db)
        for statement in CLEAR.split(";"):
            db.execute(statement)
        _seed(db, data)


def _create_tables(db: sqlite3.Connection) -> None:
    for statement in SCHEMA.split(";"):
        db.execute(statement)


def _seed(db: sqlite3.Connection, data: Path) -> None:
    def load(name: str) -> Any:
        return json.loads((data / name).read_text(encoding="utf-8"))

    wording = (data / "policy_wording.md").read_text(encoding="utf-8")
    limit = cents(load("company.json")["payout_approval_limit"])
    db.execute("INSERT INTO settings VALUES (?, ?)", (limit, wording))

    plans = load("plans.json")
    for kind, key, records in (
        ("plan", "plan", plans["plans"]),
        ("add_on", "add_on", plans["add_ons"]),
        ("policy", "policy_id", load("policies.json")),
        ("customer", "customer_id", load("customers.json")),
        ("handler", "handler_id", load("handlers.json")),
    ):
        db.executemany(
            "INSERT INTO records VALUES (?, ?, ?)",
            [(kind, record[key], json.dumps(record)) for record in records],
        )

    for claim in load("claims.json"):
        del claim["status"]
        db.execute(
            "INSERT INTO claims (claim_id, record, status) VALUES (?, ?, 'waiting')",
            (claim["claim_id"], json.dumps(claim)),
        )


if __name__ == "__main__":
    reset()
    print("The queue is reset. Every claim is waiting.")
