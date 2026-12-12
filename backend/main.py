"""The UnderCover backend."""

import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException

from backend import db, seed
from backend.models import Claim, ClaimSummary, Handler, Health, Text

INSTRUCTIONS = Path(__file__).parent / "instructions.md"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    seed.prepare()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


def find_claim(connection: sqlite3.Connection, claim_id: str) -> Claim:
    claim = db.get_claim(connection, claim_id)
    if claim is None:
        raise HTTPException(404, f"There is no claim {claim_id}.")
    return claim


@app.get("/api/health", operation_id="health")
def health() -> Health:
    """Check that the backend is running."""
    return Health(status="ok")


@app.get("/api/claims", operation_id="list_claims")
def list_claims() -> list[ClaimSummary]:
    """List every claim in queue order."""
    with db.transaction("DEFERRED") as connection:
        return db.list_claims(connection)


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str) -> Claim:
    """Get one claim in full."""
    with db.transaction("DEFERRED") as connection:
        return find_claim(connection, claim_id)


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers() -> list[Handler]:
    """List the claims handlers."""
    with db.transaction("DEFERRED") as connection:
        return db.list_handlers(connection)


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> Text:
    """Get the agent's instructions."""
    return Text(text=INSTRUCTIONS.read_text(encoding="utf-8"))


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> Text:
    """Get the policy wording."""
    with db.transaction("DEFERRED") as connection:
        return Text(text=db.policy_wording(connection))
