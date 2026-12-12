"""The command line: work every waiting claim, or the one named."""

import argparse
import os
import sys
from textwrap import shorten
from typing import Any
from uuid import uuid4

import httpx
from langchain_core.language_models import BaseChatModel

from agent import main
from agent.tools import Refused, call


def waiting_claims() -> list[str]:
    """Return the ids of the waiting claims, in queue order."""
    claims = call("GET", "/claims")
    return [claim["claim_id"] for claim in claims if claim["status"] == "waiting"]


def describe(claim: dict[str, Any]) -> str:
    """Describe how a run left a claim."""
    decision = claim["decision"]
    if decision is None:
        return claim["events"][-1]["message"]
    payment_status = claim["payment_status"].replace("_", " ")
    return (
        f"{decision['outcome']}  ${decision['payout']:,.2f}  payment: {payment_status}"
    )


def work(claim_id: str, llm: BaseChatModel) -> bool:
    """Work one claim, print one line about it and return whether all went well."""
    failure = ""
    try:
        claim = main.run(claim_id, f"{claim_id}-{uuid4()}", llm)
    except Refused as error:
        print(f"{claim_id}  refused: {error}")
        return False
    except Exception as error:
        # One claim's failure must not stop the rest of the queue.
        claim = call("GET", f"/claims/{claim_id}")
        failure = f"  failed: {shorten(str(error), 160)}"
    print(f"{claim_id}  {describe(claim)}{failure}")
    return claim["decision"] is not None and not failure


def command() -> int:
    """Run the command line and return its exit code."""
    parser = argparse.ArgumentParser(prog="agent", description="The UnderCover Agent")
    parser.add_argument(
        "claim_id", nargs="?", help="one claim to work, or leave it out for the queue"
    )
    claim_id = parser.parse_args().claim_id

    if not os.getenv("OPENROUTER_API_KEY"):
        print("OPENROUTER_API_KEY is not set. Add it to .env and run this again.")
        return 1
    llm = main.model()

    try:
        claim_ids = [claim_id] if claim_id else waiting_claims()
        results = [work(claim_id, llm) for claim_id in claim_ids]
    except httpx.ConnectError:
        print("The backend is not running. Start it with npm run dev.")
        return 1
    if not results:
        print("No claims are waiting.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(command())
