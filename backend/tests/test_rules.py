import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from backend import seed
from backend.main import app

CLAIM = "/api/claims/CLM-1003"
APPROVAL = {
    "outcome": "approve",
    "payout": 420,
    "calculation": "$245.00 + $95.00 + $80.00 = $420.00",
    "reason": "The delay passes the waiting period.",
    "policy_section": 3,
}


def decide(client, **changes):
    client.post(f"{CLAIM}/start")
    return client.post(f"{CLAIM}/decision", json=APPROVAL | changes)


def pay(client, amount):
    return client.post(f"{CLAIM}/payment", json={"amount": amount})


def sign_off(client, handler_id="HND-01"):
    return client.post(f"{CLAIM}/sign-off", json={"handler_id": handler_id})


def claim(client):
    return client.get(CLAIM).json()


def event_kinds(client):
    return [event["kind"] for event in claim(client)["events"]]


@pytest.fixture
def edited_client(data_folder, request):
    """A client whose seed file was changed: (file name, key, value) for each record."""
    name, key, value = request.param
    path = data_folder / name
    records = json.loads(path.read_text(encoding="utf-8"))
    for record in records if isinstance(records, list) else [records]:
        record[key] = value
    path.write_text(json.dumps(records), encoding="utf-8")
    seed.prepare(data_folder)
    with TestClient(app) as client:
        yield client


def test_only_one_concurrent_start_succeeds(client):
    with ThreadPoolExecutor(8) as pool:
        codes = list(
            pool.map(lambda _: client.post(f"{CLAIM}/start").status_code, range(8))
        )
    assert sorted(codes) == [200] + [409] * 7
    assert event_kinds(client) == ["started"]


def test_decision_on_a_waiting_claim_is_refused(client):
    response = client.post(f"{CLAIM}/decision", json=APPROVAL)
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "CLM-1003 is waiting. This needs a claim that is in progress."
    )
    assert claim(client)["decision"] is None


def test_a_decision_is_final(client):
    assert decide(client).status_code == 200
    assert client.post(f"{CLAIM}/start").status_code == 409
    second = client.post(f"{CLAIM}/decision", json=APPROVAL | {"payout": 10})
    assert second.status_code == 409
    release = client.post(f"{CLAIM}/release", json={"reason": "Stopped"})
    assert release.status_code == 409
    assert claim(client)["decision"]["payout"] == 420


@pytest.mark.parametrize("field", list(APPROVAL))
def test_a_decision_needs_every_field(client, field):
    client.post(f"{CLAIM}/start")
    body = {name: value for name, value in APPROVAL.items() if name != field}
    assert client.post(f"{CLAIM}/decision", json=body).status_code == 422


@pytest.mark.parametrize(
    "changes",
    [
        {"reason": ""},
        {"reason": "  "},
        {"outcome": "maybe"},
        {"policy_section": 0},
        {"policy_section": 13},
        {"payout": 420.005},
        {"payout": 0},
        {"payout": -5},
        {"outcome": "decline"},
        {"outcome": "refer"},
    ],
)
def test_invalid_decisions(client, changes):
    assert decide(client, **changes).status_code == 422
    assert claim(client)["status"] == "in_progress"


@pytest.mark.parametrize(
    ("outcome", "message"),
    [("decline", "Declined under section 3"), ("refer", "Referred under section 3")],
)
def test_decline_and_refer_are_never_paid(client, outcome, message):
    decided = decide(client, outcome=outcome, payout=0).json()
    assert (decided["status"], decided["payment_status"]) == ("decided", "none")
    assert decided["events"][-1]["message"] == message
    assert pay(client, 420).status_code == 409
    assert pay(client, 0).status_code == 409
    assert claim(client)["payment"] is None


def test_undecided_claims_are_never_paid(client):
    assert pay(client, 420).status_code == 409
    client.post(f"{CLAIM}/start")
    assert pay(client, 420).status_code == 409
    assert claim(client)["payment"] is None


def test_exactly_the_limit_is_paid_without_sign_off(client):
    decided = decide(client, payout=1000).json()
    assert (decided["status"], decided["payment_status"]) == ("decided", "due")
    paid = pay(client, 1000).json()
    assert paid["payment_status"] == "paid"
    assert paid["payment"]["amount"] == 1000
    assert paid["sign_off"] is None
    assert [(event["kind"], event["message"]) for event in paid["events"]] == [
        ("started", "Started the claim"),
        ("decided", "Approved $1,000.00 under section 3"),
        ("paid", "Paid $1,000.00"),
    ]


