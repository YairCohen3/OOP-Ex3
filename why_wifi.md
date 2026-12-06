# Why Wi-Fi

**Decision: the PC ↔ ESP32 link uses Wi-Fi** (the ESP32 as an access point, one TCP connection,
one JSON message per line).

Following the lecturer's advice, we did not argue the choice – we built a tester that runs the
same simulation through every link and measured. All three links were **100 % correct**; Wi-Fi was
**12× faster than BLE** per message and the only wireless link that stays fast for large messages.

![Transport time per message](docs/images/transport_latency.png)

## 1. Setup

| | |
|---|---|
| Board | Waveshare ESP32-C6-Zero – RISC-V single core 160 MHz, Wi-Fi 6 (2.4 GHz), BLE 5 |
| Firmware | MicroPython 1.29.0; the same `algorithm/` code as on the PC (`esp32/`) |
| PC | Windows 11, Python 3.13, laptop ~0.5 m from the board |
| Links | **USB-C** (serial, wired baseline) · **Wi-Fi** (board = access point, TCP port 5000) · **BLE** (Nordic UART Service, `bleak` on the PC) |
| Workload | One generated `requests.csv`: 10 min of `lunch` traffic, 109 requests → 224 messages per run (1 `start`, 109 `request`, 114 `state`), ~153 bytes per round trip; the `start` message (whole building) is 759 bytes |
| Repetitions | 3 full simulations per link, plus an echo sweep (16 / 64 / 256 / 1024 bytes × 30) |
| Date | 6 Dec 2026, one session, same board and PC for every link |

**Protocol.** Stop-and-wait: the simulator sends a message and waits for the reply before
continuing (a decision is needed before the simulation can go on). Every reply carries the time the
board spent handling it (`compute_us`), so **transport = round trip − device compute**.

**Correctness criterion.** A run counts only if its `output.csv` is **identical** to the run with
the algorithm on the PC.

## 2. Results

| Link | Correct runs | Transport mean | Transport p95 | Echo 16 B | Echo 1024 B | `start` (759 B) | Connect | Errors |
|---|---|---|---|---|---|---|---|---|
| USB-C | 3/3 | **4.1 ms** | **6.0 ms** | **5.4 ms** | 99.9 ms | 11 ms | 0.04 s | 0 |
| Wi-Fi v1 | 3/3 | 81.1 ms | 164.0 ms | 72.5 ms | 320.8 ms | 222–282 ms | 0.02 s\* | 0 |
| **Wi-Fi v2** | **3/3** | **8.8 ms** | **17.3 ms** | **8.0 ms** | **17.7 ms** | **12–17 ms** | **0.02 s\*** | **0** |
| BLE | 3/3 | 105.8 ms | 122.0 ms | 121.9 ms | 143.9 ms | 52–166 ms | 3.8 s | 0 |

\* after the PC has joined the board's network. Raw data: [`results/transport/`](results/transport/)
(full table with conditions: [`report.md`](results/transport/report.md)).

![Echo round trip by size](docs/images/transport_echo.png)

## 3. What the numbers show

**All links are reliable.** 9 of 9 runs on the board reproduced the PC's `output.csv` exactly,
with no timeouts – although MicroPython on the ESP32 uses single-precision floats (verified on the
board). The `EPSILON` tie rule (LLD 3.3) is what keeps the decisions identical.

**Wi-Fi v1 → v2: the implementation mattered more than the radio.** The first Wi-Fi version
measured 72 ms for a 16-byte echo although `ping` to the board took 2–6 ms. The cause was our
firmware: MicroPython's `socket.readline()` reads one byte per call (~0.25 ms per byte), and
Nagle's algorithm delayed small replies. Reading in 1 KB chunks and setting `TCP_NODELAY` made
transport **9× faster** (81 → 8.8 ms) and large messages 18× faster. Both versions are kept in the
results; without v2 we would have wrongly concluded that Wi-Fi is slow.

**BLE has a fixed floor of ~120 ms per round trip,** almost independent of size (122 ms at 16 B,
144 ms at 1024 B). Data moves only at connection events whose interval is chosen by the central
(Windows); a request and its reply need at least two of them. BLE can carry hundreds of messages
per second when they are streamed, but our protocol must wait for each answer, so the per-message
latency is what counts. The 3.8 s to scan and connect is also a cost on every reconnection.

**USB-C is fastest for small messages but is a cable.** 4 ms per message, but it slows down for
large ones (100 ms per KB, likely the same byte-by-byte reading on `stdin`) and it ties the
controller to the PC. It serves as the wired baseline, not as a candidate for a building.

## 4. Decision

| Criterion | USB-C | **Wi-Fi** | BLE |
|---|---|---|---|
| Wireless | ✗ | ✓ | ✓ |
| Latency per message | best (4 ms) | **9 ms** | 106 ms |
| Large messages (`start`, long queues) | slow (100 ms/KB) | **fast (18 ms/KB)** | 144 ms/KB |
| Correctness | 3/3 | **3/3** | 3/3 |
| Setup | plug in | join the board's network | scan + connect (3.8 s), no pairing |
| PC keeps internet during use | ✓ | ✗ (AP mode) | ✓ |
| Power | from USB | higher | lowest |

**Wi-Fi**: wireless, an order of magnitude faster than BLE, and it scales with message size.
Its costs are the network step and, in AP mode, the PC's internet connection; in a real building
the controller would join the building network instead. BLE's main advantage – very low power –
does not matter for a mains-powered elevator controller. BLE would be the better choice for a
battery device, a phone app, or a link with no network infrastructure.

## 5. Secondary finding: the algorithm, not the link, dominates

![Compute vs transport](docs/images/transport_breakdown.png)

The board needs on average **~150 ms** to answer (median ~2 ms, p95 ~665 ms, max 1.5 s) –
about 130× the PC. When queues grow, the insertion search (O(n³) in the number of stops) becomes
expensive on a 160 MHz core. Even over Wi-Fi, 94 % of the round trip is computation. This is the
next thing to optimize (e.g. incremental timelines instead of recomputing every candidate).

## 6. Limits of this experiment

- One board, one PC, one distance (~0.5 m), one session; no interference or range test.
- BLE's connection interval was left to Windows; a shorter interval could lower BLE's floor.
- The USB link was not optimized like Wi-Fi v2; Wi-Fi was measured only in access-point mode.
- One workload (10 min `lunch`); messages are small (~153 B), which favours USB.

## 7. Reproduce

```powershell
py -m esp32.upload --port COM3 --transport wifi          # or usb / ble
py -m tester run --link wifi --note "..."                # local / usb --port COM3 / ble
py -m tester report                                      # results/transport/report.md
py -m tester plot                                        # charts in docs/images (matplotlib)
```

Step-by-step board setup: [`esp32/README.md`](esp32/README.md).
