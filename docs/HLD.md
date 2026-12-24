# 2. High-Level Design

![Architecture](images/architecture.png)

## Parts

| Part | Job |
|---|---|
| **Generator** | creates passengers: `config.json` → `requests.csv` |
| **Simulator** | plays out the building over time and writes `output.csv`. It never picks elevators itself – it asks the dispatcher |
| **Dispatcher** | the algorithm: gets a passenger, answers with an elevator. Only logic, so the same code runs on the PC and on the ESP32 |
| **ESP32 code** | runs the dispatcher on the board and talks to the PC over Wi-Fi |
| **GUI** | plays an `output.csv` back as an animation |
| **Analysis** | numbers from any `output.csv`, and comparing algorithms |
| **Contract** | the class's file formats and their checks |

The GUI is separate from the simulator, so we can run hundreds of simulations without a screen and
replay any group's `output.csv`.

## How a run works

1. The simulator checks both input files and sends the building to the dispatcher.
2. When a passenger calls, the simulator asks the dispatcher and gets an elevator back.
3. Elevators move. When doors open, the simulator writes down who got in and out.
4. At the end it writes `output.csv`.

**Why messages and not files?** The dispatcher must know where the elevators are now, and that
depends on its earlier answers. Getting passengers one at a time also keeps it from seeing the
future.

## Three design choices

**Each elevator orders its own stops.** The contract's answer only names the elevator. Our
elevators order their stops with the same code the dispatcher uses, so both agree on the route.
The price: any dispatcher run in our simulator, even another group's, gets our stop order. So our
comparisons test only *which elevator* is picked. The one exception is fair insertion: its elevators
order their stops with the same penalty, so that comparison tests the route too.

**An elevator reports when its doors close.** Moving and doors take a known time, so the
dispatcher's guess can only go wrong at a stop (people get in faster or slower than average). A
report at the end of every stop corrects it right there.

**The simulator only knows an interface.**

![Dispatcher interface](images/dispatcher.png)

The simulator does not know which algorithm it uses or where it runs. The same simulation can use
the algorithm on the PC or on the ESP32, and both must give the same `output.csv`.

## Link to the ESP32

We measured USB, Wi-Fi and BLE and chose **Wi-Fi**: 12× faster than BLE per message. See
[why_wifi.md](why_wifi.md).
