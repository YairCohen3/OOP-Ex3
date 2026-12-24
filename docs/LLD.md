# 3. Low-Level Design

![Class diagram](images/classes.png)

Messages are plain dictionaries in the contract's format: `config` (SimulationConfig), `request`
(Request), `response` (Response), `state` (ElevatorState).

## The algorithm (`algorithm/`)

This code also runs on the ESP32, so it uses only basic Python (a test checks this).

### `ElevatorSpec` – one elevator's fixed data and physics

| Method | Returns | Does |
|---|---|---|
| `from_config(d: dict)` *(static)* | `ElevatorSpec` | builds it from the contract; the only place that knows the contract's key names |
| `serves(src: int, dst: int)` | `bool` | does it stop at both floors |
| `travel_time(from_floor: int, to_floor: int)` | `float` s | time from stop to stop |
| `dwell_time(n_passengers: int, boarding_total: float = None)` | `float` s | time at a stop; uses the average unless the real time is given |
| `position(from_floor, to_floor, elapsed: float)` | `float` floor | where the car is during a trip (for the GUI) |

### `Stop` – one planned stop

`Stop(floor: int, pickups: list = None, dropoffs: list = None, extra_s: float = 0, due: dict = None)`
– `due`: when each passenger getting off here should arrive (for the fairness penalty).

| Method | Returns | Does |
|---|---|---|
| `n_moving()` | `int` | how many get in or out |
| `load_change()` | `int` | in − out |
| `copy()` | `Stop` | a separate copy, for trying options |

### `ElevatorPlan` – what the algorithm expects one elevator to do

`ElevatorPlan(spec: ElevatorSpec, anchor_floor: int, anchor_time: float = 0, onboard: int = 0, stops: list = None, fairness: float = 0)`

| Method | Returns | Does |
|---|---|---|
| `start_time(now: float)` | `float` | when the plan starts; an idle car cannot leave in the past |
| `timeline(stops: list, now: float)` | `list[float]` or `None` | when the doors open at each stop; `None` if the car would be too full |
| `cost(stops: list, now: float)` | `float` or `None` | sum of (drop-off time − now) |
| `due_time(request: dict)` | `float` | when the passenger should arrive: call + 2 × direct trip + 30 s |
| `penalty(stops: list, now: float)` | `float` or `None` | sum of (seconds late)² |
| `best_insertion(request: dict)` | `(float, list[Stop])` or `None` | the cheapest way to add the passenger: the added time (+ fairness × added penalty) and the new stops. Does not change the plan |
| `commit(stops: list, now: float)` | – | take the new stops |
| `apply_state(state: dict)` | – | fix the plan from a real report |
| `queue()` | `list[int]` | stop floors, as in the contract |

The plan starts from the next moment the car stands with closed doors (the *anchor*) and adds
travel and stop times one stop after another. A car already on its way keeps that stop first. If
someone joins a stop whose doors are closing, the doors reopen and the plan adds that time. Two
routes less than 1 ms apart (`EPSILON`) count as equal, and the first one found is kept.

### Dispatchers

| Class / method | Returns | Does |
|---|---|---|
| `Dispatcher.start(config: dict)` | – | gets the building (interface) |
| `Dispatcher.on_request(request: dict)` | `dict` Response | picks an elevator (interface) |
| `Dispatcher.on_state(state: dict)` | – | gets an elevator report (interface) |
| `PlanBasedDispatcher.evaluate(plan, request)` | `(float, list[Stop])` or `None` | the cost of giving the passenger to one elevator; each subclass defines it |
| `InsertionDispatcher.evaluate` | | added total time of everyone (ours) |
| `FairInsertionDispatcher(fairness: float = 0.01)` | | the same, plus fairness × added lateness penalty |
| `NearestDispatcher.evaluate` | | when the new passenger is picked up |
| `ClosestCarDispatcher.evaluate` | | floors from the elevator's next stop to the caller |
| `RoundRobinDispatcher.evaluate` | | how far the elevator is from its turn |

`on_request` asks every elevator in config order and takes the cheapest. Another elevator wins only
if it is cheaper by more than 1 ms, so the PC and the ESP32 (less precise numbers) pick the same.

