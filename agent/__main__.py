"""The command line: work one claim."""

import argparse
import os
import sys
from uuid import uuid4

from langchain_core.language_models import BaseChatModel

from agent import main


def work(claim_id: str, llm: BaseChatModel) -> bool:
    """Work one claim, print one line about it and return whether it was decided."""
    try:
        claim = main.run(claim_id, f"{claim_id}-{uuid4()}", llm)
    except Exception as error:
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
    parser.add_argument("claim_id", help="the claim to work")
    claim_id = parser.parse_args().claim_id

    if not os.getenv("OPENROUTER_API_KEY"):
        print("OPENROUTER_API_KEY is not set. Add it to .env and run this again.")
        return 1
    llm = main.model()

    return 0 if work(claim_id, llm) else 1


if __name__ == "__main__":
    sys.exit(command())
