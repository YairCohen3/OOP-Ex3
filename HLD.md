# 2. High-Level Design

## Components

| Component | Does | Does not |
|---|---|---|
| **Generator** (`generator/`) | `config.json` → realistic `requests.csv` | know anything about elevators' behaviour |
| **Simulator** (`simulator/`) | Advances time, moves elevators, opens doors, boards passengers, asks the dispatcher, writes `output.csv` | decide which elevator serves a request |
| **Algorithm** (`algorithm/`) | `Request` → `Response`; keeps a model of every elevator, corrected by `ElevatorState` | file I/O, networking, display – so the same code runs on the ESP32 |
| **ESP32 firmware** (`esp32/`) | Serves the same algorithm over Wi-Fi, BLE or USB | any allocation logic of its own |
| **GUI** (`gui/`) | Replays an `output.csv` as an animation | run simulations |
| **Analysis / experiments** (`analysis/`, `experiments/`) | Metrics from any `output.csv`; algorithm comparison | |
| **Tester** (`tester/`) | Measures each PC ↔ ESP32 link | |
| **Contract** (`contract/`) | Schema, the 8 rules of §13, CSV reading/writing | |

The GUI is separate from the simulator so that hundreds of runs can execute without a screen, and
so that it can replay any contract-compliant `output.csv`, including other groups' files.

## Data flow

```
 config.json ──► Generator ──► requests.csv
      │                             │
      └────────────► Simulator ◄────┘
                        │  ▲
              Request   │  │  Response
        ElevatorState   ▼  │
                     Dispatcher (PC or ESP32)
                        │
                   output.csv ──► GUI / Analysis
```

1. The simulator validates `config.json` and `requests.csv` before running (fail fast) and sends
   `config` to the dispatcher, so both start from the same state.
2. At each request's time: `Request` → `Response` (validated) → `ASSIGN` row.
3. Elevators move; `PICKUP` / `DROPOFF` rows are written when doors finish opening.
4. At the end the simulator writes `output.csv`.

**Files between the generator, simulator and GUI; messages between simulator and dispatcher.**
The dispatcher needs the elevators' state at each request, which exists only after the simulator
executed the previous answers, so the two must alternate. Releasing requests one at a time also
keeps the problem online: a dispatcher that saw the whole file would be solving an easier problem.

## Who orders the stops

`Response` only names the elevator (§10) and the elevator reports its own `queue` (§8). So the
dispatcher chooses the elevator and **each elevator orders its own stops**, using the same
insertion routine as the algorithm. Both sides therefore predict the same route.

## When `ElevatorState` is sent

When an elevator's **doors finish closing** at a stop. Travel and door times are deterministic,
so the model can only drift at stops (random boarding times, passenger count). A report at the end
of every stop corrects it exactly when needed. `queue: []` means idle.

## The `Dispatcher` interface

```
Simulator ──► Dispatcher: start(config) · on_request(request) · on_state(state)
                 ▲
     ┌───────────┼──────────────────┐
 Insertion    Nearest        RemoteDispatcher ──link──► ESP32 (same algorithm)
```

The simulator knows only the interface, so the same simulation runs with the algorithm on the PC
or on the board, and new algorithms or links are added without touching it. Both modes must give
an identical `output.csv`.

## ESP32 link

Board: Waveshare ESP32-C6-Zero, MicroPython 1.29. We measured USB-C, Wi-Fi and BLE with the same
simulation and chose **Wi-Fi** (board as access point, TCP, one JSON message per line): 12× faster
than BLE per message and fast for large messages too. Details: [`why_wifi.md`](../why_wifi.md).
