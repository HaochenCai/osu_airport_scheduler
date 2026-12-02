# OSU Airport Operations ILP

This is a **0-1 integer linear program**. It estimates the maximum number of airport operations (flights and simulator sessions) that current aircraft, instructors, and simulators can support over a planning horizon (typically one week).

It is an **operations** model, not a pilot-training model. It does not use syllabus progress, prerequisites, or “on-track” lesson counts.

Weather \(\omega_t\) and unplanned maintenance \(\mu_r\) are **input parameters**, not decision variables. Every constraint below is linear.

---

## Sets

| Symbol | Meaning |
|---|---|
| \(D\) | Days in the horizon |
| \(T\) | Time slots (generated from open hours and slot length) |
| \(T_d \subseteq T\) | Slots on day \(d\) |
| \(K\) | Users who book resources (students, renters, etc.) |
| \(L\) | Operation types |
| \(L^F \subseteq L\) | Air operations (`air_dual`, `air_solo`) |
| \(L^S \subseteq L\) | Simulator operations (`sim`) |
| \(R^F, R^I, R^S\) | Aircraft, instructors, simulators |
| \(R^I_\ell, R^F_\ell, R^S_\ell\) | Resources qualified for type \(\ell\) |
| \(\mathcal{F}\) | Feasible starts: user \(k\) may begin type \(\ell\) at slot \(t\) |

A start \((k,\ell,t)\) is in \(\mathcal{F}\) only if:

- the operation fits in consecutive slots on the **same day**
- the user is available for every occupied slot
- a qualified resource exists for each required resource type
- if \(\ell\) is an air operation and \(\omega_t = 0\), the start is forbidden

If type \(\ell\) starts at \(t\) and lasts \(\Delta_\ell\) slots, it occupies

\[
O(\ell,t) = \{t, t+1, \ldots, t+\Delta_\ell-1\}.
\]

---

## Parameters

| Symbol | Meaning |
|---|---|
| \(\Delta_\ell\) | Duration of type \(\ell\), in slots |
| \(w_\ell\) | Weight of type \(\ell\) (default 1) |
| \(a^I_\ell, a^F_\ell, a^S_\ell\) | 1 if type \(\ell\) needs an instructor / aircraft / simulator |
| \(n_{k\ell}\) | Max number of type-\(\ell\) operations user \(k\) may complete |
| \(\omega_t \in [0,1]\) | Flyable fraction of air slot \(t\) |
| \(\mu_r \in [0,1]\) | Aircraft \(r\) availability after unplanned downtime |
| \(A_{kt}, A_{rt}\) | Availability of a user or resource in a slot (0/1) |
| \(\alpha^K_k, \alpha^I_r\) | Daily slot limits |
| \(\beta^K_k, \beta^I_r\) | Horizon (weekly) slot limits |

Typical flags:

- `air_dual`: instructor + aircraft
- `air_solo`: aircraft only
- `sim`: instructor + simulator

If `demand_mode = unconstrained`, then \(n_{k\ell} = |T|\). That is the resource-only upper bound.

---

## Decision variables

All variables are binary and created only for feasible starts.

\[
\begin{aligned}
x_{k\ell t} &= 1 && \text{if user } k \text{ starts operation type } \ell \text{ at slot } t \\
y^I_{k\ell rt} &= 1 && \text{if that operation uses instructor } r \\
y^F_{k\ell rt} &= 1 && \text{if that operation uses aircraft } r \\
y^S_{k\ell rt} &= 1 && \text{if that operation uses simulator } r
\end{aligned}
\]

---

## Objective

Maximize the weighted number of completed operations:

\[
\max \quad Q = \sum_{(k,\ell,t)\in\mathcal{F}} w_\ell \, x_{k\ell t}
\]

If every weight is 1, \(Q\) is simply the number of scheduled operations.

---

## Constraints

### C1 — Demand cap

User \(k\) cannot complete more than \(n_{k\ell}\) operations of type \(\ell\).

\[
\sum_{t:\,(k,\ell,t)\in\mathcal{F}} x_{k\ell t} \le n_{k\ell}
\qquad \forall k\in K,\; \ell\in L
\]

### C2 — Instructor assignment

