"""The UnderCover backend."""

import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path

from fastapi import FastAPI, HTTPException

from backend import db, seed
from backend.models import (
    Claim,
    ClaimSummary,
    DecisionRequest,
    Handler,
    Health,
    PaymentRequest,
    ReleaseRequest,
    SignOffRequest,
    Status,
    StepRequest,
    Text,
)

INSTRUCTIONS = Path(__file__).parent / "instructions.md"

STATUS_LABELS: dict[Status, str] = {
    "waiting": "waiting",
    "in_progress": "in progress",
    "waiting_for_sign_off": "waiting for sign-off",
    "decided": "decided",
}
OUTCOME_LABELS = {"approve": "Approved", "decline": "Declined", "refer": "Referred"}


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


def require_status(claim: Claim, status: Status) -> None:
    if claim.status != status:
        raise HTTPException(
            409,
            f"{claim.claim_id} is {STATUS_LABELS[claim.status]}. "
            f"This needs a claim that is {STATUS_LABELS[status]}.",
        )


def check_payment(claim: Claim, amount: Decimal) -> None:
    if claim.payment:
        raise HTTPException(409, f"{claim.claim_id} has already been paid.")
    if claim.decision is None or claim.decision.outcome != "approve":
        raise HTTPException(409, f"{claim.claim_id} has no approved payout to pay.")
    payout = claim.decision.payout
    if db.cents(amount) != db.cents(payout):
        raise HTTPException(
            409, f"The payment must equal the approved payout of {dollars(payout)}."
        )


def pay_approved_payout(connection: sqlite3.Connection, claim_id: str) -> Claim:
    payout = db.add_payment(connection, claim_id)
    db.add_event(connection, claim_id, "paid", f"Paid {dollars(payout / 100)}")
    return find_claim(connection, claim_id)


def dollars(amount: Decimal | float) -> str:
    return f"${amount:,.2f}"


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


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str) -> Claim:
    """Start work on a waiting claim."""
    with db.transaction() as connection:
        require_status(find_claim(connection, claim_id), "waiting")
        db.set_status(connection, claim_id, "in_progress")
        db.add_event(connection, claim_id, "started", "Started the claim")
        return find_claim(connection, claim_id)


@app.post("/api/claims/{claim_id}/events", operation_id="record_event")
def record_event(claim_id: str, body: StepRequest) -> Claim:
    """Record a step the agent took on a claim in progress."""
    with db.transaction() as connection:
        require_status(find_claim(connection, claim_id), "in_progress")
        db.add_event(connection, claim_id, "step", body.step)
        return find_claim(connection, claim_id)


@app.post("/api/claims/{claim_id}/decision", operation_id="decide_claim")
def decide_claim(claim_id: str, body: DecisionRequest) -> Claim:
    """Record the decision on a claim in progress, without paying it."""
    with db.transaction() as connection:
        require_status(find_claim(connection, claim_id), "in_progress")
        over_limit = db.cents(body.payout) > db.payout_approval_limit(connection)
        payout = f" {dollars(body.payout)}" if body.outcome == "approve" else ""
        db.add_decision(connection, claim_id, body)
        db.set_status(
            connection, claim_id, "waiting_for_sign_off" if over_limit else "decided"
        )
        db.add_event(
            connection,
            claim_id,
            "decided",
            f"{OUTCOME_LABELS[body.outcome]}{payout} under section "
            f"{body.policy_section}",
        )
        return find_claim(connection, claim_id)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, body: PaymentRequest) -> Claim:
    """Pay the approved payout of a claim that needs no sign-off."""
    with db.transaction() as connection:
        claim = find_claim(connection, claim_id)
        if claim.payment_status != "on_hold":
            check_payment(claim, body.amount)
            return pay_approved_payout(connection, claim_id)
        db.add_event(
            connection,
            claim_id,
            "payment_blocked",
            f"Blocked a payment of {dollars(body.amount)} until a handler signs off",
        )
        limit = db.payout_approval_limit(connection) / 100
    # Raised outside the transaction, so that the event is kept.
    raise HTTPException(
        409,
        f"A payout over {dollars(limit)} needs a handler's sign-off before it is paid.",
    )


@app.post("/api/claims/{claim_id}/release", operation_id="release_claim")
def release_claim(claim_id: str, body: ReleaseRequest) -> Claim:
    """Return a claim in progress to the queue."""
    with db.transaction() as connection:
        require_status(find_claim(connection, claim_id), "in_progress")
        db.set_status(connection, claim_id, "waiting")
        db.add_event(connection, claim_id, "released", body.reason)
        return find_claim(connection, claim_id)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, body: SignOffRequest) -> Claim:
    """Sign off a large payout as a handler, which pays it."""
    with db.transaction() as connection:
        claim = find_claim(connection, claim_id)
        handler = db.get_handler(connection, body.handler_id)
        if handler is None:
            raise HTTPException(404, f"There is no handler {body.handler_id}.")
        if not handler.can_approve_over_limit:
            raise HTTPException(409, f"{handler.name} cannot sign off payouts.")
        require_status(claim, "waiting_for_sign_off")
        db.add_sign_off(connection, claim_id, handler)
        db.set_status(connection, claim_id, "decided")
        db.add_event(
            connection, claim_id, "signed_off", f"{handler.name} signed off the payout"
        )
        return pay_approved_payout(connection, claim_id)
