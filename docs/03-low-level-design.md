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
        +on_request(request) dict
        +on_state(state)
        +evaluate(plan, request)*
    }
    class InsertionDispatcher { +evaluate(plan, request) }
    class NearestDispatcher { +evaluate(plan, request) }
    class RemoteDispatcher {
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
        +start_time(now) float
        +timeline(stops, now) list
        +cost(stops, now) float
        +best_insertion(request)
        +commit(stops, now)
        +apply_state(state)
        +queue() list
    }
    class Stop {
        +floor, pickups, dropoffs, extra_s
        +n_moving() int
        +load_change() int
        +copy() Stop
    }
    class Simulator {
        +now, events, rng, log
        +run() EventLog
        +schedule(time, kind, target, token)
        +draw_boarding(spec) float
        +report(state)
        +retry(passenger)
    }
    class SimElevator {
        +state, floor, inside
        +plan: ElevatorPlan
        +assign(passenger, sim)
        +handle(kind, sim)
        +state_report(now) dict
    }
    class Passenger { +request_id, time_s, src, dst, pickup_time, dropoff_time }
    class EventLog { +record(passenger, event, time, floor) +write_csv(path) }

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
    SimElevator *-- ElevatorPlan : routes its stops
    SimElevator o-- Passenger
```

## 3.2 Who orders the stops

The contract's `Response` names only the elevator (§10), and the elevator reports its own `queue`
(§8). So **the dispatcher chooses the elevator and the elevator orders its stops.** Our elevators
order stops with the same insertion routine the algorithm uses (`ElevatorPlan.best_insertion`):
each `SimElevator` keeps its own `ElevatorPlan`, corrected at every stop with its real times.
Because both sides run the same routine on the same reports, the algorithm's forecast of every
stop is exact when boarding times are deterministic (`std = 0`, verified by tests).

## 3.3 `algorithm/` – runs on the PC and on the ESP32

MicroPython-compatible: no file I/O, no networking, no type annotations, no `abc` / `dataclasses`.

### `ElevatorSpec` – static, immutable elevator data
| Method | Description |
|---|---|
| `from_config(d)` *(static)* | Builds from a contract `Elevator`; the only place that knows the contract's key names |
| `serves(src, dst)` | Both floors in `floors` |
| `travel_time(a, b)` | Rest to rest: `2√(Δ/a)` if `Δ < v²/a`, else `Δ/v + v/a` |
| `dwell_time(n, boarding_total=None)` | `door_open + boarding + door_close`; `boarding = n × mean` unless actual total given |

`expand_floors(floors)` (same module) turns a contract `Floors` value into a set; the validator
reuses it.

### `Stop` – one planned stop
`floor`, `pickups`, `dropoffs` (request ids), `extra_s` (extra dwell, e.g. doors reopening).
`n_moving()` = pickups + dropoffs; `load_change()` = pickups − dropoffs; `copy()` for candidates.

### `ElevatorPlan` – a model of one elevator
| Field | Meaning |
|---|---|
| `anchor_floor`, `anchor_time` | Next moment the elevator is at rest, doors closed, ready to move |
| `onboard` | Passengers inside at the anchor |
| `stops` | Planned stops after the anchor |

| Method | Description |
|---|---|
| `start_time(now)` | `anchor_time` if busy; `max(anchor_time, now)` if idle (an idle car cannot leave in the past) |
| `timeline(stops, now)` | Door-open time of each stop; `None` if capacity is exceeded |
| `cost(stops, now)` | Σ drop-off times (Σ*D*; *t* is fixed, so ΔΣ*T* = ΔΣ*D*) |
| `best_insertion(request)` | Cheapest feasible insertion: `(Δ, stops)`. **Read-only** |
| `commit(stops, now)` | Adopts the plan |
| `apply_state(state)` | Removes the finished stop, moves the anchor to the reported floor/time, drops planned stops missing from the reported `queue`, uses `persons` if present |
| `queue()` | Stop floors, contract format |

**Candidates.** New stop in any slot, or merge into an existing stop on the same floor; drop-off
after pickup. With *n* stops: (n+1)(n+2)/2 slot pairs, each evaluated in O(n). Candidates are
generated lazily (`yield`) to save memory on the ESP32.

**Locked first stop.** A non-empty plan means the car is already heading to (or standing at)
`stops[0]`: no new stop may be inserted before it, but passengers may merge into it.

**Doors reopening.** Merging into `stops[0]` after its doors started closing makes them reopen; the
plan adds `(now − closing start) + door_open` to that stop's `extra_s`, exactly as the simulator
behaves.

### Dispatchers (*Template Method*)
| Class | Role |
|---|---|
| `Dispatcher` | Interface; methods raise `NotImplementedError` (no `abc` in MicroPython) |
| `PlanBasedDispatcher` | Keeps a plan per elevator. `on_request`: for each elevator in config order call `evaluate`, choose the lowest cost, `commit`, return the `Response`. `on_state` → `apply_state` |
| `InsertionDispatcher` | `evaluate` = `best_insertion`: cost is Δ, the added total time of everyone |
| `NearestDispatcher` | Baseline. `evaluate` = pickup time of the new passenger under the same routing; ignores the delay to others |

**Tie-breaking.** `EPSILON = 0.001 s`: an elevator replaces the current best only if cheaper by
more than `EPSILON`; otherwise the earlier one in `config` wins. Keeps decisions identical on the PC
(double precision) and MicroPython (single precision).

## 3.4 `simulator/` – PC only

### `Simulator` – discrete-event engine
Validates the input (fail fast), runs events from a heap (`heapq`) ordered by
`(time, priority, sequence)`: elevator events before `REQUEST` at the same time (freshest state),
sequence for determinism. Services for elevators: `schedule`, `draw_boarding`
(`max(gauss(mean, std), min)` from `Random(seed)`), `report` (`ElevatorState` → dispatcher),
`retry`. Raises if a passenger never arrives.

| Event | Handling |
|---|---|
| `REQUEST` | `Request` → dispatcher → `Response` (validated), `ASSIGN` row, `SimElevator.assign` |
| `ARRIVE` | Doors start opening |
| `DOORS_OPEN` | Exits, then boardings (capacity checked): `DROPOFF` / `PICKUP` rows, times drawn |
| `DOORS_CLOSED` | `ElevatorState` sent; depart to the next stop or become idle |

### `SimElevator` – the real elevator
States `IDLE → MOVING → OPENING → BOARDING → (DOORS_CLOSED) → MOVING | IDLE`.
`assign(passenger, sim)` routes the passenger with its own plan. A passenger merged into the stop
where the car stands boards immediately if the doors are open, or makes them reopen if closing
(a token cancels the superseded `DOORS_CLOSED`).

**Random draw order:** at each stop exits first, then boardings, each by `request_id` (string
order, so `R10 < R2`).

**Full car:** a passenger left behind calls again with id `R42` → `R42.2` → `R42.3`. The generator
never uses `.` in ids. With consistent models this does not happen; the path is defensive.

### `Passenger`, `EventLog`
`Passenger` – dataclass: request fields, `elevator_id`, `pickup_time`, `dropoff_time`.
`EventLog` – `record(...)`, `write_csv(path)` (rows already chronological).

### `RemoteDispatcher` (task 11)
Implements `Dispatcher` by sending each call to the ESP32. Envelope with a `type` field; the body is
the contract object:

| Sent | Reply |
|---|---|
| `{"type": "start", "config": {...}}` | `{"type": "ok"}` |
| `{"type": "request", ...Request}` | `{"type": "response", ...Response}` |
| `{"type": "state", ...ElevatorState}` | `{"type": "ok"}` |

Every message is acknowledged, so a state report is processed before the next request. The device
strips `type` before validation. No reply within `timeout_s` → the run stops.

## 3.5 Other packages

| Module | Content |
|---|---|
| `contract/csv_io.py` | `read/write_requests`, `read/write_output` – exact contract formats |
| `generator/` | `RequestGenerator.generate(duration_s, rate_per_min, pattern)`: Poisson arrivals; patterns (incoming / outgoing / interfloor share) `up_peak` 85/5/10, `down_peak` 5/85/10, `lunch` 40/40/20, `interfloor` 10/10/80 – our assumptions; only valid requests. CLI `python -m generator` |
| `analysis/` | `Metrics`: summary and comparison from any `output.csv`; links `R42.2` to `R42` |
| `gui/` | `ReplayViewer`: replays `output.csv`; positions between stops recomputed with `ElevatorSpec` |

## 3.6 Known contract gaps (to raise with the class)

1. **Retried requests** get an unrelated id, so the measured total time starts at the retry. Our
   `R42.2` convention works around it locally.
2. **Random draw order** is not specified, so "same seed → same run" cannot hold across simulators.
3. **Passenger weight** is not defined; `max_weight_kg` can only be enforced through `load_kg`.
