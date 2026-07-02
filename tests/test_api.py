from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_list_matches_returns_results():
    r = client.get("/matches")
    assert r.status_code == 200
    data = r.json()
    assert "matches" in data
    assert data["count"] > 0


def test_check_known_match():
    r = client.post("/match", json={"crm_id": "CRM-1001", "calendar_id": "CAL-A1"})
    assert r.status_code == 200
    assert r.json()["match"] is True


def test_check_known_non_match():
    r = client.post("/match", json={"crm_id": "CRM-1001", "calendar_id": "CAL-A8"})
    assert r.status_code == 200
    assert r.json()["match"] is False


def test_check_pair_missing_crm():
    r = client.post("/match", json={"crm_id": "CRM-9999", "calendar_id": "CAL-A1"})
    assert r.status_code == 404


def test_check_pair_missing_calendar():
    r = client.post("/match", json={"crm_id": "CRM-1001", "calendar_id": "CAL-Z999"})
    assert r.status_code == 404


def test_duplicates_endpoint():
    r = client.get("/duplicates")
    assert r.status_code == 200
    data = r.json()
    assert data["count"] >= 1
    pairs = [(d["record_a"], d["record_b"]) for d in data["duplicates"]]
    assert ("CAL-A5", "CAL-A6") in pairs
