# 3. Low-Level Design

Main classes per package, their public methods, and the design decisions behind them.
Messages between components are plain `dict`s in the exact shape of the class contract.

## 3.1 Class diagram

```mermaid
classDiagram
    direction LR
    class Dispatcher {
        <<interface>>
        +start(config)
        +on_request(request) dict
        +on_state(state)
    }
    class PlanBasedDispatcher {
        +plans: dict~str, ElevatorPlan~
        +start(config)
        +on_state(state)
    }
    class InsertionDispatcher { +on_request(request) dict }
    class NearestDispatcher { +on_request(request) dict }
    class RemoteDispatcher {
        +host, port, timeout_s
        +start(config)
        +on_request(request) dict
        +on_state(state)
    }
    class ElevatorSpec {
        +from_config(d)$ ElevatorSpec
        +serves(src, dst) bool
        +travel_time(a, b) float
        +dwell_time(n, boarding_total) float
    }
    class ElevatorPlan {
        +anchor_floor, anchor_time, onboard
        +stops: list~Stop~
        +timeline(stops) list
        +cost(stops) float
        +best_insertion(request)
        +commit(stops)
        +apply_state(state)
        +queue() list
    }
    class Stop {
        +floor, pickups, dropoffs
        +n_moving() int
        +load_change() int
    }
    class Simulator {
        +now, events, rng
        +run() EventLog
        +schedule(time, kind, payload)
    }
    class SimElevator {
        +state, floor, queue, inside
        +assign(passenger, now)
        +handle(event, sim)
        +state_report(now) dict
    }
    class Passenger { +request_id, src, dst, pickup_time, dropoff_time }
    class EventLog { +record(...) +write_csv(path) }

    Dispatcher <|.. PlanBasedDispatcher
    Dispatcher <|.. RemoteDispatcher
    PlanBasedDispatcher <|-- InsertionDispatcher
    PlanBasedDispatcher <|-- NearestDispatcher
    PlanBasedDispatcher o-- ElevatorPlan
    ElevatorPlan o-- Stop
    ElevatorPlan --> ElevatorSpec
    Simulator --> Dispatcher
    Simulator o-- SimElevator
    Simulator --> EventLog
    SimElevator --> ElevatorSpec
    SimElevator o-- Passenger
```

## 3.2 `algorithm/` – runs on the PC and on the ESP32

Must stay MicroPython-compatible: no file I/O, no networking, no `abc` / `dataclasses`.

### `ElevatorSpec` – static, immutable elevator data
| Method | Description |
|---|---|
| `from_config(d)` *(static)* | Builds from a contract `Elevator`; the only place that knows the contract's key names |
| `serves(src, dst)` | Both floors in `floors` |
| `travel_time(a, b)` | Rest-to-rest time: `2√(Δ/a)` if `Δ < v²/a`, else `Δ/v + v/a` |
| `dwell_time(n, boarding_total=None)` | `door_open + boarding + door_close`; `boarding = n × mean` unless the actual total is given |

The single source of the physics formulas, shared by the algorithm (forecast with the mean) and the
simulator (actual drawn times).

### `Stop` – one stop in a plan
Fields `floor`, `pickups`, `dropoffs` (lists of `request_id`).
`n_moving()` = pickups + dropoffs (dwell time); `load_change()` = pickups − dropoffs (capacity).
Several passengers at the same floor share one stop.

### `ElevatorPlan` – the algorithm's model of one elevator
| Field | Meaning |
|---|---|
| `anchor_floor`, `anchor_time` | Next moment the elevator is at rest, doors closed, ready to move |
| `onboard` | Passengers inside at the anchor |
| `stops` | Planned stops after the anchor |

| Method | Description |
|---|---|
| `timeline(stops)` | Door-open time of each stop from the anchor; `None` if capacity is exceeded |
| `cost(stops)` | Σ door-open times of all drop-offs (Σ*D*; since *t* is fixed, ΔΣ*T* = ΔΣ*D*) |
| `best_insertion(request)` | Tries every pickup slot and every later drop-off slot, plus merging into existing stops at the same floor; returns the feasible option with the smallest added Σ*T*. **Read-only** |
| `commit(stops)` | Adopts the chosen plan |
| `apply_state(state)` | New anchor = reported `floor` / `time_s`; drops the finished stop; uses `persons` if present |
| `queue()` | Stop floors, in contract format |

**Anchor rule.** The stop an elevator is already heading to is locked; insertions go after it.
Trade-off: a passenger on a floor the car is passing may wait, in exchange for exact rest-to-rest
forecasts that match the `ElevatorState` reports (sent at the end of each stop).