If the operation needs an instructor, exactly one qualified instructor is assigned. Otherwise no instructor variable is created.

\[
\sum_{r\in R^I_\ell} y^I_{k\ell rt} = a^I_\ell \, x_{k\ell t}
\qquad \forall (k,\ell,t)\in\mathcal{F}
\]

### C3 — Aircraft assignment

\[
\sum_{r\in R^F_\ell} y^F_{k\ell rt} = a^F_\ell \, x_{k\ell t}
\qquad \forall (k,\ell,t)\in\mathcal{F}
\]

### C4 — Simulator assignment

\[
\sum_{r\in R^S_\ell} y^S_{k\ell rt} = a^S_\ell \, x_{k\ell t}
\qquad \forall (k,\ell,t)\in\mathcal{F}
\]

C2–C4 are linear equalities. We do **not** write products such as \(y^I \cdot y^F = x\).

### C5 — User occupancy

A user can be in at most one operation in any slot.

\[
\sum_{\substack{(k,\ell,t)\in\mathcal{F} \\ \tau \in O(\ell,t)}} x_{k\ell t} \le 1
\qquad \forall k\in K,\; \tau\in T
\]

### C6 — Instructor occupancy

An instructor can teach at most one operation in any slot.

\[
\sum_{\substack{(k,\ell,t)\in\mathcal{F} \\ \tau \in O(\ell,t)}} y^I_{k\ell r t} \le 1
\qquad \forall r\in R^I,\; \tau\in T
\]

### C7 — Aircraft occupancy

An aircraft can fly at most one operation in any slot.

\[
\sum_{\substack{(k,\ell,t)\in\mathcal{F} \\ \tau \in O(\ell,t)}} y^F_{k\ell r t} \le 1
\qquad \forall r\in R^F,\; \tau\in T
\]

### C8 — Simulator occupancy

A simulator can run at most one session in any slot.

\[
\sum_{\substack{(k,\ell,t)\in\mathcal{F} \\ \tau \in O(\ell,t)}} y^S_{k\ell r t} \le 1
\qquad \forall r\in R^S,\; \tau\in T
\]

Unavailable slots (including planned maintenance) never receive assignment variables.

### C9 — Instructor daily limit

\[
\sum_{\substack{(k,\ell,t)\in\mathcal{F} \\ \tau \in T_d \cap O(\ell,t)}} y^I_{k\ell r t} \le \alpha^I_r
\qquad \forall r\in R^I,\; d\in D
\]

### C10 — Instructor weekly / horizon limit

\[
\sum_{\substack{(k,\ell,t)\in\mathcal{F} \\ \tau \in O(\ell,t)}} y^I_{k\ell r t} \le \beta^I_r
\qquad \forall r\in R^I
\]

### C11 — User daily limit

\[
\sum_{\substack{(k,\ell,t)\in\mathcal{F} \\ \tau \in T_d \cap O(\ell,t)}} x_{k\ell t} \le \alpha^K_k
\qquad \forall k\in K,\; d\in D
\]

### C12 — User weekly / horizon limit

\[
\sum_{\substack{(k,\ell,t)\in\mathcal{F} \\ \tau \in O(\ell,t)}} x_{k\ell t} \le \beta^K_k
\qquad \forall k\in K
\]

### C13 — Aircraft air-hour budget (weather and unplanned MX)

Only air operations count. Simulator sessions are not reduced by \(\omega_t\).

\[
\sum_{k\in K}\sum_{\ell\in L^F}\sum_{t} \Delta_\ell \, y^F_{k\ell r t}
\le \mu_r \sum_{t\in T} A_{rt}\,\omega_t
\qquad \forall r\in R^F
\]

- \(\omega_t = \mu_r = 1\): ideal upper bound (no weather loss, no unplanned downtime)
- \(\omega_t = 0\): no air operation may start at \(t\) (already removed from \(\mathcal{F}\))
- later, \(\omega\) and \(\mu\) can be replaced by rates estimated from airport history

---

## What this version does not include

- Training prerequisites or student progress
- Session-index symmetry / Benders cuts
- Maximum duty span or overnight rest (can be added later, still linearly)
- Weather or maintenance as decision variables (that would leave ILP)
- Recourse / rescheduling after cancellations (Monte Carlo layer)

