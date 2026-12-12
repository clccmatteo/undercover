"""The command line: work every waiting claim, or the one named."""

import argparse
import os
import sys
from uuid import uuid4

from langchain_core.language_models import BaseChatModel

from agent import main
from agent.tools import call


def work(claim_id: str, llm: BaseChatModel) -> bool:
    """Work one claim, print one line about it and return whether it was decided."""
    try:
        claim = main.run(claim_id, f"{claim_id}-{uuid4()}", llm)
    except Exception as error:
        # One claim's failure must not stop the rest of the queue.
        print(f"{claim_id}  failed: {' '.join(str(error).split())}")
        return False
    decision = claim["decision"]
    if decision is None:
        print(f"{claim_id}  {claim['events'][-1]['message']}")
        return False
    payment_status = claim["payment_status"].replace("_", " ")
    print(
        f"{claim_id}  {decision['outcome']}  ${decision['payout']:,.2f}  "
        f"payment: {payment_status}"
    )
    return True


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

    if claim_id:
        return 0 if work(claim_id, llm) else 1
    claims = call("GET", "/claims")
    waiting = [claim["claim_id"] for claim in claims if claim["status"] == "waiting"]
    if not waiting:
        print("No claims are waiting.")
    results = [work(claim_id, llm) for claim_id in waiting]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(command())
