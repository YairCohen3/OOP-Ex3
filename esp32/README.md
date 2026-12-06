# ESP32 – running the algorithm on the board (task 11)

Board: **Waveshare ESP32-C6-Zero**, MicroPython. The same `algorithm/` code as on the PC runs on the
board; `main.py` serves it over **Wi-Fi**, **BLE** or **USB-C**, chosen in `settings.py`.
Commands below are for **Windows** (PowerShell), run from the repository root.

## 1. One-time setup

```powershell
pip install -r requirements-esp32.txt
python -m mpremote connect list          # find the board's port, e.g. COM5
```

## 2. Flash MicroPython (once)

1. Download the latest **ESP32_GENERIC_C6** `.bin` from <https://micropython.org/download/ESP32_GENERIC_C6/>.
2. Flash it (address `0x0` for the C6):

```powershell
python -m esptool --chip esp32c6 --port COM5 erase_flash
python -m esptool --chip esp32c6 --port COM5 write_flash 0x0 ESP32_GENERIC_C6-<version>.bin
```

If esptool cannot connect: hold **BOOT**, press and release **RESET**, release **BOOT**, retry.
After flashing, press **RESET** once.

## 3. Upload the firmware for one transport

```powershell
python -m esp32.upload --port COM5 --transport usb     # or wifi / ble
```

This copies `algorithm/` and the device files, sets `TRANSPORT`, runs a **self-test on the board**
(start + one request must answer `E1`) and restarts it. `SELF-TEST PASSED` = the algorithm runs on
the ESP32.

## 4. Run the experiment (one transport at a time)

| Transport | Upload with | Then | Run |
|---|---|---|---|
| baseline (no device) | – | – | `python -m tester run --link local` |
| USB-C | `--transport usb` | close any serial monitor | `python -m tester run --link usb --port COM5` |
| Wi-Fi | `--transport wifi` | connect Windows Wi-Fi to **ELEVATOR-ESP32** (password `elevator123`) | `python -m tester run --link wifi` |
| BLE | `--transport ble` | Bluetooth on (no pairing needed) | `python -m tester run --link ble` |

The board stays connected by USB for power in every test; only the data path changes.
While connected to the board's Wi-Fi the PC has no internet – reconnect afterwards.

Finally:

```powershell
python -m tester report        # writes results/transport/report.md
```

Commit and push the `results/transport/` folder.

## What is recorded (all in `results/transport/`)

| File | Content |
|---|---|
| `requests.csv` | The requests every link is tested on (generated once, reused) |
| `upload_<transport>.log` | Upload commands and the on-board self-test output |
| `<link>.json` | Summary: correctness, times, errors, **device** (MicroPython version, chip, float precision) and **environment** (date, PC, Python, git commit, `--note`) |
| `<link>_messages.csv` | Every message: type, bytes, round-trip time, device compute time |
| `report.md` | Comparison table of all links + conditions |

Add context to a run with `--note`, e.g. `python -m tester run --link ble --note "laptop 1 m from board"`.

## What the tester measures

The same generated `requests.csv` (10 min, `lunch`) is simulated 3 times through the link:

- **Correctness** – each run's `output.csv` must be identical to the local run.
- **Round-trip time** per message (mean, p50, p95, max) and the board's own **compute time**, so
  transport time = RTT − compute.
- **Messages per second** (stop-and-wait: 1000 / mean RTT).
- **Connect time** and **errors / timeouts**.
- **Echo sweep** – round trip for 16, 64, 256 and 1024-byte payloads (BLE splits long messages
  into packets).

## Files

| File | Runs on | Role |
|---|---|---|
| `protocol.py` | board and PC | Handles one JSON line: `start` / `request` / `state` / `echo`; adds `compute_us` |
| `device_links.py` | board | `WifiLink` (access point + TCP), `BleLink` (Nordic UART Service), `UsbLink` (stdin/stdout) |
| `main.py` | board | Boot entry: pick the link from `settings.py`, serve forever |
| `settings.py` | board | Transport, access-point name/password, BLE name |
| `upload.py` | PC | Copy files, set transport, self-test |
| `../simulator/links.py` | PC | The matching PC side of each link |
| `../simulator/remote_dispatcher.py` | PC | `Dispatcher` that forwards every call over a link |
| `../tester/` | PC | The experiment and the comparison report |