**Complexity.** With *n* stops there are (n+1)(n+2)/2 insertion options, each evaluated in O(n):
well under a millisecond on the ESP32.

### Dispatchers
| Class | Role |
|---|---|
| `Dispatcher` | Interface. Methods raise `NotImplementedError` (no `abc` in MicroPython) |
| `PlanBasedDispatcher` | Holds `plans`; implements `start` (anchor = `initial_floor`, t = 0) and `on_state` |
| `InsertionDispatcher` | For each eligible elevator calls `best_insertion`, picks the smallest added cost, `commit`s it |
| `NearestDispatcher` | Baseline: elevator that reaches `src` first, stops appended at the end of its queue |

**Tie-breaking.** `EPSILON = 0.001 s`. An elevator replaces the current best only if its cost is
lower by more than `EPSILON`; otherwise the earlier elevator in `config` wins. This keeps decisions
deterministic and identical on the PC (double precision) and on MicroPython (single precision).

## 3.3 `simulator/` – PC only

### `Simulator` – discrete-event engine
`__init__(config, requests, dispatcher)` validates the input (fail fast) and schedules a `REQUEST`
event per request. `run()` pops events from a heap (`heapq`) in order and handles them.

| Event | Handling |
|---|---|
| `REQUEST` | `Request` → dispatcher → `Response` (validated), `ASSIGN` row, `SimElevator.assign` |
| `ARRIVE` | Doors start opening |
| `DOORS_OPEN` | `PICKUP`/`DROPOFF` rows, boarding times drawn |
| `DOORS_CLOSED` | `ElevatorState` sent; depart to the next stop or become idle |

**Event order:** by `(time, priority, sequence)`. Elevator events come before `REQUEST` at the same
time, so the dispatcher decides with the freshest state; the sequence number makes equal events
deterministic.

### `SimElevator` – the real elevator
State machine `IDLE → MOVING → OPENING → BOARDING → CLOSING → MOVING | IDLE`.
`assign(passenger, now)`, `handle(event, sim)`, `state_report(now)`.

**Random draw order** (determinism, not defined by the contract): at each stop, exiting passengers
first, then boarding ones; within each group by `request_id` (plain string order, so `R10 < R2`).
Each draw: `max(normal(mean, std), min)` from the simulator's `rng`.

**Full car.** A waiting passenger who cannot board gets a new request. By our convention its id is
the original id plus a suffix: `R42` → `R42.2` → `R42.3`. The generator never uses `.` in ids.

### `Passenger`, `EventLog`
`Passenger` – data class with the request fields, `elevator_id`, `pickup_time`, `dropoff_time`.
`EventLog` – `record(...)`, `write_csv(path)` in the exact `output.csv` format (contract §12).

### `RemoteDispatcher`
Implements `Dispatcher` by sending each call to the ESP32. Every message is wrapped in an envelope
with a `type` field; the body is exactly the contract object:

| Sent | Reply |
|---|---|
| `{"type": "start", "config": {...}}` | `{"type": "ok"}` |
| `{"type": "request", ...Request}` | `{"type": "response", ...Response}` |
| `{"type": "state", ...ElevatorState}` | `{"type": "ok"}` |

Every message is acknowledged, so a state report is processed before the next request. The device
strips `type` before validation. No reply within `timeout_s` → the run stops (no guessed answers).
The envelope is transport-only and never written to files.

## 3.4 Other packages

| Class | Methods | Notes |
|---|---|---|
| `RequestGenerator` (`generator/`) | `generate(duration_s, rate_per_min, pattern)`, `write_csv(...)` | Poisson arrivals (exponential gaps); patterns `up_peak`, `down_peak`, `interfloor`, `mixed`; only valid requests (rule 6) |
| `Metrics` (`analysis/`) | `from_csv(path)`, `summary()`, `compare(runs)` | Works on any `output.csv`; links `R42.2` to `R42`; reports orphan requests (`ASSIGN` only) |
| `ReplayViewer` (`gui/`) | `play(speed)` | Needs `config` too: positions between stops are recomputed with `ElevatorSpec` |

## 3.5 Known contract gaps (to raise with the class)

1. **Retried requests.** A passenger who could not board gets an unrelated new id, so the measured
   total time starts at the retry, not at the original call. Our `R42.2` convention works around
   it locally.
2. **Random draw order** is not specified, so "same seed → same run" cannot hold across different
   simulators.
3. **Passenger weight** is not defined; `max_weight_kg` can only be enforced through `load_kg`.
