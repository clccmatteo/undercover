"""The UnderCover Agent."""

import os
from typing import Any

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from agent.tools import call, claim_tools

load_dotenv(override=True)

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"
STEP_LIMIT = 50
# Enough to wait out OpenRouter's limit of requests a minute.
MAX_RETRIES = 15


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
        max_retries=MAX_RETRIES,
    )


def system_prompt() -> str:
    """Return the agent's instructions followed by the policy wording."""
    instructions = call("GET", "/instructions")["text"]
    wording = call("GET", "/policy-wording")["text"]
    return f"{instructions}\n\n{wording}"


def run(
    claim_id: str, thread_id: str, llm: BaseChatModel | None = None
) -> dict[str, Any]:
    """Work one waiting claim, and return it as the backend holds it afterwards."""
    llm = llm or model()
    call("POST", f"/claims/{claim_id}/start")
    reason = "The agent stopped before it recorded a decision"
    try:
        agent = create_agent(
            llm, tools=claim_tools(claim_id), system_prompt=system_prompt()
        )
        agent.invoke(
            {"messages": [{"role": "user", "content": f"Decide claim {claim_id}."}]},
            config={
                "configurable": {"thread_id": thread_id},
                "recursion_limit": STEP_LIMIT,
            },
        )
        reason = "The agent finished without recording a decision"
    finally:
        claim = call("GET", f"/claims/{claim_id}")
        if claim["status"] == "in_progress":
            claim = call("POST", f"/claims/{claim_id}/release", {"reason": reason})
    return claim
