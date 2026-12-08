# Why Wi-Fi

The PC talks to the ESP32 over **Wi-Fi**: the board creates its own network, and the PC sends one
JSON message per line over TCP.

Following the lecturer's advice, we did not guess – we built a tester that runs the same simulation
over USB, Wi-Fi and BLE and measured. All three were 100 % correct. **Wi-Fi was 12× faster than BLE**
and stays fast for long messages.

![Transport time per message](images/transport_latency.png)

## Setup

| | |
|---|---|
| Board | Waveshare ESP32-C6-Zero, MicroPython 1.29 |
| PC | Windows 11 laptop, about 0.5 m from the board |
| Work | the same 109 passengers, simulated 3 times per link (224 messages per run, ~150 bytes each) |
| Extra test | "echo" messages of 16, 64, 256 and 1024 bytes, 30 of each |

Each answer from the board includes how long it spent computing, so we can separate computing time
from transmission time. A run counts as correct only if its `output.csv` is identical to the run on
the PC.

## Results

| Link | Correct runs | Transmission per message (avg / slowest 5 %) | 16-byte echo | 1 KB echo | Connect |
|---|---|---|---|---|---|
| USB cable | 3/3 | **4.1 / 6.0 ms** | **5.4 ms** | 99.9 ms | instant |
| Wi-Fi, first version | 3/3 | 81.1 / 164.0 ms | 72.5 ms | 320.8 ms | instant* |
| **Wi-Fi, final** | **3/3** | **8.8 / 17.3 ms** | 8.0 ms | **17.7 ms** | instant* |
| BLE | 3/3 | 105.8 / 122.0 ms | 121.9 ms | 143.9 ms | 3.8 s |

\* after joining the board's network. No errors. Raw data: [results/transport](../results/transport/).

![Echo by size](images/transport_echo.png)

## What we learned

- **All links are reliable.** The board made exactly the same decisions as the PC in 9/9 runs.
- **Our code mattered more than the radio.** The first Wi-Fi version was slow (72 ms) although a
  `ping` took 2–6 ms. Our board code read the network one byte at a time, and small replies were
  held back by TCP (Nagle's algorithm). Reading in blocks and turning that off made it 9× faster.
- **BLE always needs about 120 ms**, whatever the size. BLE devices only exchange data at fixed
  time slots chosen by Windows, and every answer needs two of them.
- **USB is fastest for short messages** but slow for long ones, and it is a cable – our reference,
  not an option for a real building.

## Decision

| | USB | **Wi-Fi** | BLE |
|---|---|---|---|
| Wireless | no | **yes** | yes |
| Per message | 4 ms | **9 ms** | 106 ms |
| Per 1 KB | 100 ms | **18 ms** | 144 ms |
| To connect | plug in | join the board's network | search + connect (3.8 s) |
| PC keeps its internet | yes | no (in our setup) | yes |
| Power use | – | higher | lowest |

Wi-Fi is wireless and about ten times faster than BLE. Its downside is joining a network; in a real
building the controller would use the building's network. BLE's advantage, low power, does not
matter for an elevator controller that is always plugged in.

## The real bottleneck – and how we fixed it

![Compute vs transmission](images/transport_breakdown.png)

In these runs the board needed about 150 ms on average to decide (up to 1.5 s) – far more than any
link. We then made the algorithm's search faster (same decisions, 9–37× less work) and measured
again on the board over Wi-Fi:

| Traffic | Board time per request (mean / max) | Same as PC |
|---|---|---|
| `lunch` 10/min, 10 min | 30 / 85 ms (was 307 / 1502 ms) | 3/3 |
| `up_peak` 16/min, 30 min | 84 / 173 ms | 1/1 |
| `interfloor` 12/min, 30 min | 106 / 227 ms | 1/1 |

The Wi-Fi time in that later session was typically 7–13 ms, like before, but a few messages were
slow (up to 1 s), so the link's worst case varies between sessions.

## Limits

One board, one laptop, one distance, one session. BLE timing was left to Windows. USB was not tuned
like Wi-Fi.

## Reproduce

See [esp32-setup.md](esp32-setup.md), then:

```powershell
py -m tester run --link wifi      # or usb --port COM3 / ble / local
py -m tester report
py -m tester plot
```
