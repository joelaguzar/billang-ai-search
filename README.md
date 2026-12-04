# BILLANG Tipid-Kuryente

BILLANG's classical AI planner searches for appliance adjustments that meet a
daily electricity savings target with the lowest total inconvenience. The
FastAPI service accepts plans for synthetic examples and user-supplied rooms.

## Set up and run

Use Python 3.12. In Windows PowerShell, run these commands from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

On macOS or Linux, use `.venv/bin/python` for the last three commands.

## Try the API

Open [Swagger UI](http://127.0.0.1:8000/docs). Expand
`POST /api/v1/ai/plan-savings`, select **Try it out**, and paste the contents
of [the DS-linked fixture](fixtures/ds_linked.json). The ready endpoint is
`GET /api/v1/health`.

The planner returns `success` with the adjustments and estimated savings or
`no_solution` with the exact maximum achievable reduction. Invalid inputs
return HTTP 422 with field-level error details. Enter energy and electricity
rate as decimal strings. Appliance watts and minutes use integers. The demo
accepts up to eight appliances and a Cartesian state-space bound of 50,000.

To connect Data Science to AI, pass the DS
`budget.target_kwh_reduction_per_day` value with the rate and its provenance
from `latest_period`, along with the appliance settings. The
[meter readings](fixtures/ds_meter_periods.json),
[DS response fixture](fixtures/ds_analysis_response.json), and
[expected AI response](fixtures/ds_linked_expected.json) show the mapping.

## How the search works

A state records the number of reduction steps applied to each appliance.
Each allowed step saves a specified number of integer watt-minutes per day
and adds the appliance's inconvenience weight. The planner finds a sequence
that reaches the target at minimum total weight.

When AC-to-fan substitution is enabled, reducing AC time adds the same
amount of fan time. The model subtracts the fan's additional energy use
and enforces its available operating time. A direct reduction to the paired
fan and an AC substitution are mutually exclusive. An exact capacity check
reports immediately when the target exceeds any attainable savings.

A* uses the smallest cost per watt-minute of savings across the available
actions, multiplied by the remaining energy deficit. Each action costs at
least that ratio times its savings, and the deficit falls by at most the
action's savings. This makes the heuristic a consistent lower bound.
Uniform-Cost Search uses a zero heuristic. Breadth-First Search minimizes
the number of steps in the comparisons. [Berkeley CS 188 Search](https://inst.eecs.berkeley.edu/~cs188/textbook/search/) · [Hart, Nilsson and Raphael](https://doi.org/10.1109/TSSC.1968.300136)

## Verify the search

Run `python -m pytest -q tests/test_search_optimality.py` to compare
A*, UCS, and BFS against the independent exhaustive solver. The
[worked trace](fixtures/hand_trace.json) has an optimal inconvenience score
of 9. A* expands 7 states and UCS expands 11. BFS reaches a two-step plan
with a score of 10. The DS-linked fixture models a 1.680000 kWh/day
reduction, or PHP 759.10 at the given tariff over 30 days.

The included room and appliance data are synthetic. Estimates depend on
actual energy use, equipment, and billing terms. The substitution models
an agreed preference for airflow. ChatGPT assisted with implementation,
validation, and packaging.
