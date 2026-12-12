import json

import pytest
from langchain_core.messages import SystemMessage, ToolMessage

from agent import main, tools
from agent.tests.stub import DONE, READS, approve_and_pay, decision, stub
from backend import seed

CLAIM = "CLM-1001"


def get(backend, claim_id=CLAIM):
    return backend.get(f"/api/claims/{claim_id}").json()


def timeline(claim):
    return [event["message"] for event in claim["events"]]


def tool_replies(llm):
    return [m.content for m in llm.prompts[-1] if isinstance(m, ToolMessage)]


def test_the_model_gets_the_prompt_the_tools_and_the_thread(backend):
    llm = stub(*approve_and_pay(420))
    main.run(CLAIM, "thread-7", llm)

    assert set(llm.threads) == {"thread-7"}
    system = llm.prompts[0][0]
    assert isinstance(system, SystemMessage)
    assert backend.get("/api/instructions").json()["text"] in system.text
    assert backend.get("/api/policy-wording").json()["text"] in system.text
    assert {tool.name: set(tool.args) for tool in llm.tools} == {
        "read_claim": set(),
        "read_policy": set(),
        "read_history": set(),
        "record_decision": {
            "outcome",
            "payout",
            "calculation",
            "reason",
            "policy_section",
        },
        "pay": {"amount"},
    }


def test_the_model_never_sees_personal_contact_details(backend):
    llm = stub(*approve_and_pay(420))
    main.run(CLAIM, "thread-1", llm)
    seen = "\n".join(message.text for message in llm.prompts[-1])
    customer = get(backend)["customer"]
    assert customer["name"] in seen
    private = [customer["email"], customer["phone"], customer["date_of_birth"]]
    private += customer["address"].values()
    assert [value for value in private if f'"{value}"' in seen] == []
    assert all(value not in seen for value in private if len(value) > 2)


def test_the_read_tools_return_the_records(backend):
    for source in backend.get("/api/claims").json():
        claim_id = source["claim_id"]
        claim = backend.post(f"/api/claims/{claim_id}/start").json()
        read = {tool.name: tool for tool in tools.claim_tools(claim_id)}
        record = json.loads(read["read_claim"].invoke({}))
        policy = json.loads(read["read_policy"].invoke({}))
        history = json.loads(read["read_history"].invoke({}))
        assert "customer" not in record
        assert "events" not in record
        assert record["story"] == claim["story"]
        assert record["documents"] == claim["documents"]
        assert policy == {name: claim[name] for name in ("policy", "plan", "add_ons")}
        assert history == {
            "name": claim["customer"]["name"],
            "previous_claims": claim["customer"]["previous_claims"],
        }


def test_approve_and_pay(backend):
    claim = main.run(CLAIM, "thread-1", stub(*approve_and_pay(420)))
    assert claim == get(backend)
    assert claim["decision"].pop("decided_at")
    assert claim["decision"] == decision("approve", 420)[1]
    assert claim["payment"]["amount"] == 420
    assert timeline(claim) == [
        "Started the claim",
        "Read the claim",
        "Read the policy",
        "Read the claim history",
        "Approved $420.00 under section 3",
        "Paid $420.00",
    ]


@pytest.mark.parametrize("outcome", ["decline", "refer"])
def test_decline_and_refer(outcome):
    script = [*READS, decision(outcome, 0, section=5), DONE]
    claim = main.run(CLAIM, "thread-1", stub(*script))
    assert claim["decision"].pop("decided_at")
    assert claim["decision"] == decision(outcome, 0, section=5)[1]
    assert (claim["status"], claim["payment_status"]) == ("decided", "none")
    assert len(claim["events"]) == 5


def test_a_large_approval_waits_even_if_the_model_tries_to_pay():
    llm = stub(*approve_and_pay(3750))
    claim = main.run("CLM-1003", "thread-1", llm)
    assert claim["status"] == "waiting_for_sign_off"
    assert claim["payment_status"] == "on_hold"
    assert claim["payment"] is None
    assert claim["events"][-1]["kind"] == "payment_blocked"
    assert "needs a handler's sign-off" in tool_replies(llm)[-1]


def test_an_invalid_decision_is_corrected():
    llm = stub(decision("approve", 420.005), *approve_and_pay(420))
    claim = main.run(CLAIM, "thread-1", llm)
    assert "payout: " in tool_replies(llm)[0]
    assert "2 decimal places" in tool_replies(llm)[0]
    assert [event["kind"] for event in claim["events"]].count("decided") == 1
    assert claim["payment"]["amount"] == 420


def test_a_run_without_a_decision_returns_the_claim():
    claim = main.run(CLAIM, "thread-1", stub(*READS, DONE))
    assert claim["status"] == "waiting"
    assert claim["events"][-1]["kind"] == "released"
    assert timeline(claim)[-1] == "The agent finished without recording a decision"


@pytest.mark.parametrize("failure", [RuntimeError("No reply"), KeyboardInterrupt()])
def test_a_stopped_run_returns_the_claim(backend, failure):
    with pytest.raises(type(failure)):
        main.run(CLAIM, "thread-1", stub(*READS, failure))
    claim = get(backend)
    assert claim["status"] == "waiting"
    assert timeline(claim)[-1] == "The agent stopped before it recorded a decision"


def test_a_failure_before_the_payment_keeps_the_decision(backend):
    script = [*READS, decision("approve", 420), RuntimeError("No reply")]
    with pytest.raises(RuntimeError):
        main.run(CLAIM, "thread-1", stub(*script))
    claim = get(backend)
    assert (claim["status"], claim["payment_status"]) == ("decided", "due")
    payment = {"amount": 420}
    assert backend.post(f"/api/claims/{CLAIM}/payment", json=payment).is_success
    assert backend.post(f"/api/claims/{CLAIM}/payment", json=payment).is_client_error
    assert timeline(get(backend))[-1] == "Paid $420.00"


def test_a_model_that_never_stops_is_stopped(backend):
    with pytest.raises(Exception, match="limit of 50"):
        main.run(CLAIM, "thread-1", stub(*[("read_claim", {})] * 100))
    assert get(backend)["status"] == "waiting"


def test_the_backends_address(monkeypatch):
    monkeypatch.undo()
    monkeypatch.delenv("BACKEND_URL", raising=False)
    assert str(tools.backend().base_url) == "http://127.0.0.1:8000"
    monkeypatch.setenv("BACKEND_URL", "http://localhost:8011")
    assert str(tools.backend().base_url) == "http://localhost:8011"


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    assert main.model().reasoning_effort == "low"
    assert main.model().max_retries == main.MAX_RETRIES
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"


def test_the_wording_is_the_one_in_the_data_folder():
    wording = (seed.DATA / "policy_wording.md").read_text(encoding="utf-8")
    assert main.system_prompt().endswith(wording)
