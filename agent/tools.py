"""The agent's tools and its calls to the backend."""

import json
import os
from typing import Any, Literal

import httpx
from langchain_core.tools import BaseTool, ToolException, tool


class Refused(ToolException):
    """The backend refused a request, with its explanation."""


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    url = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")
    return httpx.Client(base_url=url, timeout=10)


def call(method: str, path: str, body: dict[str, Any] | None = None) -> Any:
    """Call the backend's API and return its reply."""
    with backend() as client:
        response = client.request(method, f"/api{path}", json=body)
    if response.is_client_error:
        raise Refused(_explain(response.json()["detail"]))
    response.raise_for_status()
    return response.json()


def claim_tools(claim_id: str) -> list[BaseTool]:
    """Return the tools that work one claim."""

    def record_step(step: str) -> dict[str, Any]:
        return call("POST", f"/claims/{claim_id}/events", {"step": step})

    @tool
    def read_claim() -> str:
        """Read the customer's story, the dates, the items and the documents."""
        claim = record_step("Read the claim")
        return _pick(
            claim,
            "claim_id",
            "claim_type",
            "submitted_on",
            "incident_date",
            "incident_location",
            "summary",
            "story",
            "items",
            "amount_claimed",
            "documents",
        )

    @tool
    def read_policy() -> str:
        """Read the policy, its trip, travelers and add-ons, and the plan's terms."""
        return _pick(record_step("Read the policy"), "policy", "plan", "add_ons")

    @tool
    def read_history() -> str:
        """Read the customer's name and previous claims."""
        customer = record_step("Read the claim history")["customer"]
        return _pick(customer, "name", "previous_claims")

    @tool
    def record_decision(
        outcome: Literal["approve", "decline", "refer"],
        payout: float,
        calculation: str,
        reason: str,
        policy_section: int,
    ) -> str:
        """Record the final decision on the claim. This does not pay it.

        Args:
            outcome: The decision.
            payout: US dollars to pay for an approval, or 0 otherwise.
            calculation: The sums behind the payout, or "No payout".
            reason: Two or three sentences that explain the decision.
            policy_section: The section of the policy wording that settles the
                claim, from 1 to 12.
        """
        decision = {
            "outcome": outcome,
            "payout": payout,
            "calculation": calculation,
            "reason": reason,
            "policy_section": policy_section,
        }
        claim = call("POST", f"/claims/{claim_id}/decision", decision)
        return _pick(claim, "status", "payment_status")

    @tool
    def pay(amount: float) -> str:
        """Pay the approved payout, in US dollars."""
        claim = call("POST", f"/claims/{claim_id}/payment", {"amount": amount})
        return _pick(claim, "status", "payment_status")

    tools = [read_claim, read_policy, read_history, record_decision, pay]
    for claim_tool in tools:
        claim_tool.handle_tool_error = True
    return tools


def _pick(record: dict[str, Any], *fields: str) -> str:
    return json.dumps({field: record[field] for field in fields}, ensure_ascii=False)


def _explain(detail: str | list[dict[str, Any]]) -> str:
    if isinstance(detail, str):
        return detail
    return "; ".join(f"{error['loc'][-1]}: {error['msg']}" for error in detail)
