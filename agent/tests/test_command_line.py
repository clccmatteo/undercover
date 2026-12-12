import pytest

from agent import __main__ as command_line
from agent import main
from agent.tests.stub import approve_and_pay, stub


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
        "CLM-1001  failed: CLM-1001 is decided. This needs a claim that is waiting."
    ]
    assert llm.prompts == []


def test_an_unknown_claim(run_command):
    code, lines, _ = run_command(["CLM-9999"])
    assert (code, lines) == (1, ["CLM-9999  failed: There is no claim CLM-9999."])


@pytest.mark.parametrize("arguments", [["CLM-1001"]])
def test_a_missing_key_stops_the_run(backend, monkeypatch, capsys, arguments):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr("sys.argv", ["agent", *arguments])
    assert command_line.command() == 1
    assert "OPENROUTER_API_KEY is not set" in capsys.readouterr().out
    assert set(statuses(backend).values()) == {"waiting"}
