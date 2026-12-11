# ⚡ BILLANG Tipid-Kuryente (`billang-ai-search`)

**A\* Graph Search for Minimizing Roommate Inconvenience in Dormitory
Energy-Saving Plans**

BILLANG Tipid-Kuryente is the classical AI planning component of the
BILLANG dormitory utility ecosystem. It converts a daily
electricity-reduction target into a feasible set of appliance
adjustments while minimizing the total inconvenience assigned to those
adjustments by the roommates.

The planner addresses a practical decision problem: once a room's
required energy reduction is known, which appliance settings should
residents change to meet that target with the least disruption to their
agreed routines?

The project supports electricity-use awareness in line with **United
Nations Sustainable Development Goal 12, Target 12.8**, which focuses on
ensuring that people have relevant information and awareness for
sustainable development and lifestyles in harmony with nature.

The upstream [BILLANG Data Science
module](https://github.com/joelaguzar/billang-data-science) analyzes
consumption and determines a room's daily reduction target. This
repository handles the subsequent planning step. Given the target,
appliance constraints, and roommate-assigned inconvenience weights, it
searches a finite state space for a minimum-cost adjustment plan. It
supports **A\*** and **Uniform-Cost Search (UCS)** as optimal-cost
search methods, with **Breadth-First Search (BFS)** included as a
comparison baseline.

------------------------------------------------------------------------

## 📑 Table of Contents

1.  [Project Overview](#project-overview)
2.  [Worked Examples and Results](#worked-examples-and-results)
    -   [Hand-Trace Scenario](#hand-trace-scenario)
    -   [Data Science-Linked Scenario](#data-science-linked-scenario)
3.  [Problem Formulation](#problem-formulation)
    -   [State Space and Actions](#state-space-and-actions)
    -   [Energy Savings and Goal Test](#energy-savings-and-goal-test)
    -   [AC-to-Fan Substitution
        Constraints](#ac-to-fan-substitution-constraints)
    -   [Maximum-Capacity Precheck](#maximum-capacity-precheck)
    -   [Exact Unit Conversion and Monetary
        Estimates](#exact-unit-conversion-and-monetary-estimates)
4.  [Search Algorithms and Heuristic](#search-algorithms-and-heuristic)
    -   [A\* Heuristic](#a-heuristic)
    -   [Optimality Properties](#optimality-properties)
    -   [Exact Priority-Queue Keys](#exact-priority-queue-keys)
    -   [Algorithm Configurations](#algorithm-configurations)
5.  [Repository Structure](#repository-structure)
6.  [API Contract and Data Science
    Integration](#api-contract-and-data-science-integration)
    -   [Endpoints](#endpoints)
    -   [Data Science Handoff](#data-science-handoff)
    -   [Validation and Response Codes](#validation-and-response-codes)
7.  [Installation and Verification](#installation-and-verification)
8.  [Assumptions and Limitations](#assumptions-and-limitations)
9.  [References](#references)
10. [Project Team and AI Assistance
    Disclosure](#project-team-and-ai-assistance-disclosure)

------------------------------------------------------------------------

## 🌱 Project Overview

### 🎯 The Planning Problem

A dormitory room may receive a daily electricity-reduction target from
the BILLANG Data Science module. That target establishes how much energy
must be saved, but it does not determine which appliances should be
adjusted.

Simple decision rules can produce undesirable plans:

-   **Largest-consumer-first decisions** may repeatedly reduce the
    operating time of a high-wattage appliance, even when doing so
    creates substantial inconvenience.
-   **Fewest-action search**, such as BFS, minimizes the number of
    adjustments rather than their total inconvenience. A short plan can
    therefore be less acceptable to roommates than a plan with more
    steps.
-   **Independent appliance reductions** can violate household
    preferences. For example, a plan that reduces both air-conditioning
    and fan use may conflict with an agreed need to maintain airflow.

BILLANG Tipid-Kuryente models this as a finite, deterministic, weighted
state-space search problem. Each state represents a combination of
discrete appliance adjustments. Each valid action changes one adjustment
counter and incurs its assigned inconvenience cost. A goal state is
reached when the modeled energy savings meet or exceed the requested
target.

### 🧭 Planning Approach

The planner uses the following input information for each appliance:

-   Minimum, current, and maximum daily operating minutes.
-   Adjustment step size in minutes.
-   Effective power consumption in watts.
-   A positive integer inconvenience weight assigned by the roommates.

An optional **AC-to-fan substitution pair** allows reduced AC operating
time to be offset by increased fan operating time. The substitution is
constrained by the fan's available operating-time headroom and by
mutual-exclusion rules that prevent direct fan reductions and AC
substitution from being combined in the same plan.

The search implementation includes:

-   **A\***, using an admissible and consistent lower-bound heuristic.
-   **Uniform-Cost Search**, using the same graph and a zero heuristic.
-   **Breadth-First Search**, used as a fewest-actions comparison.
-   An independent exhaustive-enumeration oracle in the test suite, used
    to verify optimal costs and capacity calculations on the supported
    test cases.

The planner uses integer watt-minutes per day for its energy
calculations and exact rational arithmetic for A\* priority ordering.
This avoids relying on floating-point values for goal checks and queue
tie-breaking.

------------------------------------------------------------------------

## 📊 Worked Examples and Results

The repository includes reproducible JSON fixtures for a hand-trace
scenario and a scenario linked to the Data Science module.

### 🧪 Hand-Trace Scenario

**Fixture:** `fixtures/hand_trace.json`

The hand-trace fixture uses a daily reduction target of **1.150000
kWh/day**, equivalent to **69,000 watt-minutes/day**.

The adjustable controls are listed below in input order. Each adjustment
step represents 60 minutes.

  ------------------------------------------------------------------------
  Control          Effective  Maximum steps Net saving per   Inconvenience
                       power                step             cost per step
  ----------- -------------- -------------- -------------- ---------------
  AC with 60  900 W AC; 60 W              2 0.840 kWh/day                5
  W stand-fan            fan                               
  offset                                                   

  Desktop              180 W              2 0.180 kWh/day                2
  setup                                                    

  TV /                 150 W              2 0.150 kWh/day                3
  console                                                  
  setup                                                    
  ------------------------------------------------------------------------

For the AC substitution, the fan baseline is 4 hours per day, its
maximum is 6 hours per day, and direct fan reductions are locked while
the substitution branch is used.

The heuristic's minimum inconvenience-to-energy ratio for this fixture
is:

\[ `\rho`{=tex}= `\frac{5}{0.840}`{=tex} `\approx 5.9524`{=tex} \]

The implementation represents this ratio as an exact integer fraction
(p/q) for search ordering.

#### A\* expansion trace

The following table records the A\* pop order for the hand-trace
fixture. The state is represented by `(AC, PC, TV)` adjustment counters.

  ---------------------------------------------------------------------------
         Pop State                 Savings        `g`         `h`         `f`
             `(AC, PC, TV)`      (kWh/day)              (display)   (display)
  ---------- ----------------- ----------- ---------- ----------- -----------
           1 `(0, 0, 0)`             0.000          0        6.85        6.85

           2 `(1, 0, 0)`             0.840          5        1.85        6.85

           3 `(1, 1, 0)`             1.020          7        0.77        7.77

           4 `(0, 1, 0)`             0.180          2        5.77        7.77

           5 `(0, 2, 0)`             0.360          4        4.70        8.70

           6 `(1, 0, 1)`             0.990          8        0.95        8.95

           7 `(0, 0, 1)`             0.150          3        5.95        8.95

       **8** **`(1, 2, 0)`**     **1.200**      **9**    **0.00**    **9.00**
  ---------------------------------------------------------------------------

The goal state is popped at entry 8. The reported expansion count
excludes the goal pop. Queue priorities are calculated using scaled
integer values; the decimal heuristic and `f` values above are for
display.

#### ⚖️ Search-Algorithm Comparison

The fixture has **27 reachable states**.

  ------------------------------------------------------------------------------
  Algorithm   States           States Goal state      Inconvenience Result
              popped         expanded                         score 
  ----------- ----------- ----------- ------------- --------------- ------------
  **A\***     **8**             **7** `(1, 2, 0)`             **9** Optimal

  **UCS**     12                   11 `(1, 2, 0)`             **9** Optimal

  **BFS**     5                     4 `(2, 0, 0)`                10 Suboptimal
  ------------------------------------------------------------------------------

A\* and UCS find the same minimum inconvenience score of **9**. In this
fixture, A\* expands 7 states compared with UCS's 11, a reduction of
approximately 36%.

BFS reaches a goal after fewer actions, but its selected plan has an
inconvenience score of 10. This illustrates the distinction between
minimizing the number of actions and minimizing their weighted cost.

### 🔗 Data Science-Linked Scenario

**Fixtures:** - Input: `fixtures/ds_linked.json` - Expected output:
`fixtures/ds_linked_expected.json` - Upstream meter periods:
`fixtures/ds_meter_periods.json` - Upstream analysis response:
`fixtures/ds_analysis_response.json`

This scenario connects the planner to the BILLANG Data Science pipeline.

#### 📥 Input Context

  Item                                                           Value
  ------------------------------------------ -------------------------
  Data Science baseline                                   7.00 kWh/day
  30-day target budget                                       ₱2,500.00
  Meralco October 2026 published benchmark                ₱15.0615/kWh
  Modeled appliance inventory baseline                    6.45 kWh/day
  Constant unmodeled residual load                        0.55 kWh/day
  Transmitted daily reduction target                  1.467130 kWh/day
  Target in integer search units               88,028 watt-minutes/day

The modeled inventory contains five appliances: Window AC, Stand fan,
Desktop setup, TV or console, and Mini refrigerator. The mini
refrigerator is locked at 1,440 minutes per day. The difference between
the 7.00 kWh/day Data Science baseline and the 6.45 kWh/day modeled
inventory is represented as a constant unmodeled residual load of 0.55
kWh/day.

#### ✅ Optimal Plan

A\* and UCS return the same plan with a total inconvenience score of
**10**:

  ---------------------------------------------------------------------
  Appliance                                                  Adjustment
  ----------------------------- ---------------------------------------
  Window AC                                   Reduce by 120 minutes/day

  Stand fan                       Increase by 120 minutes/day, reaching
                                          its declared 360-minute limit
  ---------------------------------------------------------------------

The resulting modeled reduction is **1.680000 kWh/day**, equivalent to
**100,800 watt-minutes/day**. The estimated savings over 30 days are
**₱759.10**, using the electricity rate supplied in the scenario.

#### 🚧 Exact Capacity Boundary

**Fixture:** `fixtures/above_capacity_expected.json`

For this inventory, the maximum achievable modeled reduction is exactly
**2.340000 kWh/day**, or **140,400 watt-minutes/day**, at an
inconvenience score of 20.

A target one integer watt-minute above that capacity---**2.340001
kWh/day**, or **140,401 watt-minutes/day**---returns `no_solution` with
the reason:

`target_exceeds_exact_capacity`

The capacity precheck identifies this condition before graph search
begins.

------------------------------------------------------------------------

## 🧮 Problem Formulation

The planner represents each appliance's adjustment options using integer
step counters. Let:

-   (C_i) be the baseline daily operating time of appliance (i), in
    minutes.
-   (L_i) be its minimum permitted daily operating time.
-   (U_i) be its maximum permitted daily operating time.
-   (d_i) be its adjustment step size, in minutes.
-   (W_i) be its effective power, in watts.
-   (w_i) be its positive integer inconvenience weight per adjustment
    step.

### 🧩 State Space and Actions

The maximum number of independent reduction steps for appliance (i) is:

\[ M_i = `\left`{=tex}`\lfloor`{=tex}`\frac{C_i-L_i}{d_i}`{=tex}
`\right`{=tex}`\rfloor`{=tex} \]

A state is a vector of adjustment counters:

\[ r=(r_1,`\ldots`{=tex},r_n),
`\qquad 0`{=tex}`\leq`{=tex}r_i`\leq`{=tex}M_i \]

The initial state is:

\[ r_0=(0,`\ldots`{=tex},0) \]

An action increments one eligible appliance counter:

\[ r_i `\leftarrow`{=tex}r_i+1 \]

The action incurs the corresponding inconvenience cost (w_i). The
cumulative path cost for a state is:

\[ g(r)=`\sum`{=tex}\_i r_iw_i \]

The counters encode the number of applied adjustment steps. For an
ordinary appliance, its resulting daily operating time is:

\[ C_i-r_id_i \]

For the fan in an AC-to-fan substitution pair, the effective operating
time is derived from the AC adjustment:

\[ C_f-r_fd_f+r\_{ac}d\_{ac} \]

Here, (r_f) represents direct fan reductions when that branch is
selected, while (r\_{ac}) represents AC reductions accompanied by
additional fan operating time.

### ⚡ Energy Savings and Goal Test

For an ordinary appliance, the energy saved by one adjustment step is
represented in watt-minutes per day as:

\[ E_i=W_id_i \]

For an AC-to-fan substitution step, the net saving accounts for the
additional fan operating time:

\[ E\_{ac}=(W\_{ac}-W_f)d\_{ac} \]

The cumulative modeled energy savings for a state are:

\[ S(r)=`\sum`{=tex}\_i r_iE_i \]

The target is converted to an integer watt-minute threshold:

\[ T=`\left`{=tex}`\lceil 60{,}`{=tex}000`\times`{=tex}
`\text{target\_kwh\_reduction\_per\_day}`{=tex}`\right`{=tex}`\rceil`{=tex}
\]

A state satisfies the goal when:

\[ S(r)`\geq`{=tex}T \]

This means a plan is accepted when its modeled savings meet or exceed
the requested reduction target.

### 🌬️ AC-to-Fan Substitution Constraints

When an AC/fan substitution pair is configured, the pair must satisfy:

\[ W\_{ac}\>W_f \]

The model treats direct fan reduction and AC substitution as mutually
exclusive:

-   A direct fan reduction is permitted only when (r\_{ac}=0).
-   An AC reduction is permitted only when (r_f=0).
-   An AC reduction must leave enough fan operating-time headroom for
    the corresponding increase.

For the next AC adjustment, the fan-headroom condition is:

\[ C_f+(r\_{ac}+1)d\_{ac}`\leq`{=tex}U_f \]

The fan's added operating time is derived from the AC adjustment
counter. Consequently, the search does not need a separate counter for
substitution-related fan increases, and the represented state remains
order-independent.

### 📏 Maximum-Capacity Precheck

Before search, the planner determines whether the requested target
exceeds the maximum savings allowed by the appliance constraints.

Without a substitution pair, the maximum modeled savings are:

\[ S\_{`\max`{=tex}}=`\sum`{=tex}\_i M_iE_i \]

With an AC/fan substitution pair, the independent appliances are
combined with the larger of the two mutually exclusive branches:

``` text
max_pair_savings = max(
    min(M_ac, floor((U_f - C_f) / d_ac)) * E_ac,
    M_f * E_f
)
```

A request above the resulting exact capacity returns `no_solution`
immediately, with the reason `target_exceeds_exact_capacity`. The
planner does not run graph search when the target is known to be
infeasible under the declared inventory and constraints.

### 💰 Exact Unit Conversion and Monetary Estimates

The search uses integer **watt-minutes per day** throughout its energy
calculations:

\[ 1`\text{ kWh}`{=tex}=60{,}000`\text{ watt-minutes}`{=tex} \]

Decimal input values are parsed from strings to preserve their stated
precision. The target threshold uses a ceiling operation when converted
to integer watt-minutes.

For display:

-   kWh/day values are rounded half-up to six decimal places.
-   The estimated 30-day peso savings are calculated from the exact
    energy reduction:

\[ `\text{Estimated 30-day savings}`{=tex} =
`\text{kWh saved per day}`{=tex}`\times30`{=tex}`\times`{=tex}
`\text{rate in PHP/kWh}`{=tex} \]

-   The peso result is rounded half-up to the nearest centavo (₱0.01).

These display and reporting rules are separate from the integer energy
comparisons used by the search.

------------------------------------------------------------------------

## 🤖 Search Algorithms and Heuristic

### A\* Heuristic

A\* evaluates states using:

\[ f(r)=g(r)+h(r) \]

where (g(r)) is the inconvenience cost accumulated so far and (h(r))
estimates a lower bound on the remaining cost required to meet the
energy target.

Let the minimum inconvenience-cost-to-energy-saving ratio among all
adjustable steps with positive energy savings be:

\[
`\rho`{=tex}=`\min`{=tex}\_{i:E_i\>0}`\left`{=tex}(`\frac{w_i}{E_i}`{=tex}`\right`{=tex})
=`\frac{p}{q}`{=tex} \]

For a state (r), define the remaining energy deficit as:

\[ R(r)=`\max`{=tex}(0,T-S(r)) \]

The heuristic is:

\[ h(r)=`\rho`{=tex}R(r) \]

The implementation stores (`\rho`{=tex}) as an exact rational fraction
(p/q), rather than relying on a floating-point approximation.

### 🏆 Optimality Properties

The heuristic is admissible and consistent under the modeled action
costs and energy savings.

**Admissibility.** Any valid completion from state (r) must provide at
least (R(r)) additional watt-minutes. Since (`\rho`{=tex}) is the
minimum inconvenience cost per watt-minute among available
positive-saving steps, no completion can have a remaining cost lower
than (`\rho`{=tex}R(r)). Therefore, (h(r)) does not overestimate the
minimum remaining cost.

**Consistency.** Consider a transition from (r) to (r') that incurs cost
(w_i) and provides energy saving (E_i). The remaining deficit can
decrease by no more than (E_i). Thus:

\[ h(r)-h(r')`\leq`{=tex}`\rho`{=tex}E_i`\leq`{=tex}w_i \]

Also, (h(r)=0) for every goal state. The heuristic therefore satisfies
the consistency condition for each valid transition.

With this heuristic, A\* returns a minimum-inconvenience goal plan when
it pops a goal state from the priority queue.

### 🔢 Exact Priority-Queue Keys

To avoid floating-point artifacts in priority comparisons, the
implementation represents the heuristic ratio as the exact fraction
(p/q). Each A\* priority-queue entry uses the tuple:

``` python
(g * q + p * R, p * R, depth, insertion_counter)
```

The tuple provides deterministic ordering:

1.  The first value is the scaled (f)-score.
2.  The second value breaks equal (f)-scores using the scaled remaining
    heuristic.
3.  The third value prefers shallower states.
4.  The insertion counter preserves FIFO order when the preceding values
    are equal.

The displayed decimal values in the hand trace are rounded for
readability; queue ordering uses the exact integer tuple.

### ⚙️ Algorithm Configurations

**A\***

-   Uses the admissible, consistent heuristic described above.
-   Uses the exact rational representation of the minimum cost-to-saving
    ratio.
-   Breaks equal priority values using the remaining heuristic, depth,
    and insertion order.

**Uniform-Cost Search**

-   Uses the same state graph, capacity precheck, and priority-queue
    implementation.
-   Sets (p=0) and (q=1), making (h=0).
-   Provides an optimal-cost comparison against A\*.

**Breadth-First Search**

-   Uses a FIFO queue.
-   Marks states as visited when they are enqueued.
-   Tests for a goal when a state is popped.
-   Uses the same input action order.
-   Serves as a fewest-actions comparison; it does not generally
    minimize the weighted inconvenience cost.

------------------------------------------------------------------------

## 🗂️ Repository Structure

``` text
billang-ai-search/
├── .editorconfig                        # Consistent whitespace and formatting rules
├── .gitignore                           # Git ignore rules (virtual environments, caches, artifacts)
├── README.md                            # Project documentation, mathematical model, API contract, and results
├── requirements.txt                     # Pinned Python dependencies (tested with Python 3.12)
│
├── fixtures/                            # Reproducible API payloads and verification traces
│   ├── above_capacity_expected.json     # Expected no_solution payload above maximum capacity
│   ├── ds_analysis_response.json        # Sample Data Science response with budget and latest-period data
│   ├── ds_linked.json                   # AI request constructed from the Data Science response
│   ├── ds_linked_expected.json          # Expected optimal response (1.680000 kWh/day; PHP 759.10)
│   ├── ds_meter_periods.json            # Sample meter readings submitted to the Data Science service
│   └── hand_trace.json                  # Three-control worked trace fixture (optimal score 9)
│
├── src/                                 # FastAPI service and classical search solver
│   ├── __init__.py                      # Package marker for src
│   ├── main.py                          # FastAPI entrypoint (src.main:app) and HTTP endpoints
│   ├── models.py                        # Pydantic request/response schemas and validation rules
│   ├── problem.py                       # State space, AC/fan coupling, exact capacity, and unit math
│   └── search.py                        # A*, UCS, and BFS graph search with exact integer priority keys
│
└── tests/                               # Automated verification suite (pytest -q)
    ├── __init__.py                      # Package marker for tests
    ├── reference.py                     # Exhaustive-enumeration oracle and reference capacity checker
    ├── sample_cases.py                  # Shared test inventories and scenario builders
    ├── test_api.py                      # API, Data Science handoff, validation, and fixture-parity tests
    ├── test_edge_cases.py               # Zero target, fan headroom, locked inventory, and coupling cases
    └── test_search_optimality.py        # Compares A*, UCS, and BFS with the exhaustive oracle
```

### 🧰 Source-File Responsibilities

  --------------------------------------------------------------------------------------
  Path                                Component         Responsibility
  ----------------------------------- ----------------- --------------------------------
  `src/main.py`                       API entrypoint    Defines the FastAPI application
                                                        (`src.main:app`) and the
                                                        `GET /api/v1/health` and
                                                        `POST /api/v1/ai/plan-savings`
                                                        routes.

  `src/models.py`                     Validation and    Validates decimal targets and
                                      schemas           rates, appliance bounds,
                                                        substitution pairs, state-space
                                                        limits, and structured
                                                        responses.

  `src/problem.py`                    Domain and state  Encodes action transitions,
                                      space             AC/fan mutual exclusion, exact
                                                        watt-minute conversion, capacity
                                                        bounds, and peso savings.

  `src/search.py`                     Search engine     Implements A\*, UCS, and BFS
                                                        over the finite graph using
                                                        `heapq`, exact integer priority
                                                        tuples, and parent links.

  `tests/reference.py`                Enumeration       Independently enumerates
                                      oracle            feasible counter vectors on
                                                        small fixtures to verify optimal
                                                        costs and capacity bounds.

  `tests/sample_cases.py`             Shared test cases Centralizes reusable appliance
                                                        inventories and scenario
                                                        builders for test modules.

  `tests/test_search_optimality.py`   Optimality tests  Checks A\* and UCS against the
                                                        exhaustive oracle across
                                                        hand-trace, Data Science-linked,
                                                        and edge scenarios.

  `tests/test_edge_cases.py`          Edge-case tests   Covers zero targets, exact
                                                        capacity boundaries, tight fan
                                                        headroom, locked inventories,
                                                        and contradictory coupling.

  `tests/test_api.py`                 API integration   Verifies HTTP 200/422 behavior,
                                      tests             Data Science handoff parity, and
                                                        expected fixture outputs.

  `fixtures/*.json`                   Golden fixtures   Stores reproducible hand-trace,
                                                        meter/analysis handoff,
                                                        optimal-plan, and above-capacity
                                                        payloads.
  --------------------------------------------------------------------------------------

------------------------------------------------------------------------

## 🔌 API Contract and Data Science Integration

The service exposes interactive OpenAPI documentation through Swagger UI
when the application is running:

`http://127.0.0.1:8000/docs`

### 🌐 Endpoints

  -----------------------------------------------------------------------
  Method                Endpoint                    Purpose
  --------------------- --------------------------- ---------------------
  `GET`                 `/api/v1/health`            Checks whether the
                                                    service is ready.

  `POST`                `/api/v1/ai/plan-savings`   Computes an appliance
                                                    adjustment plan using
                                                    A\* or UCS.
  -----------------------------------------------------------------------

### 🔄 Data Science Handoff

The intended end-to-end flow begins with the BILLANG Data Science
service and continues with this search service.

1.  The client sends meter-period data to the Data Science endpoint:

    `POST /api/v1/ds/analyze-consumption`

    The sample flow is represented by `fixtures/ds_meter_periods.json`
    and `fixtures/ds_analysis_response.json`.

2.  If the returned `budget` is non-null and `budget.over_budget` is
    `true`, the client obtains the planning inputs from the Data Science
    response:

    -   `budget.target_kwh_reduction_per_day`, represented as an exact
        six-decimal string (for example, `"1.467130"`).
    -   `latest_period.rate_php_per_kwh`.
    -   `latest_period.rate_basis`.
    -   `latest_period.rate_reference`.
    -   `data_origin`, which is either `"synthetic"` or `"app_input"`.

3.  The client forwards those values, together with the room's appliance
    inventory, to:

    `POST /api/v1/ai/plan-savings`

    The request also includes:

    -   `target_source`, set to `"ds_budget"` or `"manual"`.
    -   `algorithm`, set to `"astar"` by default or `"ucs"`.
    -   Optional `substitution` configuration.
    -   The room's `appliances` list.

The `fixtures/ds_linked.json` file provides a sample request constructed
from the upstream Data Science response.

### 🛡️ Validation and Response Codes

The API validates the request before solving the planning problem.

**Decimal values**

-   The energy-reduction target must be nonnegative and have no more
    than six decimal places.
-   The electricity rate must be a strictly positive decimal value in
    PHP/kWh.
-   Decimal values are supplied as strings to preserve their precision.

**Appliance inventory**

-   A request may contain up to **8 appliances**.

-   Appliance IDs and names must be unique and nonempty.

-   `watts`, `step_minutes`, and `inconvenience_weight` must be positive
    integers.

-   `step_minutes` must not exceed 1,440.

-   Operating-time bounds must satisfy:

    \[
    0`\leq`{=tex}`\text{min}`{=tex}`\leq`{=tex}`\text{current}`{=tex}`\leq`{=tex}`\text{max}`{=tex}`\leq1{,}`{=tex}440
    \]

**Substitution configuration**

-   The AC and fan IDs must be distinct and valid.
-   AC power must be greater than fan power.

**State-space limit**

-   The HTTP route enforces a maximum of **50,000 Cartesian states**.

**Response behavior**

  ---------------------------------------------------------------------
  HTTP status                        Response behavior
  ---------------------------------- ----------------------------------
  `200`                              Returns either `status: "success"`
                                     or `status: "no_solution"` for a
                                     valid request.

  `422`                              Returns field-level validation
                                     details for invalid schemas,
                                     out-of-range minutes, invalid
                                     substitution references,
                                     unsupported algorithms, or
                                     oversized inventories.
  ---------------------------------------------------------------------

A successful response includes the appliance adjustments, exact
watt-minute savings, kWh/day savings, estimated 30-day peso savings, and
total inconvenience cost.

A valid request that exceeds the exact achievable capacity returns
`status: "no_solution"`, the maximum achievable savings, and:

`reason: "target_exceeds_exact_capacity"`

------------------------------------------------------------------------

## 🚀 Installation and Verification

The project was tested with **Python 3.12**.

### 1. 📥 Clone the Repository

``` bash
git clone https://github.com/joelaguzar/billang-ai-search.git
cd billang-ai-search
```

### 2. 📦 Create a Virtual Environment and Install Dependencies

**Windows (PowerShell):**

``` powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**macOS / Linux:**

``` bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

### 3. 🧪 Run the Automated Test Suite

**Windows (PowerShell):**

``` powershell
.\.venv\Scripts\python.exe -m pytest -q
```

**macOS / Linux:**

``` bash
.venv/bin/python -m pytest -q
```

### 4. 🔍 Verify Search Optimality

To run the tests that compare the search algorithms with the independent
exhaustive-enumeration oracle:

``` bash
python -m pytest -q tests/test_search_optimality.py
```

These tests verify the search results against the reference
implementation for the hand-trace, Data Science-linked, and supported
edge-case scenarios.

### 5. ▶️ Start the FastAPI Service

``` bash
python -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

Open the Swagger UI documentation in a browser:

`http://127.0.0.1:8000/docs`

Expand **POST `/api/v1/ai/plan-savings`**, select **Try it out**, and
submit the sample request from:

`fixtures/ds_linked.json`

Compare the returned response with:

`fixtures/ds_linked_expected.json`

You can also test an above-capacity target using:

`fixtures/above_capacity_expected.json`

------------------------------------------------------------------------

## ⚠️ Assumptions and Limitations

The results produced by the planner depend on the input data and the
model's simplifying assumptions.

-   **Synthetic room and benchmark data.** The fixture inventories,
    effective appliance wattages, and roommate-assigned inconvenience
    weights are synthetic modeling inputs. The example uses Meralco's
    published typical residential non-lifeline benchmark, identified in
    the project data as `meralco_200kwh_2026`.
-   **Constant average-power assumption.** Daily energy estimates are
    calculated by multiplying effective wattage by operating minutes.
    Actual appliance consumption may vary due to thermal conditions,
    compressor or inverter cycling, usage patterns, and other operating
    factors.
-   **Billing factors outside the model.** Thermal comfort, overlapping
    schedules, fixed metering charges, taxes, and utility billing
    adjustments are not modeled by the search algorithm.
-   **No machine-learning training.** The planner uses deterministic
    classical search over user-declared inputs. It does not train on
    historical consumption data or use weather forecasting.
-   **No direct hardware control.** The service generates an adjustment
    plan; it does not control appliances or smart plugs.
-   **Preference-based substitution.** The AC-to-fan substitution models
    an agreed roommate preference for maintaining airflow. It is a
    configurable planning assumption, not a universal physical
    requirement.

The resulting plan should therefore be interpreted as an optimization
over the supplied model and constraints, rather than a guarantee of
actual household energy consumption or comfort.

------------------------------------------------------------------------

## 📚 References

1.  **UC Berkeley CS 188.** *Introduction to Artificial Intelligence ---
    Chapter 1: Search* (Sections 1.2--1.4).
    https://inst.eecs.berkeley.edu/\~cs188/textbook/search/
2.  **Russell, S. J., & Norvig, P. (2021).** *Artificial Intelligence: A
    Modern Approach* (4th Global Edition, Chapter 3). Pearson. ISBN
    978-1292401133. https://aima.cs.berkeley.edu/global-index.html
3.  **Hart, P. E., Nilsson, N. J., & Raphael, B. (1968).** A formal
    basis for the heuristic determination of minimum cost paths. *IEEE
    Transactions on Systems Science and Cybernetics, 4*(2), 100--107.
    https://doi.org/10.1109/TSSC.1968.300136
4.  **Meralco.** *Rates Archive*; *November 2026 Residential Rate
    Advisory*; and *Appliance Calculator Guide*.
    -   [Rates
        Archive](https://www.meralco.com.ph/governance/regulatory/rates-archive)
    -   [November 2026
        Advisory](https://www.meralco.com.ph/media/advisories/higher-residential-rates-this-november-2026)
    -   [Appliance
        Guide](https://www.meralco.com.ph/residential/bright-ideas/manage-your-monthly-consumption)
5.  **U.S. Department of Energy.** *Estimating Appliance and Home
    Electronic Energy Use*.
    https://www.energy.gov/energysaver/estimating-appliance-and-home-electronic-energy-use
6.  **Python Software Foundation and FastAPI.**
    -   Python documentation: *`heapq` --- Priority Queue Implementation
        Notes*.
        https://docs.python.org/3/library/heapq.html#priority-queue-implementation-notes
    -   FastAPI documentation: *Handling Errors*.
        https://fastapi.tiangolo.com/tutorial/handling-errors/
7.  **United Nations.** *Sustainable Development Goal 12, Target 12.8*.
    https://sdgs.un.org/goals/goal12
8.  **BILLANG Data Science.** Upstream consumption decomposition and
    budget engine. https://github.com/joelaguzar/billang-data-science

------------------------------------------------------------------------

## 👥 Project Team and AI Assistance Disclosure

### 🤝 Group Members

-   **Aguzar, Joel Lazernie**
-   **Dimayuga, Kristal Clarisse**
-   **Perez, Brian Kristofer**
-   **Saludo, Noel Zyrence**

### 🤖 AI Assistance Disclosure

ChatGPT and Google AIStudio assisted with implementation, validation,
and packaging.
