# Why Wi-Fi

The PC talks to the ESP32 over Wi-Fi. The board creates its own network, and the PC sends one JSON
message per line over TCP.

We did not guess which link is best. We built a tester that runs the same simulation over USB,
Wi-Fi and BLE, and measured all three. All three were 100 % correct. Wi-Fi was 12 times faster than
BLE, and stayed fast for long messages.

![Transport time per message](images/transport_latency.png)

## Setup

| | |
|---|---|
| Board | Waveshare ESP32-C6-Zero, MicroPython 1.29 |
| PC | Windows 11 laptop, about 0.5 m away |
| Workload | the same 109 passengers, 3 runs per link (224 messages per run, about 150 bytes each) |
| Echo test | messages of 16, 64, 256 and 1024 bytes, 30 of each |

Each answer from the board includes how long it spent computing, so we can separate computing
time from sending time. A run counts as correct only if its `output.csv` is identical to the PC run.

## Results

| Link | Correct runs | Sending time per message (average / slowest 5 %) | 16-byte echo | 1 KB echo | Connect |
|---|---|---|---|---|---|
| USB cable | 3/3 | **4.1 / 6.0 ms** | **5.4 ms** | 99.9 ms | instant |
| Wi-Fi, first version | 3/3 | 81.1 / 164.0 ms | 72.5 ms | 320.8 ms | instant* |
| **Wi-Fi, final** | **3/3** | **8.8 / 17.3 ms** | 8.0 ms | **17.7 ms** | instant* |
| BLE | 3/3 | 105.8 / 122.0 ms | 121.9 ms | 143.9 ms | 3.8 s |

\* after joining the board's network. No errors. Raw data: [results/transport](../results/transport/).

![Echo by size](images/transport_echo.png)

## What we learned

- **All three links are reliable.** The board made the same choices as the PC in every run.
- **Our code mattered more than the radio.** The first Wi-Fi version took 72 ms, while a `ping`
  took only 2-6 ms. The board read the network one byte at a time, and TCP held back small replies
  (Nagle's algorithm). Reading in blocks and turning that off made it 9 times faster.
- **BLE always takes about 120 ms,** whatever the message size. BLE sends data only at fixed time
  slots set by Windows, and every answer needs two of them.
- **USB is fastest for short messages,** but slow for long ones. It is also a cable, so it is good
  for comparison but not for a real building.

## Decision

| | USB | **Wi-Fi** | BLE |
|---|---|---|---|
| Wireless | no | **yes** | yes |
| Per message | 4 ms | **9 ms** | 106 ms |
| Per 1 KB | 100 ms | **18 ms** | 144 ms |
| To connect | plug in | join the board's network | search and connect (3.8 s) |
| PC keeps its internet | yes | no (in our setup) | yes |
| Power use | - | higher | lowest |

Wi-Fi is wireless and about ten times faster than BLE. Its downside is joining a network, but in a
real building the controller would use the building's network. BLE uses less power, but an
elevator controller is always plugged in.

## The real bottleneck

![Compute vs transmission](images/transport_breakdown.png)

In these runs the board spent about 150 ms on average deciding (up to 1.5 s), much more than any
link. So we made the search faster (same choices, 9-37 times less work) and measured again over
Wi-Fi:

| Traffic | Board time per call (average / max) | Same as PC |
|---|---|---|
| `lunch` 10/min, 10 min | 30 / 85 ms (was 307 / 1502 ms) | 3/3 |
| `up_peak` 16/min, 30 min | 84 / 173 ms | 1/1 |
| `interfloor` 12/min, 30 min | 106 / 227 ms | 1/1 |

In that session Wi-Fi usually took 7-13 ms, as before, but a few messages were slow (up to 1 s). So
the link's worst case changes from session to session.

## Limits

We tested one board, one laptop and one distance. BLE timing was left to Windows, and we did not
tune USB the way we tuned Wi-Fi.

## Reproduce

Follow [esp32-setup.md](esp32-setup.md), then:

```powershell
py -m esp32.tester run --link wifi      # or: usb --port COM3 / ble / local
py -m esp32.tester report
py -m esp32.tester plot
```
