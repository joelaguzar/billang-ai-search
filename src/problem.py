from dataclasses import dataclass
from fractions import Fraction
from typing import Iterator

from .models import Adjustment, PlanRequest

State = tuple[int, ...]
WATT_MINUTES_PER_KWH = 60_000


def fixed_decimal(value: Fraction, places: int) -> str:
    """Format a nonnegative rational number using round-half-up."""
    scale = 10**places
    units, remainder = divmod(value.numerator * scale, value.denominator)
    units += 2 * remainder >= value.denominator
    whole, decimal = divmod(units, scale)
    return f"{whole}.{decimal:0{places}d}"


def kwh_string(watt_minutes: int) -> str:
    return fixed_decimal(Fraction(watt_minutes, WATT_MINUTES_PER_KWH), 6)


def estimated_peso_savings(watt_minutes: int, rate: str) -> str:
    return fixed_decimal(Fraction(watt_minutes, WATT_MINUTES_PER_KWH) * 30 * Fraction(rate), 2)


@dataclass(frozen=True, slots=True)
class Reduction:
    device_id: str
    minutes: int
    limit: int
    energy: int
    cost: int


@dataclass(frozen=True, slots=True)
class FanPair:
    ac_index: int
    fan_index: int
    ac_cap: int


@dataclass(frozen=True, slots=True)
class RoomProblem:
    reductions: tuple[Reduction, ...]
    target: int
    pair: FanPair | None = None

    @classmethod
    def from_request(cls, request: PlanRequest):
        positions = {device.id: index for index, device in enumerate(request.appliances)}
        pair = None
        ac_id = None
        offset_watts = 0
        if request.substitution is not None:
            ac_id = request.substitution.ac_id
            ac_index = positions[ac_id]
            fan_index = positions[request.substitution.fan_id]
            ac = request.appliances[ac_index]
            fan = request.appliances[fan_index]
            offset_watts = fan.watts
            fan_headroom = fan.max_minutes - fan.current_minutes
            pair = FanPair(ac_index, fan_index, min(ac.max_steps, fan_headroom // ac.step_minutes))

        reductions = tuple(
            Reduction(
                device.id, device.step_minutes, device.max_steps,
                (device.watts - (offset_watts if device.id == ac_id else 0)) * device.step_minutes,
                device.inconvenience_weight,
            )
            for device in request.appliances
        )
        target = Fraction(request.target_kwh_reduction_per_day) * WATT_MINUTES_PER_KWH
        target_ceiling = -(-target.numerator // target.denominator)
        return cls(reductions, target_ceiling, pair)

    @property
    def start(self) -> State:
        return (0,) * len(self.reductions)

    def successors(self, state: State) -> Iterator[tuple[State, Reduction]]:
        for index, step in enumerate(self.reductions):
            if state[index] >= step.limit:
                continue
            pair = self.pair
            if pair is not None:
                if index == pair.ac_index and (state[pair.fan_index] > 0 or state[index] >= pair.ac_cap):
                    continue
                if index == pair.fan_index and state[pair.ac_index] > 0:
                    continue
            yield state[:index] + (state[index] + 1,) + state[index + 1:], step

    def saved(self, state: State) -> int:
        return sum(count * step.energy for count, step in zip(state, self.reductions, strict=True))

    def capacity(self) -> int:
        independent = [step.limit * step.energy for step in self.reductions]
        if self.pair is None:
            return sum(independent)
        ac_index, fan_index, ac_cap = self.pair.ac_index, self.pair.fan_index, self.pair.ac_cap
        standalone = sum(value for i, value in enumerate(independent) if i not in (ac_index, fan_index))
        return standalone + max(ac_cap * self.reductions[ac_index].energy, independent[fan_index])

    def heuristic_ratio(self) -> Fraction:
        return min(
            (Fraction(step.cost, step.energy) for step in self.reductions if step.limit and step.energy > 0),
            default=Fraction(0),
        )

    def adjustments(self, state: State) -> list[Adjustment]:
        minutes = [-count * step.minutes for count, step in zip(state, self.reductions, strict=True)]
        if self.pair is not None:
            minutes[self.pair.fan_index] -= minutes[self.pair.ac_index]
        return [
            Adjustment(appliance_id=step.device_id, change_minutes_per_day=delta)
            for step, delta in zip(self.reductions, minutes, strict=True) if delta
        ]
