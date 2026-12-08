# 3. Low-Level Design

![Class diagram](images/classes.png)

Messages are plain dictionaries in exactly the contract's format: `config` (SimulationConfig),
`request` (Request), `response` (Response), `state` (ElevatorState).

## The algorithm (`algorithm/`)

This code also runs on the ESP32, so it uses only basic Python (a test checks this).

### `ElevatorSpec` – fixed data of one elevator and the physics

| Method | Returns | Does |
|---|---|---|
| `from_config(d: dict)` *(static)* | `ElevatorSpec` | builds it from a contract `Elevator`; the only place that knows the contract's key names |
| `serves(src: int, dst: int)` | `bool` | stops at both floors |
| `travel_time(from_floor: int, to_floor: int)` | `float` s | rest-to-rest travel time |
| `dwell_time(n_passengers: int, boarding_total: float = None)` | `float` s | doors + boarding; uses the mean unless the real total is given |
| `position(from_floor, to_floor, elapsed: float)` | `float` floor | where the car is during a trip (GUI) |

### `Stop` – one planned stop

`Stop(floor: int, pickups: list = None, dropoffs: list = None, extra_s: float = 0)`

| Method | Returns | Does |
|---|---|---|
| `n_moving()` | `int` | people getting in or out (sets the stop time) |
| `load_change()` | `int` | in − out |
| `copy()` | `Stop` | independent copy for trying options |

### `ElevatorPlan` – what the algorithm expects one elevator to do

`ElevatorPlan(spec: ElevatorSpec, anchor_floor: int, anchor_time: float = 0, onboard: int = 0, stops: list = None)`

| Method | Returns | Does |
|---|---|---|
| `start_time(now: float)` | `float` | when the plan starts; an idle car cannot leave before `now` |
| `timeline(stops: list, now: float)` | `list[float]` or `None` | time the doors open at each stop; `None` if the car would be overfull |
| `cost(stops: list, now: float)` | `float` or `None` | sum of (drop-off time − now) – small numbers, so float32 on the ESP32 stays accurate |
| `best_insertion(request: dict)` | `(float, list[Stop])` or `None` | cheapest way to add the request: added total time and the new stops; does not change the plan. Computes the schedule once and each option from its "shift" (see allocation method), O(n²) |
| `commit(stops: list, now: float)` | – | adopt the new stops |
| `apply_state(state: dict)` | – | correct the plan from a real report |
| `queue()` | `list[int]` | stop floors, as in the contract |

How it works: it starts from the next moment the car is at rest with closed doors and adds travel
and stop times stop by stop. A car already heading to a stop keeps it first; if someone joins a stop
whose doors are closing, the plan adds the time to reopen them. Two routes whose costs differ by
less than `EPSILON` (1 ms) are a tie and the first one found is kept.

### Dispatchers

| Class / method | Returns | Does |
|---|---|---|
| `Dispatcher.start(config: dict)` | – | receive the building (interface) |
| `Dispatcher.on_request(request: dict)` | `dict` Response | choose an elevator (interface) |
| `Dispatcher.on_state(state: dict)` | – | receive an elevator report (interface) |
| `PlanBasedDispatcher.evaluate(plan, request)` | `(float, list[Stop])` or `None` | cost of adding the request to one elevator; subclasses define it |
| `InsertionDispatcher.evaluate` | | cost = added total time of everyone |
| `NearestDispatcher.evaluate` | | cost = pickup time of the new passenger (baseline) |
| `ClosestCarDispatcher.evaluate` | | cost = floors from the elevator's next stop to the caller (classic baseline) |
| `RoundRobinDispatcher.evaluate` | | cost = how far the elevator is from its turn (classic baseline) |

`PlanBasedDispatcher.on_request` asks every elevator in config order, picks the lowest cost and
commits it. An elevator wins only if cheaper by more than 1 ms (`EPSILON`), so the PC and the ESP32
(less precise numbers) choose the same.

## The simulator (`simulator/`)

