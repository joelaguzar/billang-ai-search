from fractions import Fraction

from .sample_cases import fan_headroom, load_fixture, no_ac, with_target
from src.models import PlanRequest
from src.problem import RoomProblem, fixed_decimal
from src.search import solve


def problem(payload):
    return RoomProblem.from_request(PlanRequest.model_validate(payload))


def test_fan_and_ac_mutual_exclusion_in_both_orders():
    p = problem(load_fixture("ds_linked"))
    children_after_ac = [step.device_id for _, step in p.successors((1, 0, 0, 0, 0))]
    children_after_fan = [step.device_id for _, step in p.successors((0, 1, 0, 0, 0))]
    assert "fan" not in children_after_ac
    assert "ac" not in children_after_fan
    assert "pc" in children_after_ac and "tv" in children_after_fan


def test_headroom_and_exact_capacity_boundary():
    payload = load_fixture("ds_linked")
    tight = problem(fan_headroom(payload, 60))
    assert tight.capacity() == 90000
    assert solve(tight).state == (1, 0, 2, 2, 0)
    assert solve(tight).cost == 15
    exact = problem(with_target(payload, "2.340000"))
    assert exact.target == exact.capacity() == 140400
    assert solve(exact).cost == 20
    one_more = problem(with_target(payload, "2.340001"))
    assert one_more.target == 140401
    result = solve(one_more)
    assert (result.reason, result.expanded) == ("target_exceeds_exact_capacity", 0)
    exhausted = solve(one_more, precheck=False)
    assert (exhausted.reason, exhausted.expanded) == ("frontier_exhausted", 36)


def test_ac_free_room_returns_reachable_plan_or_exact_shortfall():
    inputs = no_ac(load_fixture("ds_linked"))
    p = problem(inputs)
    assert p.pair is None and p.capacity() == 43200
    assert solve(p).status == "no_solution"
    result = solve(problem(with_target(inputs, "0.60")))
    assert result.status == "success" and result.saved == 39600
    assert result.cost == 10


def test_zero_target_returns_success_without_expansion():
    result = solve(problem(with_target(load_fixture("ds_linked"), "0")))
    assert result.status == "success"
    assert result.cost == result.saved == result.expanded == 0
    assert not result.path


def test_no_adjustable_steps_allows_zero_and_reports_no_positive_savings():
    input_ = {**load_fixture("ds_linked"), "appliances": [], "substitution": None}
    p = problem(input_)
    assert p.heuristic_ratio() == p.capacity() == 0
    assert solve(p, precheck=False).status == "no_solution"
    assert solve(problem(with_target(input_, "0"))).status == "success"


def test_external_decimal_display_uses_half_up():
    assert fixed_decimal(Fraction("0.015"), 2) == "0.02"
    assert fixed_decimal(Fraction(1, 6), 6) == "0.166667"
