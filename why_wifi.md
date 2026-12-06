# Why Wi-Fi

We connect the PC to the ESP32 over **Wi-Fi**: the board is an access point, one TCP connection,
one JSON message per line.

Instead of arguing, we followed the lecturer's advice and built a tester that runs the same
simulation over each link. All links were 100 % correct; Wi-Fi was **12× faster than BLE** per
message and the only wireless link that stays fast for large messages.

![Transport time per message](docs/images/transport_latency.png)

## Setup

| | |
|---|---|
| Board | Waveshare ESP32-C6-Zero (RISC-V 160 MHz, Wi-Fi 6 2.4 GHz, BLE 5), MicroPython 1.29.0 |
| PC | Windows 11, Python 3.13, about 0.5 m from the board |
| Links | USB-C (wired baseline), Wi-Fi (AP + TCP), BLE (Nordic UART Service, `bleak`) |
| Workload | 10 min of `lunch` traffic: 109 requests, 224 messages per run, ~153 bytes per round trip; `start` = 759 bytes |
| Runs | 3 full simulations per link + echo test (16 / 64 / 256 / 1024 bytes × 30) |

The protocol is stop-and-wait. Each reply includes the board's own processing time, so
**transport = round trip − compute**. A run counts only if its `output.csv` is identical to the run
on the PC.

## Results

| Link | Correct | Transport mean / p95 | Echo 16 B | Echo 1 KB | `start` | Connect |
|---|---|---|---|---|---|---|
| USB-C | 3/3 | **4.1 / 6.0 ms** | **5.4 ms** | 99.9 ms | 11 ms | 0.04 s |
| Wi-Fi v1 | 3/3 | 81.1 / 164.0 ms | 72.5 ms | 320.8 ms | 222–282 ms | 0.02 s* |
| **Wi-Fi v2** | **3/3** | **8.8 / 17.3 ms** | 8.0 ms | **17.7 ms** | 12–17 ms | 0.02 s* |
| BLE | 3/3 | 105.8 / 122.0 ms | 121.9 ms | 143.9 ms | 52–166 ms | 3.8 s |

\* after joining the board's network. No errors or timeouts. Raw data and conditions:
[`results/transport/`](results/transport/).

![Echo by size](docs/images/transport_echo.png)

## What we learned

- **All links are reliable.** 9/9 runs on the board matched the PC exactly, although the board
  uses single-precision floats.
- **Our code mattered more than the radio.** Wi-Fi v1 took 72 ms for 16 bytes while `ping` took
  2–6 ms. The cause was our firmware: `socket.readline()` in MicroPython reads byte by byte, and
  Nagle's algorithm delayed small replies. Chunked reads + `TCP_NODELAY` made it 9× faster (v2).
- **BLE has a ~120 ms floor** regardless of size: data moves only at connection events set by
  Windows, and every answer needs two of them. BLE can stream hundreds of messages per second, but
  our protocol waits for each answer.
- **USB is fastest for small messages but slows down for large ones** (100 ms per KB) and it is a
  cable, so it is our baseline, not a candidate.

## Decision

| | USB-C | **Wi-Fi** | BLE |
|---|---|---|---|
| Wireless | ✗ | ✓ | ✓ |
| Per message | 4 ms | **9 ms** | 106 ms |
| Per KB | 100 ms | **18 ms** | 144 ms |
| Setup | plug in | join the board's network | scan + connect 3.8 s |
| PC keeps internet | ✓ | ✗ (AP mode) | ✓ |
| Power | from USB | higher | lowest |

Wi-Fi is wireless, an order of magnitude faster than BLE, and scales with message size. Its cost is
the network step; in a real building the controller would join the building network. BLE's main
advantage, low power, does not matter for a mains-powered controller; it would fit a battery
device or a phone app better.

## Bigger than the link: computation

![Compute vs transport](docs/images/transport_breakdown.png)

The board needs ~150 ms on average to decide (median ~2 ms, max 1.5 s), about 130× the PC. Even
over Wi-Fi, 94 % of the round trip is computation, so that is what to optimize next.

## Limits

One board, one PC, one distance, one session; BLE's connection interval left to Windows; USB not
optimized like Wi-Fi v2; Wi-Fi tested only in access-point mode.

## Reproduce

```powershell
py -m esp32.upload --port COM3 --transport wifi     # or usb / ble
py -m tester run --link wifi                        # or local / usb --port COM3 / ble
py -m tester report
py -m tester plot
```

Board setup: [`esp32/README.md`](esp32/README.md).
