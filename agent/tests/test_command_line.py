import httpx
import pytest

from agent import __main__ as command_line
from agent import main, tools
from agent.tests.stub import DONE, READS, approve_and_pay, decision, stub


@pytest.fixture
def run_command(monkeypatch, capsys):
    """Run the command line on a script, and return its exit code, lines and model."""

    def run_command(arguments, *script):
        llm = stub(*script)
        monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
        monkeypatch.setattr(main, "model", lambda: llm)
        monkeypatch.setattr("sys.argv", ["agent", *arguments])
        code = command_line.command()
        return code, capsys.readouterr().out.splitlines(), llm

    return run_command


def statuses(backend):
    claims = backend.get("/api/claims").json()
    return {claim["claim_id"]: claim["status"] for claim in claims}


def leave_waiting(backend, count):
    """Take all but the first claims out of the queue, in every other state."""
    claim_ids = list(statuses(backend))[count:]
    for claim_id in claim_ids:
        backend.post(f"/api/claims/{claim_id}/start")
    for claim_id, payout in ((claim_ids[0], 420), (claim_ids[1], 3750)):
        body = decision("approve", payout)[1]
        backend.post(f"/api/claims/{claim_id}/decision", json=body)
    return {
        claim_id: backend.get(f"/api/claims/{claim_id}").json()
        for claim_id in claim_ids
    }


def test_one_claim(backend, run_command):
    before = statuses(backend)
    code, lines, _ = run_command(["CLM-1001"], *approve_and_pay(420))
    assert code == 0
    assert lines == ["CLM-1001  approve  $420.00  payment: paid"]
    assert statuses(backend) == before | {"CLM-1001": "decided"}


def test_a_claim_that_is_not_waiting(run_command):
    run_command(["CLM-1001"], *approve_and_pay(420))
    code, lines, llm = run_command(["CLM-1001"])
    assert code == 1
    assert lines == [
        "CLM-1001  refused: CLM-1001 is decided. This needs a claim that is waiting."
    ]
    assert llm.prompts == []


def test_an_unknown_claim(run_command):
    code, lines, _ = run_command(["CLM-9999"])
    assert (code, lines) == (1, ["CLM-9999  refused: There is no claim CLM-9999."])


def test_the_queue(backend, run_command):
    others = leave_waiting(backend, 3)
    code, lines, llm = run_command(
        [],
        *approve_and_pay(420),
        *[*READS, decision("decline", 0), DONE],
        *approve_and_pay(3750),
    )
    assert code == 0
    assert lines == [
        "CLM-1001  approve  $420.00  payment: paid",
        "CLM-1002  decline  $0.00  payment: none",
        "CLM-1003  approve  $3,750.00  payment: on hold",
    ]
    threads = list(dict.fromkeys(llm.threads))
    assert [thread[:8] for thread in threads] == ["CLM-1001", "CLM-1002", "CLM-1003"]
    for claim_id, claim in others.items():
        assert backend.get(f"/api/claims/{claim_id}").json() == claim

    code, lines, _ = run_command([])
    assert (code, lines) == (0, ["No claims are waiting."])


def test_the_queue_moves_on_after_a_failure(backend, run_command):
    leave_waiting(backend, 4)
    code, lines, _ = run_command(
        [],
        *[*READS, RuntimeError("The model\nis down")],
        *[*READS, decision("approve", 300), RuntimeError("The model is down")],
        *[*READS, DONE],
        *approve_and_pay(420),
    )
    assert code == 1
    assert lines == [
        "CLM-1001  The agent stopped before it recorded a decision  "
        "failed: The model is down",
        "CLM-1002  approve  $300.00  payment: due  failed: The model is down",
        "CLM-1003  The agent finished without recording a decision",
        "CLM-1004  approve  $420.00  payment: paid",
    ]
    failed = backend.get("/api/claims/CLM-1001").json()
    assert failed["status"] == "waiting"
    assert [event["kind"] for event in failed["events"]].count("started") == 1
    assert failed["events"][-1]["kind"] == "released"
    unpaid = backend.get("/api/claims/CLM-1002").json()
    assert (unpaid["status"], unpaid["payment_status"]) == ("decided", "due")


@pytest.mark.parametrize("arguments", [[], ["CLM-1001"]])
def test_a_missing_key_stops_the_run(backend, monkeypatch, capsys, arguments):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr("sys.argv", ["agent", *arguments])
    assert command_line.command() == 1
    assert "OPENROUTER_API_KEY is not set" in capsys.readouterr().out
    assert set(statuses(backend).values()) == {"waiting"}


@pytest.mark.parametrize("arguments", [[], ["CLM-1001"]])
def test_a_backend_that_is_not_running(monkeypatch, run_command, arguments):
    def refuse(request):
        raise httpx.ConnectError("Connection refused")

    transport = httpx.MockTransport(refuse)
    monkeypatch.setattr(
        tools,
        "backend",
        lambda: httpx.Client(transport=transport, base_url="http://backend"),
    )
    code, lines, _ = run_command(arguments)
    assert code == 1
    assert lines == ["The backend is not running. Start it with npm run dev."]
