import pytest
from fastapi.testclient import TestClient

from api.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_list_matches_returns_results(client: TestClient) -> None:
    r = client.get("/matches")
    assert r.status_code == 200
    data = r.json()
    assert "matches" in data
    assert data["count"] > 0


def test_check_known_match(client: TestClient) -> None:
    r = client.post("/match", json={"crm_id": "CRM-1001", "calendar_id": "CAL-A1"})
    assert r.status_code == 200
    assert r.json()["match"] is True


def test_check_known_non_match(client: TestClient) -> None:
    r = client.post("/match", json={"crm_id": "CRM-1001", "calendar_id": "CAL-A8"})
    assert r.status_code == 200
    assert r.json()["match"] is False


def test_check_pair_missing_crm(client: TestClient) -> None:
    r = client.post("/match", json={"crm_id": "CRM-9999", "calendar_id": "CAL-A1"})
    assert r.status_code == 404


def test_check_pair_missing_calendar(client: TestClient) -> None:
    r = client.post("/match", json={"crm_id": "CRM-1001", "calendar_id": "CAL-Z999"})
    assert r.status_code == 404


def test_duplicates_endpoint(client: TestClient) -> None:
    r = client.get("/duplicates")
    assert r.status_code == 200
    data = r.json()
    assert data["count"] >= 1
    pairs = [(d["record_a"], d["record_b"]) for d in data["duplicates"]]
    assert ("CAL-A5", "CAL-A6") in pairs
