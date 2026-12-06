"""Exhaustive oracle for small deterministic fixtures."""

from itertools import product

from src.models import PlanRequest
from src.problem import State


def enumerate_plans(request: PlanRequest) -> dict[State, tuple[int, int]]:
    appliances = request.appliances
    indices = {a.id: i for i, a in enumerate(appliances)}
    pair = request.substitution
    baseline = sum(a.current_minutes * a.watts for a in appliances)
    ranges = [
        range(1 + (a.current_minutes - a.min_minutes) // a.step_minutes)
        for a in appliances
    ]
    plans = {}
    for counters in product(*ranges):
        minutes = [a.current_minutes - a.step_minutes * r for a, r in zip(appliances, counters, strict=True)]
        if pair is not None:
            ac_index, fan_index = indices[pair.ac_id], indices[pair.fan_id]
            if counters[ac_index] and counters[fan_index]:
                continue
            minutes[fan_index] += appliances[ac_index].current_minutes - minutes[ac_index]
        if any(not a.min_minutes <= t <= a.max_minutes for a, t in zip(appliances, minutes, strict=True)):
            continue
        saved = baseline - sum(a.watts * t for a, t in zip(appliances, minutes, strict=True))
        cost = sum(a.inconvenience_weight * r for a, r in zip(appliances, counters, strict=True))
        plans[counters] = (saved, cost)
    return plans