---

## Setup

From the `optimization` directory, with Python 3.9 or newer:

```bash
cd optimization
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

The solver is PuLP with CBC. The Excel reader is openpyxl. No other install is required.

## Local page

The page edits the same sheets as the Excel workbook and solves them on this computer.

```bash
cd optimization
.venv/bin/python -u ui_server.py
```

Open http://127.0.0.1:8765. The server listens only on this machine. Press Solve to build the model and run CBC. The page then shows the status, Q, the number of operations, the model size, a Gantt chart, and the schedule. Dual is blue, solo is green, and simulator is orange.

The same workbook can be solved from the command line:

```bash
.venv/bin/python run.py --input data/input_template.xlsx --output data/output_schedule.xlsx
```

`--write-template` writes an empty workbook with the required headers. Constraint names in the solver match C1–C13 above (`C1_demand_...`, `C13_air_budget_...`, etc.).

## Examples

The page has five buttons. Each one loads a complete workbook.

1. **Small example.** Three days, 08:00–16:00. Two aircraft in service, two instructors, one simulator, and six users. Dual lasts two slots. Optimal Q is 21.
2. **Add a user.** The small example plus U7 and U8. U7 has demand and availability, so U7 is scheduled. U8 is only a name, so that row stays empty. Optimal Q is 22.
3. **Clear weather block.** The small example with D2 12:00 flyable. Optimal Q stays 21 because other limits are already full. The Gantt bars move.
4. **Full week.** Monday–Friday, 08:00–16:00. Four aircraft in service, four instructors, two simulators, and twelve users. Optimal Q is 32.
5. **Airport data.** The current OSU Airport fleet and dispatch hours. Twenty-three aircraft and two Frasca simulators. Every booking is two hours. Monday–Thursday 07:00–24:00, Friday and Saturday 07:00–21:00, Sunday 08:30–17:00. Eight aircraft are in planned maintenance all week. N140SU and N350SU cannot fly Monday–Thursday 21:00–24:00. Instructors, users, and demand are blank, so Q is 0 until staff fill them.

## Tests

From the `optimization` directory:

```bash
.venv/bin/python test_tiny.py
.venv/bin/python test_smoke.py
```

`test_tiny.py` is an in-memory four-slot model and expects Optimal Q = 4. `test_smoke.py` rebuilds the three-day example and expects Optimal Q = 21, including the Gantt sheet in `data/output_smoke.xlsx`.

## Sheets for airport staff

Load **Airport data**, then fill the blank sheets. A name alone is not enough to schedule someone.

Fill these before solving a real week:

| Sheet | What to enter |
|---|---|
| Instructors | One row per CFI: id, name, daily slot cap, weekly slot cap. Caps count occupied slots. A two-hour block uses two slots. |
| Users | One row per person who books: id, name, daily slot cap, weekly slot cap. |
| Demand | For each user and operation (`dual`, `solo`, `sim`), the maximum number of times that person may complete it this week. A user with no demand row is not scheduled. |
| Instructor capability | One row per CFI and operation that person may teach. Leave the sheet empty only when every CFI may teach every operation. |
| User availability | One row per user and day. Leave the sheet empty only when every user is free for every open hour. After the first row is entered, anyone not listed is unavailable. |
| Instructor availability | Same rule as user availability. |

Fill these when the week is not the default:

| Sheet | What to enter |
|---|---|
| Weather | Flyable fraction from 0 to 1. Zero blocks an air start in that slot. Leave Start blank to apply the value to the whole day. An empty sheet means every slot is fully flyable. |
| Planned maintenance | Change the rows when the dispatch board changes. An aircraft in this window cannot fly. The eight current down aircraft, and the two day-only night blocks, are already entered. |
| Aircraft | Leave Availability (`mu`) blank to use 1, which means no unplanned downtime. Clear In service to drop a tail from the model. |
| Aircraft availability, Simulator availability | Leave empty when the only downtime is planned maintenance and the simulators follow dispatch hours. |

Operating hours, aircraft tails, simulators, and operation types are already filled. Grades, syllabus progress, and stage checks are not inputs.
