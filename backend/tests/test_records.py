import json
import shutil

from fastapi.testclient import TestClient

from backend import db, seed
from backend.main import app

SEED_FILES = [
    "claims.json",
    "policies.json",
    "customers.json",
    "plans.json",
    "handlers.json",
    "company.json",
    "policy_wording.md",
]


def set_status(claim_id: str, status: str) -> None:
    with db.transaction() as connection:
        connection.execute(
            "UPDATE claims SET status = ? WHERE claim_id = ?", (status, claim_id)
        )


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_queue_is_in_source_order_and_waiting(client):
    source = json.loads((seed.DATA / "claims.json").read_text(encoding="utf-8"))
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert [claim["claim_id"] for claim in claims] == [
        claim["claim_id"] for claim in source
    ]
    assert {claim["status"] for claim in claims} == {"waiting"}


def test_claim_in_full(client):
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["incident_location"] == "Rome, Italy"
    assert (claim["incident_date"], claim["submitted_on"]) == (
        "2026-06-18",
        "2026-06-24",
    )
    assert "crew problem" in claim["story"]
    assert sum(item["amount"] for item in claim["items"]) == 420
    assert claim["amount_claimed"] == 420
    assert len(claim["documents"]) == 4
    assert claim["policy"]["policy_id"] == "POL-2001"
    assert claim["plan"]["trip_delay_waiting_hours"] == 6
    assert claim["add_ons"] == []
    assert claim["customer"]["customer_id"] == "CUS-3001"
    assert len(claim["customer"]["previous_claims"]) == 1
    assert (claim["decision"], claim["payment"], claim["sign_off"]) == (
        None,
        None,
        None,
    )
    assert claim["payment_status"] == "none"
    assert claim["events"] == []


def test_records_reach_the_api_unchanged(client):
    def load(name):
        return json.loads((seed.DATA / name).read_text(encoding="utf-8"))

    policies = {policy["policy_id"]: policy for policy in load("policies.json")}
    customers = {
        customer["customer_id"]: customer for customer in load("customers.json")
    }
    plans = load("plans.json")
    for source in load("claims.json"):
        claim = client.get(f"/api/claims/{source['claim_id']}").json()
        policy = policies[source["policy_id"]]
        assert claim["items"] == source["items"]
        assert claim["documents"] == source["documents"]
        assert claim["policy"] == policy
        assert claim["customer"] == customers[source["customer_id"]]
        assert claim["plan"] in plans["plans"]
        assert claim["plan"]["plan"] == policy["plan"]
        assert [add_on["add_on"] for add_on in claim["add_ons"]] == policy["add_ons"]
        assert all(add_on in plans["add_ons"] for add_on in claim["add_ons"])


def test_unknown_claim(client):
    response = client.get("/api/claims/CLM-9999")
    assert response.status_code == 404
    assert response.json() == {"detail": "There is no claim CLM-9999."}


def test_handlers(client):
    handlers = client.get("/api/handlers").json()
    assert [handler["name"] for handler in handlers] == [
        "Dana Whitfield",
        "Marcus Oyelaran",
        "Priya Raman",
    ]
    assert set(handlers[0]) == {"handler_id", "name", "role", "can_approve_over_limit"}


def test_policy_wording_and_instructions(client):
    wording = (seed.DATA / "policy_wording.md").read_text(encoding="utf-8")
    assert client.get("/api/policy-wording").json() == {"text": wording}
    assert "`record_decision`" in client.get("/api/instructions").json()["text"]


def test_restart_keeps_the_state_and_reset_clears_it():
    with TestClient(app):
        set_status("CLM-1002", "decided")
    with TestClient(app) as client:
        assert len(client.get("/api/claims").json()) == 25
        assert client.get("/api/claims/CLM-1002").json()["status"] == "decided"
        seed.reset()
        claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert {claim["status"] for claim in claims} == {"waiting"}


def test_only_the_seven_seed_files_are_read(tmp_path):
    folder = tmp_path / "data"
    folder.mkdir()
    for name in SEED_FILES:
        shutil.copy(seed.DATA / name, folder)
    seed.prepare(folder)
    with db.transaction() as connection:
        assert len(db.list_claims(connection)) == 25


def test_no_response_carries_the_manuals_figures(client):
    paths = ["claims", "handlers", "instructions", "policy-wording"]
    paths += [
        f"claims/{claim['claim_id']}" for claim in client.get("/api/claims").json()
    ]
    for path in paths:
        text = client.get(f"/api/{path}").text
        for name in ("repeat_claim_review", "meal_allowance", "claims_manual"):
            assert name not in text
    instructions = client.get("/api/instructions").json()["text"]
    assert "$35" not in instructions
    assert "12 months" not in instructions


def test_every_operation_is_described_and_has_no_optional_inputs(client):
    schema = client.get("/openapi.json").json()
    operations = [
        operation for path in schema["paths"].values() for operation in path.values()
    ]
    ids = [operation["operationId"] for operation in operations]
    assert len(ids) == len(set(ids))
    for operation in operations:
        assert operation["description"]
        assert all(field["required"] for field in operation.get("parameters", []))
        if body := operation.get("requestBody"):
            assert body["required"]
            name = body["content"]["application/json"]["schema"]["$ref"].split("/")[-1]
            fields = schema["components"]["schemas"][name]
            assert set(fields["required"]) == set(fields["properties"])