def test_a_payment_must_match_and_happens_once(client):
    decide(client, payout=420.35)
    for amount in (420.34, 400, 0):
        refused = pay(client, amount)
        assert refused.status_code == 409
        assert "$420.35" in refused.json()["detail"]
    assert pay(client, 420.355).status_code == 422
    assert claim(client)["payment"] is None
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: pay(client, 420.35).status_code, range(8)))
    assert sorted(codes) == [200] + [409] * 7
    assert event_kinds(client).count("paid") == 1


def test_a_payout_over_the_limit_is_blocked(client):
    decided = decide(client, payout=1000.01).json()
    assert decided["status"] == "waiting_for_sign_off"
    assert decided["payment_status"] == "on_hold"
    for amount in (1000.01, 1000):
        refused = pay(client, amount)
        assert refused.status_code == 409
        assert "sign-off" in refused.json()["detail"]
    blocked = claim(client)
    assert blocked["payment"] is None
    assert blocked["status"] == "waiting_for_sign_off"
    assert [event["message"] for event in blocked["events"][-2:]] == [
        "Blocked a payment of $1,000.01 until a handler signs off",
        "Blocked a payment of $1,000.00 until a handler signs off",
    ]


@pytest.mark.parametrize(
    "edited_client", [("company.json", "payout_approval_limit", 250.5)], indirect=True
)
def test_the_limit_comes_from_the_company_settings(edited_client):
    assert decide(edited_client, payout=250.51).json()["payment_status"] == "on_hold"
    refused = pay(edited_client, 250.51)
    assert refused.status_code == 409
    assert "$250.50" in refused.json()["detail"]
    assert claim(edited_client)["payment"] is None
    assert event_kinds(edited_client)[-1] == "payment_blocked"


def test_sign_off_pays_once_and_survives_a_restart(client):
    decide(client, payout=1000.01)
    assert sign_off(client, "HND-99").status_code == 404
    assert claim(client)["payment"] is None
    signed = sign_off(client, "HND-02").json()
    assert (signed["status"], signed["payment_status"]) == ("decided", "paid")
    assert signed["payment"]["amount"] == 1000.01
    assert signed["sign_off"]["handler_id"] == "HND-02"
    assert signed["sign_off"]["handler_name"] == "Marcus Oyelaran"
    assert signed["sign_off"]["signed_at"]
    assert [event["message"] for event in signed["events"][-2:]] == [
        "Marcus Oyelaran signed off the payout",
        "Paid $1,000.01",
    ]
    assert sign_off(client).status_code == 409
    assert pay(client, 1000.01).status_code == 409
    with TestClient(app) as restarted:
        assert claim(restarted) == signed


@pytest.mark.parametrize(
    "edited_client", [("handlers.json", "can_approve_over_limit", False)], indirect=True
)
def test_sign_off_needs_the_approval_right(edited_client):
    decide(edited_client, payout=1000.01)
    refused = sign_off(edited_client)
    assert refused.status_code == 409
    assert refused.json()["detail"] == "Dana Whitfield cannot sign off payouts."
    assert claim(edited_client)["payment_status"] == "on_hold"


def test_premature_sign_off(client):
    assert sign_off(client).status_code == 409
    client.post(f"{CLAIM}/start")
    assert sign_off(client).status_code == 409
    client.post(f"{CLAIM}/decision", json=APPROVAL)
    assert sign_off(client).status_code == 409
    assert claim(client)["payment_status"] == "due"


def test_a_released_claim_keeps_its_events(client):
    client.post(f"{CLAIM}/start")
    client.post(f"{CLAIM}/events", json={"step": "Read the claim"})
    released = client.post(f"{CLAIM}/release", json={"reason": "The agent stopped"})
    assert released.json()["status"] == "waiting"
    assert client.post(f"{CLAIM}/start").json()["status"] == "in_progress"
    events = claim(client)["events"]
    assert [(event["kind"], event["message"]) for event in events] == [
        ("started", "Started the claim"),
        ("step", "Read the claim"),
        ("released", "The agent stopped"),
        ("started", "Started the claim"),
    ]
    times = [event["created_at"] for event in events]
    assert all(time.endswith("Z") for time in times)
    assert times == sorted(times)


def test_steps_need_a_claim_in_progress(client):
    step = {"step": "Read the claim"}
    assert client.post(f"{CLAIM}/events", json=step).status_code == 409
    assert client.post("/api/claims/CLM-9999/events", json=step).status_code == 404
