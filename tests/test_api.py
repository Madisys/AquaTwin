import pytest
from fastapi.testclient import TestClient

from aquatwin.api import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["module"] == "AT-MORT-001"


def observation():
    return {
        "cage_id": "00000000-0000-0000-0000-000000000001",
        "cohort_id": "00000000-0000-0000-0000-000000000002",
        "observed_at": "2026-08-27T12:00:00Z",
        "variable_code": "oxygen_mg_l",
        "value": 8.1,
        "unit": "mg/L",
        "source_id": "synthetic-ci",
        "synthetic": True,
    }


def test_synthetic_observation_keeps_synthetic_marker():
    response = client.post("/v1/observations", json=observation())
    assert response.status_code == 200
    assert response.json()["synthetic"] is True
    assert response.json()["quality_flag"] == "PASS"


@pytest.mark.parametrize("marker", [False, None, 1, "true"])
def test_demo_rejects_non_synthetic_or_coerced_marker(marker):
    payload = {**observation(), "synthetic": marker}
    assert client.post("/v1/observations", json=payload).status_code == 422


def test_demo_rejects_missing_synthetic_marker():
    payload = observation()
    del payload["synthetic"]
    assert client.post("/v1/observations", json=payload).status_code == 422


def test_validation_does_not_echo_invalid_or_extra_input():
    payload = {
        **observation(),
        "cage_id": "test-cage-sensitive-placeholder",
        "test-extra-field-placeholder": "test-value-sensitive-placeholder",
    }
    response = client.post("/v1/observations", json=payload)
    assert response.status_code == 422
    assert response.json() == {"detail": "invalid_synthetic_observation"}