## The simulator (`simulator/`)

| Class / method | Returns | Does |
|---|---|---|
| `Simulator(config: dict, requests: list, dispatcher: Dispatcher, fairness: float = None)` | | checks the input, creates the elevators; they order their stops with `fairness` (default: the dispatcher's, else 0) |
| `Simulator.run()` | `EventLog` | runs until everyone arrives |
| `Simulator.schedule(time: float, kind: str, target, token: int = None)` | – | adds a future event |
| `Simulator.draw_boarding(spec, passenger, action: str)` | `float` s | how long one person takes to get in (`"in"`) or out (`"out"`) |
| `SimElevator(spec, fairness: float = 0)` . `assign(passenger, sim)` | – | adds a passenger and orders the stops |
| `SimElevator.handle(kind: str, sim)` | – | reacts to `ARRIVE`, `DOORS_OPEN`, `DOORS_CLOSED` |
| `SimElevator.state_report(now: float)` | `dict` ElevatorState | the report sent when doors close |
| `Passenger(request_id, time_s, src, dst)` . `total_time()` | `float` | drop-off − call |
| `EventLog.record(passenger, event: str, time_s: float, floor: int)` | – | one line of `output.csv` |
| `EventLog.write_csv(path)` | – | writes `output.csv` |
| `RemoteDispatcher(link)` | | a `Dispatcher` that forwards every call to the ESP32 |
| `Link.open()` / `send_line(line: str)` / `recv_line()` → `str` / `close()` | | one connection: `TcpLink`, `BleLink`, `SerialLink`, `LoopbackLink` |

The simulator jumps from event to event in time order; at the same moment, elevator events come
before new calls. Each person's random in/out time comes from their own random numbers, based on
the seed, their id and in/out. So it does not depend on what happened before, and every algorithm
sees the same times for the same person. Request ids must be unique. A passenger who finds the car
full calls again as `R42.2` when that car leaves.

## Output (`output.csv`)

The output has the request columns plus `elevator_id`, `event` and `floor` (class contract). Each
passenger has three lines: `ASSIGN` (the chosen elevator), `PICKUP` and `DROPOFF`. All lines of one
elevator on one floor at one time are **one stop**. The simulator also writes `<output>_stops.csv`,
**one line per stop**:

```
time_s,elevator_id,floor,picked_up,dropped_off
9.65,E1,0,R1;R2,
21.62,E1,2,,R2
```

## Other parts

| Class / function | Returns | Does |
|---|---|---|
| `validate_config`, `validate_requests`, `validate_response`, `validate_state` | – (raises `ContractError`) | contract checks, including unique ids |
| `RequestGenerator(config, seed=None)` . `generate(duration_s, rate_per_min, pattern)` | `list[dict]` | random passengers |
| `Metrics(rows)` . `summary()` | `dict` | average, slowest 5 % and slowest total time; waiting time |
| `Metrics.fairness()` | `dict` | standard deviation of the total time, longest ride, share of passengers who moved away from their floor |
| `stops_from_rows(rows)` | `list[dict]` | one entry per stop |
| `Replay(config, rows)` . `elevator_at(eid, t)` | `(position, doors_open, inside)` | what the GUI draws at time t (also `waiting_at`, `queue_at`, `active_requests`) |
| `DeviceServer.handle_line(line: str)` | `str` | the board's answer to one message |

Traffic patterns – share of trips from the lobby / to the lobby / between other floors (our
guesses): `up_peak` 85/5/10, `down_peak` 5/85/10, `lunch` 40/40/20, `interfloor` 10/10/80.

## Messages to the ESP32

One JSON line each way, with a `type` field:

| PC sends | Board answers |
|---|---|
| `start` + building | `ok` |
| `request` + Request | `response` + elevator |
| `state` + ElevatorState | `ok` |
| `echo` / `info` | for the link tester |

Every answer says how long the board spent computing it.

## Gaps in the class contract

1. A passenger who calls again gets a new id, so their real waiting time is lost.
2. It does not say how to use the seed, so two simulators with the same seed can differ.
3. There is no passenger weight, so a weight limit needs a scale in the elevator.
4. §12 says the output adds "two" columns; it adds three.
