from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from os import getenv

from .models import PlanFailure, PlanRequest, PlanResponse, PlanSuccess
from .problem import RoomProblem, estimated_peso_savings, kwh_string
from .search import solve

app = FastAPI(title="BILLANG Tipid-Kuryente AI API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        getenv("BILLANG_APP_LH","http://localhost:8080"),
        getenv("BILLANG_APP_URI","http://127.0.0.1:8080"),
    ],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, error: RequestValidationError):
    issues = [
        {"loc": item["loc"], "msg": item["msg"], "type": item["type"]}
        for item in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": issues})


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ready", "component": "tipid-kuryente-ai"}


@app.post("/api/v1/ai/plan-savings")
def plan_savings(request: PlanRequest) -> PlanResponse:
    problem = RoomProblem.from_request(request)
    result = solve(problem, request.algorithm)
    fields = dict(
        data_origin=request.data_origin,
        algorithm=request.algorithm,
        target_kwh_reduction_per_day=request.target_kwh_reduction_per_day,
        target_watt_minutes_per_day=problem.target,
    )
    if result.status == "no_solution":
        capacity = problem.capacity()
        return PlanFailure(
            **fields,
            max_achievable_kwh_reduction_per_day=kwh_string(capacity),
            max_achievable_watt_minutes_per_day=capacity,
            reason=result.reason,
        )
    return PlanSuccess(
        **fields,
        achieved_kwh_reduction_per_day=kwh_string(result.saved),
        achieved_watt_minutes_per_day=result.saved,
        est_30d_peso_saved=estimated_peso_savings(result.saved, request.rate_php_per_kwh),
        total_inconvenience_cost=result.cost,
        adjustments=problem.adjustments(result.state),
    )
