from fastapi.testclient import TestClient
import pytest

from .sample_cases import load_fixture, no_ac, with_target
from src.main import app

URL = "/api/v1/ai/plan-savings"
client = TestClient(app)


def test_readiness_and_documentation():
    assert client.get("/api/v1/health").json()["status"] == "ready"
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert URL in schema["paths"]


def test_ds_contract_and_exact_success_response():
    ds = load_fixture("ds_analysis_response")
    req = load_fixture("ds_linked")
    assert req["target_kwh_reduction_per_day"] == ds["budget"]["target_kwh_reduction_per_day"]
    for field in ("rate_basis", "rate_reference", "rate_php_per_kwh"):
        assert req[field] == ds["latest_period"][field]
    response = client.post(URL, json=req)
    assert response.status_code == 200
    assert response.json() == load_fixture("ds_linked_expected")


def test_infeasible_is_valid_and_returns_exact_capacity():
    payload = with_target(load_fixture("ds_linked"), "2.340001")
    response = client.post(URL, json=payload)
    assert response.status_code == 200
    assert response.json() == load_fixture("above_capacity_expected")


def test_ac_free_room_and_zero_target():
    payload = no_ac(load_fixture("ds_linked"))
    result = client.post(URL, json=payload).json()
    assert result["status"] == "no_solution"
    assert result["max_achievable_kwh_reduction_per_day"] == "0.720000"
    result = client.post(URL, json=with_target(payload, "0")).json()
    assert result["status"] == "success" and result["adjustments"] == []
    assert result["est_30d_peso_saved"] == "0.00"


def test_api_ucs_reaches_same_optimal_cost():
    response = client.post(URL, json={**load_fixture("ds_linked"), "algorithm": "ucs"})
    assert response.status_code == 200
    expected = {**load_fixture("ds_linked_expected"), "algorithm": "ucs"}
    assert response.json() == expected


@pytest.mark.parametrize("field,value", [
    ("algorithm", "bfs"),
    ("target_kwh_reduction_per_day", 1.47),
    ("target_kwh_reduction_per_day", "-1"),
    ("target_kwh_reduction_per_day", "1.0000001"),
    ("rate_php_per_kwh", "0"),
    ("rate_php_per_kwh", 15.0615),
    ("rate_basis", "assumed"),
    ("rate_reference", ""),
    ("substitution", {"ac_id": "ac", "fan_id": "missing"}),
    ("substitution", {"ac_id": "ac", "fan_id": "ac"}),
])
def test_invalid_request_reports_validation_details(field, value):
    response = client.post(URL, json={**load_fixture("ds_linked"), field: value})
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"]


@pytest.mark.parametrize("field,value", [
    ("watts", 50), ("watts", 0), ("current_minutes", 1441),
    ("min_minutes", 241), ("step_minutes", 0), ("current_minutes", 240.0),
    ("inconvenience_weight", 0), ("id", "fan"),
])
def test_invalid_device_data(field, value):
    payload = load_fixture("ds_linked")
    payload["appliances"][0][field] = value
    assert client.post(URL, json=payload).status_code == 422


def test_state_space_cap_has_distinct_error():
    payload = load_fixture("ds_linked")
    payload["appliances"][0].update(min_minutes=0, step_minutes=1)
    payload["appliances"][2].update(min_minutes=0, step_minutes=1)
    response = client.post(URL, json=payload)
    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "problem_size_exceeds_demo_limit"
