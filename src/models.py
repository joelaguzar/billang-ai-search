from decimal import Decimal
from math import prod
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator
from pydantic_core import PydanticCustomError

RateBasis = Literal["landlord_flat_rate", "bill_stated_per_kwh_rate", "published_benchmark"]
Origin = Literal["synthetic", "app_input"]
ServiceAlgorithm = Literal["astar", "ucs"]
Name = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1)]
PositiveInt = Annotated[int, Field(strict=True, gt=0)]
DayMinutes = Annotated[int, Field(strict=True, ge=0, le=1440)]
StepMinutes = Annotated[int, Field(strict=True, gt=0, le=1440)]
TargetText = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9]+(?:\.[0-9]{1,6})?$")]
RateText = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9]+(?:\.[0-9]+)?$")]
MAX_APPLIANCES = 8
MAX_CARTESIAN_STATES = 50_000


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Appliance(InputModel):
    id: Name
    name: Name
    watts: PositiveInt
    current_minutes: DayMinutes
    min_minutes: DayMinutes
    max_minutes: DayMinutes
    step_minutes: StepMinutes
    inconvenience_weight: PositiveInt

    @model_validator(mode="after")
    def validate_minutes(self):
        if not self.min_minutes <= self.current_minutes <= self.max_minutes:
            raise ValueError("minutes must satisfy min_minutes <= current_minutes <= max_minutes")
        return self

    @property
    def max_steps(self) -> int:
        return (self.current_minutes - self.min_minutes) // self.step_minutes


class Substitution(InputModel):
    ac_id: Name
    fan_id: Name


class PlanRequest(InputModel):
    data_origin: Origin
    target_source: Literal["ds_budget", "manual"]
    target_kwh_reduction_per_day: TargetText
    rate_php_per_kwh: RateText
    rate_basis: RateBasis
    rate_reference: Name
    algorithm: ServiceAlgorithm = "astar"
    substitution: Substitution | None = None
    appliances: Annotated[tuple[Appliance, ...], Field(max_length=MAX_APPLIANCES)]

    @field_validator("rate_php_per_kwh")
    @classmethod
    def positive_rate(cls, value: str) -> str:
        if Decimal(value) <= 0:
            raise ValueError("rate_php_per_kwh must be positive")
        return value

    @model_validator(mode="after")
    def validate_inventory(self):
        devices = {device.id: device for device in self.appliances}
        if len(devices) != len(self.appliances):
            raise ValueError("appliance IDs must be unique")
        if self.substitution is not None:
            ac_id, fan_id = self.substitution.ac_id, self.substitution.fan_id
            if ac_id == fan_id or ac_id not in devices or fan_id not in devices:
                raise ValueError("substitution must use two distinct IDs from appliances")
            if devices[ac_id].watts <= devices[fan_id].watts:
                raise ValueError("the paired AC must draw more watts than its offset fan")
        state_bound = prod(device.max_steps + 1 for device in self.appliances)
        if state_bound > MAX_CARTESIAN_STATES:
            raise PydanticCustomError(
                "problem_size_exceeds_demo_limit",
                "Cartesian state bound {bound} exceeds demo limit {limit}",
                {"bound": state_bound, "limit": MAX_CARTESIAN_STATES},
            )
        return self


class Adjustment(BaseModel):
    appliance_id: str
    change_minutes_per_day: int


class PlanCommon(BaseModel):
    data_origin: Origin
    algorithm: ServiceAlgorithm
    target_kwh_reduction_per_day: str
    target_watt_minutes_per_day: int


class PlanSuccess(PlanCommon):
    status: Literal["success"] = "success"
    achieved_kwh_reduction_per_day: str
    achieved_watt_minutes_per_day: int
    est_30d_peso_saved: str
    total_inconvenience_cost: int
    adjustments: list[Adjustment]


class PlanFailure(PlanCommon):
    status: Literal["no_solution"] = "no_solution"
    max_achievable_kwh_reduction_per_day: str
    max_achievable_watt_minutes_per_day: int
    reason: Literal["target_exceeds_exact_capacity", "frontier_exhausted"]


PlanResponse = Annotated[PlanSuccess | PlanFailure, Field(discriminator="status")]
