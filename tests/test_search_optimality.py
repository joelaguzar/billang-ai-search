from fractions import Fraction

import pytest

from .sample_cases import benchmark_cases, load_fixture
from .reference import enumerate_plans
from src.models import PlanRequest
from src.problem import RoomProblem
from src.search import solve


@pytest.mark.parametrize("name,request_model,precheck", benchmark_cases(), ids=[c[0] for c in benchmark_cases()])
def test_search_objectives_match_independent_exhaustive_oracle(name, request_model, precheck):
    problem = RoomProblem.from_request(request_model)
    plans = enumerate_plans(request_model)
    assert problem.capacity() == max(saved for saved, _ in plans.values())
    optimum = min((cost for saved, cost in plans.values() if saved >= problem.target), default=None)
    for algorithm in ("astar", "ucs", "bfs"):
        result = solve(problem, algorithm, precheck=precheck)
        assert (result.status == "success") == (optimum is not None)
        if result.status == "success":
            assert plans[result.state] == (result.saved, result.cost)
            assert result.saved >= problem.target
            if algorithm in ("astar", "ucs"):
                assert result.cost == optimum
            else:
                shortest = min(sum(s) for s, (saved, _) in plans.items() if saved >= problem.target)
                assert len(result.path) == shortest


@pytest.mark.parametrize("name", ["hand_trace", "ds_linked"])
def test_heuristic_is_consistent_and_admissible_on_every_small_state(name):
    request = PlanRequest.model_validate(load_fixture(name))
    problem = RoomProblem.from_request(request)
    states = enumerate_plans(request)
    ratio = problem.heuristic_ratio()
    assert ratio == Fraction(5, 50400)
    for state, (energy, cost) in states.items():
        heuristic = ratio * max(0, problem.target - energy)
        completions = [
            goal_cost - cost for goal, (goal_energy, goal_cost) in states.items()
            if goal_energy >= problem.target and all(n >= o for n, o in zip(goal, state, strict=True))
        ]
        if completions:
            assert 0 <= heuristic <= min(completions)
        for next_state, step in problem.successors(state):
            next_energy, next_cost = states[next_state]
            assert next_energy - energy == step.energy
            assert next_cost - cost == step.cost
            assert heuristic <= step.cost + ratio * max(0, problem.target - next_energy)


def test_documented_hand_trace_and_tie_counts():
    problem = RoomProblem.from_request(PlanRequest.model_validate(load_fixture("hand_trace")))
    trace = []
    result = solve(problem, on_pop=trace.append)
    assert [p.state[:3] for p in trace] == [
        (0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0),
        (0, 2, 0), (1, 0, 1), (0, 0, 1), (1, 2, 0),
    ]
    assert (result.valid_pops, result.expanded, result.cost) == (8, 7, 9)
    baseline = solve(problem, "ucs")
    assert (baseline.valid_pops, baseline.expanded, baseline.cost) == (12, 11, 9)
    assert solve(problem, "bfs").cost == 10


def test_desktop_weight_change_changes_optimum():
    payload = load_fixture("hand_trace")
    payload["appliances"][1]["inconvenience_weight"] = 4
    result = solve(RoomProblem.from_request(PlanRequest.model_validate(payload)))
    assert result.state[:3] == (2, 0, 0)
    assert result.cost == 10
