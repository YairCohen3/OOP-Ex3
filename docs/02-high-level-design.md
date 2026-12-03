# 2. High-Level Design

This document describes the main software components of the system, what each one is responsible
for, and how they communicate. Class-level details are in the low-level design (task 4).

## 2.1 Components

| # | Component | Responsible for | **Not** responsible for |
|---|---|---|---|
| 1 | **Request Generator** (`generator/`) | Reads `config.json` and produces a realistic list of passengers in `requests.csv` | Anything about elevators' behaviour or allocation |
| 2 | **Simulator** (`simulator/`) | Advances time, moves elevators according to the motion model, opens/closes doors, boards and drops off passengers, forwards each request to the dispatcher, executes its answer, writes `output.csv`. Each elevator orders its own stops (contract §8, §10) | **Deciding** which elevator serves a request |
| 3 | **Allocation algorithm** (`algorithm/`) | Given a `Request`, returns a `Response` (which elevator). Keeps an internal model of every elevator and corrects it from `ElevatorState` reports | File I/O, networking, display. It only computes, so the same code runs on the PC and on the ESP32 |
| 4 | **ESP32 firmware** (`esp32/`) | A thin wrapper: receives messages over the network, passes them to the *same* algorithm code, sends back the answer | Any allocation logic of its own |
| 5 | **GUI** (`gui/`) | Replays an `output.csv` as an animation | Running a simulation. It only plays back a finished run |
| 6 | **Analysis** (`analysis/`) | Computes metrics from `output.csv` (mean/max total time, waiting time, 95th percentile) and compares algorithms | |
| – | **Contract module** (`contract/`) | Shared by all components: schema and validation of the 8 rules of contract §13 | |

**GUI separate from the simulator:** simulations run headless at full speed, the GUI can replay any
contract-compliant `output.csv` (including other groups'), and a run can be scrubbed back and forth.

## 2.2 Data flow

```
   config.json
       │
       ├──────────────┐
       ▼              │
 ┌───────────┐        │
 │ Generator │        │
 └─────┬─────┘        │
       │ requests.csv │
       ▼              ▼
 ┌─────────────────────────┐   Request ──►    ┌────────────┐
 │        Simulator        │                  │ Dispatcher │
 │                         │  ◄── Response    │ (algorithm)│
 │                         │                  │            │
 │                         │  ElevatorState ► │            │
 └────────────┬────────────┘                  └────────────┘
              │ output.csv
       ┌──────┴──────┐
       ▼             ▼
   ┌───────┐   ┌──────────┐
   │  GUI  │   │ Analysis │
   └───────┘   └──────────┘
```

1. **Prepare** – the generator writes `requests.csv` from `config.json`.
2. **Initialize** – the simulator validates both files (*fail fast*) and passes `config` to the
   dispatcher, so both start from the same state (every elevator at `initial_floor`, doors closed).
3. **Run** – at each request's time: `Request` → dispatcher → `Response` (validated, `ASSIGN` row).
   Elevators move along their queues; `PICKUP` / `DROPOFF` rows are written when doors finish
   opening; `ElevatorState` is sent as defined in 2.3.
4. **Finish** – the simulator writes `output.csv`; the GUI replays it and the analysis computes metrics.

**Files vs. messages.** File-based components run independently. The simulator and dispatcher must
exchange messages turn by turn because:

1. **Circular dependency** – answering request *k* requires the elevators' state at *t_k*, which
   exists only after the simulator has executed the previous answers.
2. **Keeping the problem online** – the simulator releases each request only at its time. A
   dispatcher that saw the whole file in advance would solve the easier offline problem, and its
   results would not be comparable.

## 2.3 When `ElevatorState` is sent

The simulator sends an `ElevatorState` for an elevator **at the moment its doors finish closing at
each stop**, i.e. when it is ready to move. No report is sent at `t = 0`: the initial state is known
from `initial_floor`.

**Why this is sufficient.** Travel and door times are deterministic, so the dispatcher's model can
drift only at stops: random boarding/exit times (it plans with the mean) and a passenger count that
differs from the plan. A report at the end of every stop corrects the model exactly when a deviation
appears; until the next stop the model is exact. `queue: []` means the elevator is idle.
(A real device may also report on every floor passed, to catch faults while moving.)

## 2.4 Two operating modes: the `Dispatcher` interface

The simulator talks only to a `Dispatcher` interface with three operations that mirror the
contract's messages:

| Operation | Receives | Returns |
|---|---|---|
| `start(config)` | `SimulationConfig` | – |
| `on_request(request)` | `Request` | `Response` |
| `on_state(state)` | `ElevatorState` | – |

```
                     ┌──────────────────┐
  Simulator ───────► │    Dispatcher    │  ◄── the only thing the simulator knows
                     │   (interface)    │
                     └────────┬─────────┘
                ┌─────────────┴─────────────┐
                ▼                           ▼
     ┌────────────────────┐      ┌────────────────────┐
     │ InsertionDispatcher│      │  RemoteDispatcher  │
     │ NearestDispatcher  │      │ sends JSON over the│
     │ (run on the PC)    │      │ network, waits for │
     └────────────────────┘      │ the reply          │
                                 └─────────┬──────────┘
                                           ▼
                                    ┌──────────────┐
                                    │ ESP32: same  │
                                    │ algorithm    │
                                    └──────────────┘
```

The algorithms implement `Dispatcher` themselves, so local mode needs no adapter class.

The mode is a command-line option (`--dispatcher local` / `--dispatcher esp32`); the simulator code
never changes (*program to an interface, not an implementation*). This gives:

- **Verification** – both modes must produce an identical `output.csv` for the same input.
- **Extensibility** – another transport (e.g. BLE) is just another `Dispatcher` implementation.
- **Comparing algorithms** (*Strategy pattern*) – e.g. `--algorithm smart` vs. a `nearest` baseline,
  on the same requests and seed.

## 2.5 Communication with the ESP32

**Hardware:** Waveshare ESP32-C6-Zero (ESP32-C6, single-core RISC-V up to 160 MHz, 512 KB SRAM,
Wi-Fi 6 at 2.4 GHz only, Bluetooth 5 LE), running MicroPython (`ESP32_GENERIC_C6` firmware).

**Planned transport: Wi-Fi.**

| | Wi-Fi | BLE |
|---|---|---|
| PC side | Standard TCP/HTTP, easy to debug | Adapter + OS-dependent library |
| Message size | No practical limit | ~20-byte packets; JSON must be fragmented |
| Power | Higher | Very low (irrelevant: the board is USB/mains powered) |

**Network caveat:** university networks (eduroam) may block the board; use a 2.4 GHz phone hotspot
or run the ESP32 as an access point.

**Decision deferred to task 11.** The message *content* is fixed by the contract and the transport is
hidden behind `Dispatcher`, so transport details are decided with the board in hand.