| Class / method | Returns | Does |
|---|---|---|
| `Simulator(config: dict, requests: list, dispatcher: Dispatcher)` | | checks the input, creates the elevators |
| `Simulator.run()` | `EventLog` | runs until every passenger arrives |
| `Simulator.schedule(time: float, kind: str, target, token: int = None)` | – | add a future event |
| `Simulator.draw_boarding(spec, passenger, action: str)` | `float` s | boarding (`"in"`) or exit (`"out"`) time of one passenger |
| `SimElevator(spec)` . `assign(passenger, sim)` | – | add a passenger and order the stops |
| `SimElevator.handle(kind: str, sim)` | – | react to `ARRIVE`, `DOORS_OPEN`, `DOORS_CLOSED` |
| `SimElevator.state_report(now: float)` | `dict` ElevatorState | the report sent when doors close |
| `Passenger(request_id, time_s, src, dst)` . `total_time()` | `float` | drop-off − call |
| `EventLog.record(passenger, event: str, time_s: float, floor: int)` | – | one `output.csv` line |
| `EventLog.write_csv(path)` | – | write `output.csv` |
| `RemoteDispatcher(link)` | | a `Dispatcher` that sends every call to the ESP32 |
| `Link.open()` / `send_line(line: str)` / `recv_line()` → `str` / `close()` | | one connection: `TcpLink`, `BleLink`, `SerialLink`, `LoopbackLink` |

The simulator jumps from event to event in time order; at the same moment elevator events go before
requests. Each passenger's random boarding and exit times come from their own random stream,
seeded by `(seed, request id, in/out)`: they do not depend on the order of events, so every
algorithm sees the same random draw for the same passenger. The input is checked first, including
unique request ids. A passenger who finds the car full calls again as `R42.2` when that car leaves.

## Output (`output.csv`)

The output has the same columns as the request list plus `elevator_id`, `event` and `floor`
(class contract). Each passenger has three lines: `ASSIGN` (the allocation), `PICKUP` and `DROPOFF`.
All lines of one elevator on one floor form **one stop**. The simulator also writes
`<output>_stops.csv` with **one line per stop** (`analysis/stops.py`):

```
time_s,elevator_id,floor,picked_up,dropped_off
9.65,E1,0,R1;R2,
21.62,E1,2,,R2
```

## Other parts

| Class / function | Returns | Does |
|---|---|---|
| `validate_config(config)`, `validate_requests(config, requests)`, `validate_response(config, request, response)`, `validate_state(state)` | – (raises `ContractError`) | schema + class rules (incl. unique ids) |
| `RequestGenerator(config, seed=None)` . `generate(duration_s, rate_per_min, pattern)` | `list[dict]` | random passengers: `up_peak`, `down_peak`, `lunch`, `interfloor` |
| `Metrics(rows)` . `summary()` | `dict` | mean / p95 / max total time, waiting time |
| `stops_from_rows(rows)` | `list[dict]` | one entry per stop |
| `Replay(config, rows)` . `elevator_at(eid, t)` | `(position, doors_open, inside)` | GUI state at time t (also `waiting_at`, `queue_at`, `active_requests`) |
| `DeviceServer.handle_line(line: str)` | `str` | the board's answer to one message |

Traffic patterns – share of trips from the lobby / to the lobby / between floors (our assumptions):
`up_peak` 85/5/10, `down_peak` 5/85/10, `lunch` 40/40/20, `interfloor` 10/10/80.

## Messages to the ESP32

One JSON line each way, with a `type` field:

| PC sends | Board answers |
|---|---|
| `start` + building | `ok` |
| `request` + Request | `response` + elevator |
| `state` + ElevatorState | `ok` |
| `echo` / `info` | used by the link tester |

Every answer includes how long the board took to compute it.

## Gaps in the class contract

1. A passenger who calls again gets a new id, so their real waiting time is lost.
2. How to use the seed is not defined, so two simulators with the same seed can differ. (Ours:
   one random stream per passenger.)
3. There is no passenger weight, so the weight limit needs a sensor.
4. §12 says the output adds "two" columns; it adds three (`elevator_id`, `event`, `floor`).
