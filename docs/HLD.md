# 2. High-Level Design

![Architecture](images/architecture.png)

## Components

| Component | Job |
|---|---|
| **Generator** | creates passengers: `config.json` → `requests.csv` |
| **Simulator** | runs the building over time and writes `output.csv`. It never chooses elevators – it asks the dispatcher |
| **Dispatcher** | the algorithm: gets a request, answers with an elevator. Pure logic, so the same code runs on the PC and on the ESP32 |
| **ESP32 firmware** | runs the dispatcher on the board and talks to the PC over Wi-Fi |
| **GUI** | plays back an `output.csv` as an animation |
| **Analysis** | metrics from any `output.csv` and comparison of algorithms |
| **Contract** | the class's shared formats and their checks |

The GUI is separate from the simulator, so we can run hundreds of simulations without a screen and
replay any group's `output.csv`.

## How a run works

1. The simulator checks both input files before starting, and sends the building to the dispatcher.
2. When a request's time comes, the simulator sends it to the dispatcher and gets an elevator back.
3. Elevators move. When doors open, the simulator records who got in and out.
4. At the end it writes `output.csv`.

**Why messages and not files between the simulator and the dispatcher?** To decide, the dispatcher
needs to know where the elevators are now, and that depends on its earlier answers. Also, giving it
requests one at a time keeps it from seeing the future.

## Three design decisions

**Each elevator orders its own stops.** The contract's answer only names the elevator, and the
elevator reports its own queue. Our elevators order stops with the same routine the dispatcher
uses, so both always agree on the route. The price: every dispatcher run in our simulator –
including another group's – gets our routing, so comparisons measure *which elevator* is chosen,
not how stops are ordered.

**The elevator reports its state when its doors finish closing.** Moving and doors take a known
time, so the dispatcher's prediction can only go wrong at a stop (people get in slower or faster
than average). Reporting at the end of every stop fixes it exactly then.

**The simulator talks only to an interface.**

![Dispatcher interface](images/dispatcher.png)

The simulator does not know which algorithm it uses or where it runs. The same simulation runs with
the algorithm on the PC or on the ESP32, and both must give the same `output.csv`.

## Link to the ESP32

We measured USB, Wi-Fi and BLE with the same simulation and chose **Wi-Fi**: 12× faster than BLE
per message. See [why_wifi.md](why_wifi.md).
