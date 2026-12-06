import json
from pathlib import Path

from src.models import PlanRequest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def with_target(payload: dict, target: str) -> dict:
    return {**payload, "target_source": "manual", "target_kwh_reduction_per_day": target}


def fan_headroom(payload: dict, minutes: int) -> dict:
    fan_id = payload["substitution"]["fan_id"]
    return {
        **payload,
        "appliances": [
            {**a, "max_minutes": a["current_minutes"] + minutes} if a["id"] == fan_id else a
            for a in payload["appliances"]
        ],
    }


def no_ac(payload: dict) -> dict:
    ac_id = payload["substitution"]["ac_id"]
    return {
        **payload, "substitution": None,
        "appliances": [a for a in payload["appliances"] if a["id"] != ac_id],
    }


def benchmark_cases() -> list[tuple[str, PlanRequest, bool]]:
    linked = load_fixture("ds_linked")
    trace = load_fixture("hand_trace")
    headroom = fan_headroom(linked, 60)
    locked = {
        **linked,
        "appliances": [{**a, "min_minutes": a["current_minutes"]} for a in linked["appliances"]],
    }
    ac_free = no_ac(linked)
    beyond = with_target(linked, "2.340001")
    cases = [
        ("Hand trace", trace, True),
        ("DS-linked room", linked, True),
        ("Zero target", with_target(linked, "0"), True),
        ("Exact capacity", with_target(linked, "2.340000"), True),
        ("Tight fan headroom", headroom, True),
        ("Above capacity", beyond, True),
        ("Above capacity, exhaustive", beyond, False),
        ("Tight headroom, infeasible", with_target(headroom, "1.500001"), True),
        ("All appliances locked", locked, True),
        ("AC-free, feasible", with_target(ac_free, "0.60"), True),
        ("AC-free, infeasible", ac_free, True),
    ]
    return [(name, PlanRequest.model_validate(payload), precheck) for name, payload, precheck in cases]
