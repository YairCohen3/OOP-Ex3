# 3. Low-Level Design

Messages between components are plain `dict`s shaped exactly like the contract objects.

## Class diagram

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
        +on_request(request) dict
        +evaluate(plan, request)*
    }
    class InsertionDispatcher { +evaluate(plan, request) }
    class NearestDispatcher { +evaluate(plan, request) }
    class RemoteDispatcher { +link: Link }
    class ElevatorSpec {
        +from_config(d)$
        +serves(src, dst) bool
        +travel_time(a, b) float
        +dwell_time(n, total) float
        +position(a, b, t) float
    }
    class ElevatorPlan {
        +anchor_floor, anchor_time, onboard
        +stops: list~Stop~
        +timeline(stops, now) list
        +cost(stops, now) float
        +best_insertion(request)
        +commit(stops, now)
        +apply_state(state)
    }
    class Stop { +floor, pickups, dropoffs, extra_s }
    class Simulator {
        +run() EventLog
        +schedule(time, kind, target, token)
        +draw_boarding(spec) float
    }
    class SimElevator {
        +plan: ElevatorPlan
        +assign(passenger, sim)
        +handle(kind, sim)
        +state_report(now) dict
    }
    class Passenger
    class EventLog { +record() +write_csv(path) }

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
    SimElevator *-- ElevatorPlan
    SimElevator o-- Passenger
```

## `algorithm/` – runs on the PC and on the ESP32

No file I/O, networking, type annotations, f-strings, `abc` or `dataclasses` (MicroPython).
A static test enforces this.

**`ElevatorSpec`** – immutable elevator data. `from_config` is the only place that knows the
contract's key names. `travel_time` and `dwell_time` are the single source of the physics for the
algorithm, the simulator and the GUI. `dwell_time(n)` forecasts with the mean boarding time;
the simulator passes the actually drawn total.

**`Stop`** – `floor`, `pickups`, `dropoffs` (request ids), `extra_s` (extra dwell, e.g. doors
reopening). `n_moving()` sets the dwell time, `load_change()` the load.

**`ElevatorPlan`** – the model of one elevator.

| Member | Meaning |
|---|---|
| `anchor_floor`, `anchor_time`, `onboard` | next moment the car is at rest, doors closed, ready to move; passengers inside then |
| `start_time(now)` | an idle car cannot leave before `now` |
| `timeline(stops, now)` | door-open time at each stop; `None` if capacity is exceeded |
| `cost(stops, now)` | Σ drop-off times (`t` is fixed, so ΔΣT = ΔΣD) |
| `best_insertion(request)` | cheapest feasible insertion, read-only |
| `commit`, `apply_state`, `queue` | adopt a plan; correct it from a report (also drops stops missing from the reported queue); contract queue |

Rules: a non-empty plan is committed to `stops[0]`, so no new stop goes before it (merging into it
is allowed). Merging into `stops[0]` after its doors started closing adds the reopening time to
`extra_s`. Candidates are generated lazily (`yield`) to save memory.

**Dispatchers** (Template Method): `PlanBasedDispatcher.on_request` asks every elevator in config
order for `evaluate(plan, request)`, picks the lowest cost and commits it. `InsertionDispatcher`
evaluates the added total time Δ; `NearestDispatcher` the new passenger's pickup time.
Ties: an elevator wins only if cheaper by more than `EPSILON = 0.001 s`, otherwise the earlier one
in config, which keeps PC (double) and ESP32 (single precision) decisions identical.

## `simulator/` – PC only

**`Simulator`** – discrete-event engine on a heap ordered by `(time, priority, sequence)`.
At equal times elevator events come before requests, so decisions use the freshest state.

| Event | Handling |
|---|---|
| `REQUEST` | dispatcher → validated `Response` → `ASSIGN` → `SimElevator.assign` |
| `ARRIVE` | doors start opening |
| `DOORS_OPEN` | exits, then boardings (capacity checked) → `DROPOFF` / `PICKUP` |
| `DOORS_CLOSED` | `ElevatorState` to the dispatcher; leave or become idle |

`draw_boarding` = `max(gauss(mean, std), min)` from `Random(seed)`. Draw order is fixed: at each
stop exits first, then boardings, each sorted by `request_id`.

**`SimElevator`** – state machine `IDLE → MOVING → OPENING → BOARDING → MOVING | IDLE`. Routes its
stops with its own `ElevatorPlan`. A late passenger boards at once if the doors are open, or makes
them reopen if they are closing; a token cancels the superseded `DOORS_CLOSED`. A passenger left
behind calls again as `R42.2`, `R42.3`, … (the generator never uses `.` in ids).

**`Passenger`**, **`EventLog`** – data class; writer of `output.csv`.

**`RemoteDispatcher`** – implements `Dispatcher` over a `Link` (`TcpLink`, `BleLink`,
`SerialLink`, `LoopbackLink`). Each message is one JSON line in an envelope:

| Sent | Reply |
|---|---|
| `{"type":"start","config":{…}}` | `{"type":"ok"}` |
| `{"type":"request", …Request}` | `{"type":"response", …Response}` |
| `{"type":"state", …ElevatorState}` | `{"type":"ok"}` |
| `{"type":"echo"}`, `{"type":"info"}` | transport test, device details |

Every reply carries `compute_us`. The device strips `type` before validation.

## Other packages

| Package | Content |
|---|---|
| `contract/` | `validator.py` (schema + §13 rules), `csv_io.py` (exact CSV formats) |
| `generator/` | `RequestGenerator`: Poisson arrivals; patterns by share of incoming / outgoing / interfloor trips: `up_peak` 85/5/10, `down_peak` 5/85/10, `lunch` 40/40/20, `interfloor` 10/10/80 (our assumptions) |
| `esp32/` | `protocol.py` (runs on both), `device_links.py`, `main.py`, `settings.py`, `upload.py` |
| `analysis/` | `Metrics`: per-passenger times, links `R42.2` to `R42`, p95 (nearest rank) |
| `gui/` | `Replay` (testable model: positions, doors, queues, active requests) + `ReplayViewer` (tkinter) |
| `tester/`, `experiments/` | link measurements; algorithm comparison |

## Contract gaps (to raise with the class)

1. A retried request gets an unrelated id, so its total time starts at the retry.
2. The random draw order is not defined, so "same seed, same run" cannot hold across simulators.
3. There is no passenger weight, so `max_weight_kg` is only enforceable through `load_kg`.
