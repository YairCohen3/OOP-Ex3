# ESP32 – the algorithm on the board

Board: **Waveshare ESP32-C6-Zero**, MicroPython 1.29. The same `algorithm/` code as on the PC runs
on the board; `main.py` serves it over the link set in `settings.py` (**Wi-Fi** by default, see
[`why_wifi.md`](../why_wifi.md)). Commands are for Windows PowerShell, from the repository root
(use `py` if `python`/`pip` are not on the PATH).

## 1. Setup (once)

```powershell
py -m pip install -r requirements-esp32.txt
py -m mpremote connect list                      # find the port, e.g. COM3
```

Download the `ESP32_GENERIC_C6` `.bin` from <https://micropython.org/download/ESP32_GENERIC_C6/>
and flash it at address `0x0`:

```powershell
py -m esptool --chip esp32c6 --port COM3 erase_flash
py -m esptool --chip esp32c6 --port COM3 write_flash 0x0 ESP32_GENERIC_C6-<version>.bin
```

If esptool cannot connect: hold **BOOT**, press **RESET**, release **BOOT**.

## 2. Upload

```powershell
py -m esp32.upload --port COM3 --transport wifi      # or usb / ble
```

Copies `algorithm/` and the device files, sets the transport, runs a self-test on the board
(must answer `E1`) and restarts it. The log goes to `results/transport/upload_<transport>.log`.

## 3. Connect and run

| Link | Before running | Run |
|---|---|---|
| Wi-Fi | join **ELEVATOR-ESP32** (password `elevator123`); `Test-NetConnection 192.168.4.1 -Port 5000` must be `True` | `py -m tester run --link wifi` |
| USB | close any serial monitor | `py -m tester run --link usb --port COM3` |
| BLE | Bluetooth on, no pairing | `py -m tester run --link ble` |
| none | – | `py -m tester run --link local` |

Add `--note "..."` to record conditions and `--tag v2` to keep several versions of one link.
Then `py -m tester report` and `py -m tester plot`. While on the board's Wi-Fi the PC has no
internet (`git pull` first).

## Recorded in `results/transport/`

`requests.csv` (same for every link), `upload_<t>.log`, `<link>.json` (summary, device and PC
details, git commit, note), `<link>_messages.csv` (every message), `report.md`.

## Files

| File | Runs on | Role |
|---|---|---|
| `protocol.py` | board + PC | one JSON line in, one out: `start`, `request`, `state`, `echo`, `info`; adds `compute_us` |
| `device_links.py` | board | `WifiLink` (AP + TCP, chunked reads, no Nagle), `BleLink` (Nordic UART), `UsbLink` |
| `main.py`, `settings.py` | board | boot entry and configuration |
| `upload.py` | PC | upload + self-test |
| `../simulator/links.py`, `../simulator/remote_dispatcher.py` | PC | PC side of each link; `Dispatcher` over a link |
| `../tester/` | PC | the measurement and report |
