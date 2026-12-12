"""A scripted model, so that no test calls a real one."""

from collections.abc import Iterator
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

READS = [("read_claim", {}), ("read_policy", {}), ("read_history", {})]
DONE = "Done."


def decision(outcome: str, payout: float, section: int = 3) -> tuple[str, dict]:
    return (
        "record_decision",
        {
            "outcome": outcome,
            "payout": payout,
            "calculation": "The sums.",
            "reason": "The delay was 19 hours. Section 3 covers it.",
            "policy_section": section,
        },
    )


def approve_and_pay(payout: float) -> list:
    return [*READS, decision("approve", payout), ("pay", {"amount": payout}), DONE]


class StubModel(BaseChatModel):
    """Plays a script of tool calls, replies and exceptions, and records its inputs."""

    script: Iterator[Any]
    prompts: list[list[BaseMessage]] = Field(default_factory=list)
    threads: list[str] = Field(default_factory=list)
    tools: list[Any] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "stub"

    def bind_tools(self, tools, **kwargs):
        self.tools[:] = tools
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        assert run_manager
        self.prompts.append(messages)
        self.threads.append(run_manager.metadata["thread_id"])
        step = next(self.script)
        if isinstance(step, BaseException):
            raise step
        if isinstance(step, str):
            message = AIMessage(content=step)
        else:
            name, args = step
            call = {"name": name, "args": args, "id": str(len(self.prompts))}
            message = AIMessage(content="", tool_calls=[call])
        return ChatResult(generations=[ChatGeneration(message=message)])


def stub(*script: Any) -> StubModel:
    return StubModel(script=iter(script))
