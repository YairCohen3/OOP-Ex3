# 3. Low-Level Design

![Class diagram](images/classes.png)

Messages are plain dictionaries in exactly the contract's format.

## The algorithm (`algorithm/`)

This code also runs on the ESP32, so it uses only basic Python (a test checks this).

| Class | Job | Main methods |
|---|---|---|
| `ElevatorSpec` | fixed data of one elevator + the physics formulas | `from_config`, `serves`, `travel_time`, `dwell_time`, `position` |
| `Stop` | one planned stop: floor, who gets in, who gets out | `n_moving`, `load_change`, `copy` |
| `ElevatorPlan` | what the algorithm expects one elevator to do | `timeline`, `cost`, `best_insertion`, `commit`, `apply_state` |
| `Dispatcher` | the interface | `start`, `on_request`, `on_state` |
| `PlanBasedDispatcher` | keeps one plan per elevator, asks each for its cost, picks the cheapest | `on_request`, `evaluate` |
| `InsertionDispatcher` | cost = how much everyone's total time grows | `evaluate` |
| `NearestDispatcher` | cost = when the new passenger is picked up (baseline) | `evaluate` |

**How `ElevatorPlan` works.** It starts from the next moment the elevator will be at rest with
closed doors (the *anchor*) and walks through its stops, adding travel and stop times. This gives
the time doors open at every stop. Rules:

- An idle elevator cannot leave before now.
- An elevator already on its way to a stop keeps it. New stops go after it, but people can join it.
- If someone joins a stop whose doors are already closing, the doors reopen; the plan adds that time.
- Every report from the elevator replaces the prediction with the real time and load.

**Ties.** An elevator wins only if it is cheaper by more than 1 ms (`EPSILON`); otherwise the one
listed first wins. This keeps the PC and the ESP32 (less precise numbers) choosing the same.

## The simulator (`simulator/`)

| Class | Job |
|---|---|
| `Simulator` | jumps from event to event in time order; asks the dispatcher; draws random boarding times |
| `SimElevator` | the real elevator: idle → moving → doors opening → boarding → moving or idle |
| `Passenger` | one passenger's times |
| `EventLog` | writes `output.csv` |
| `RemoteDispatcher` | a `Dispatcher` that sends every call to the ESP32 |

Events: a request arrives; an elevator arrives; doors open (people out, then in); doors close
(report sent). At the same moment, elevator events go before requests, so decisions use the latest
state. Random times are drawn in a fixed order (exits, then boardings, by id), so the same seed
always gives the same run. A passenger who cannot board calls again as `R42.2`.

## Messages to the ESP32

One JSON line each way. A `type` field tells the board what it is:

| PC sends | Board answers |
|---|---|
| `start` + building | `ok` |
| `request` + Request | `response` + elevator |
| `state` + ElevatorState | `ok` |
| `echo` / `info` | used by the link tester |

Every answer includes how long the board took to compute it.

## Other parts

| Folder | Content |
|---|---|
| `contract/` | schema, example config, rule checks, CSV read/write |
| `generator/` | random arrivals; traffic patterns (share of trips from the lobby / to the lobby / between floors): `up_peak` 85/5/10, `down_peak` 5/85/10, `lunch` 40/40/20, `interfloor` 10/10/80 |
| `gui/` | `Replay` (where everything is at time t) + `ReplayViewer` (window) |
| `analysis/` | per-passenger times and percentiles |
| `esp32/`, `tester/` | board code; link measurements |
| `experiments/` | algorithm comparison |

## Gaps in the class contract

1. A passenger who calls again gets a new id, so their real waiting time is lost.
2. The order of random draws is not defined, so two simulators with the same seed can differ.
3. There is no passenger weight, so the weight limit needs a sensor.
