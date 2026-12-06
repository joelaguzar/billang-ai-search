from collections import deque
from dataclasses import dataclass
from fractions import Fraction
from heapq import heappop, heappush
from itertools import count
from typing import Callable, Literal

from .problem import RoomProblem, State

Algorithm = Literal["astar", "ucs", "bfs"]
Status = Literal["success", "no_solution"]
Reason = Literal["target_exceeds_exact_capacity", "frontier_exhausted"]


@dataclass(frozen=True, slots=True)
class Pop:
    state: State
    saved: int
    cost: int
    heuristic: Fraction


@dataclass(frozen=True, slots=True)
class SearchResult:
    status: Status
    state: State | None
    saved: int | None
    cost: int | None
    path: tuple[str, ...]
    valid_pops: int
    expanded: int
    peak_frontier: int
    reason: Reason | None = None


def reconstruct(parents: dict[State, tuple[State, str]], state: State) -> tuple[str, ...]:
    path = []
    while state in parents:
        state, appliance_id = parents[state]
        path.append(appliance_id)
    return tuple(reversed(path))


def solve(
    problem: RoomProblem,
    algorithm: Algorithm = "astar",
    *,
    precheck: bool = True,
    on_pop: Callable[[Pop], None] | None = None,
) -> SearchResult:
    if algorithm not in ("astar", "ucs", "bfs"):
        raise ValueError("unknown search algorithm")
    start = problem.start
    if problem.target == 0:
        return SearchResult("success", start, 0, 0, (), 0, 0, 0)
    if precheck and problem.target > problem.capacity():
        return SearchResult("no_solution", None, None, None, (), 0, 0, 0, "target_exceeds_exact_capacity")

    ratio = problem.heuristic_ratio() if algorithm == "astar" else Fraction(0)
    numerator, denominator = ratio.numerator, ratio.denominator
    sequence = count()
    queue = deque()
    heap = []

    def push(state: State, g: int, energy: int, depth: int):
        h_key = numerator * max(0, problem.target - energy)
        keys = (g * denominator + h_key, h_key, depth, next(sequence))
        entry = (keys, state, g, energy)
        if algorithm == "bfs":
            queue.append(entry)
        else:
            heappush(heap, entry)

    frontier = queue if algorithm == "bfs" else heap
    best_cost = {start: 0}
    parents: dict[State, tuple[State, str]] = {}
    push(start, 0, 0, 0)
    peak = 1
    expanded = valid_pops = 0

    while frontier:
        keys, state, g, energy = queue.popleft() if algorithm == "bfs" else heappop(heap)
        if g != best_cost[state]:
            continue
        valid_pops += 1
        if on_pop is not None:
            on_pop(Pop(state, energy, g, Fraction(keys[1], denominator)))
        if energy >= problem.target:
            return SearchResult(
                "success", state, energy, g, reconstruct(parents, state), valid_pops, expanded, peak,
            )

        expanded += 1
        for next_state, step in problem.successors(state):
            new_cost = g + step.cost
            previous_cost = best_cost.get(next_state)
            if previous_cost is not None and (algorithm == "bfs" or new_cost >= previous_cost):
                continue
            best_cost[next_state] = new_cost
            parents[next_state] = (state, step.device_id)
            push(next_state, new_cost, energy + step.energy, keys[2] + 1)
            peak = max(peak, len(frontier))

    return SearchResult("no_solution", None, None, None, (), valid_pops, expanded, peak, "frontier_exhausted")
