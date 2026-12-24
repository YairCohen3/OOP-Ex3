# 2. High-Level Design

![Architecture](images/architecture.png)

## Components

| Component | Job |
|---|---|
| Generator | creates passengers: `config.json` → `requests.csv` |
| Simulator | runs the building over time and writes `output.csv`. It does not choose elevators, it asks the dispatcher |
| Dispatcher | the algorithm: gets a passenger and answers with an elevator. Pure logic, so the same code runs on the PC and on the ESP32 |
| ESP32 code | runs the dispatcher on the board and talks to the PC over Wi-Fi |
| GUI | replays an `output.csv` as an animation |
| Analysis | metrics from any `output.csv`, and algorithm comparison |
| Contract | the class file formats and their checks |

The GUI is separate from the simulator. This lets us run hundreds of simulations without a screen,
and replay the `output.csv` of any group.

## How a run works

1. The simulator checks both input files and sends the building to the dispatcher.
2. When a passenger calls, the simulator asks the dispatcher and gets an elevator back.
3. The elevators move. When doors open, the simulator records who got in and out.
4. At the end it writes `output.csv`.

The simulator and the dispatcher talk with messages, not files. The dispatcher needs to know where
the elevators are now, and that depends on its earlier answers. Sending passengers one at a time
also makes sure it cannot see the future.

## Design decisions

**Each elevator orders its own stops.** The contract's answer only names the elevator. Our
elevators order their stops with the same code the dispatcher uses, so both agree on the route.
As a result, any dispatcher that runs in our simulator gets our stop order, and our comparisons test
only *which elevator* is chosen. The exception is Fair insertion: its elevators use the same
penalty, so that comparison tests the route too.

**An elevator reports when its doors close.** Travel and door times are known, so the dispatcher's
prediction can only go wrong at a stop, when people get in faster or slower than average. A report
at the end of every stop corrects it.

**The simulator only knows an interface.**

![Dispatcher interface](images/dispatcher.png)

The simulator does not know which algorithm it uses or where it runs. The same simulation can use
the algorithm on the PC or on the ESP32, and both must produce the same `output.csv`.

## Link to the ESP32

We measured USB, Wi-Fi and BLE, and chose Wi-Fi. It was 12 times faster than BLE per message
([why_wifi.md](why_wifi.md)).
