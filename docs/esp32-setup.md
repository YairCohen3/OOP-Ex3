# ESP32 Setup

The board (Waveshare ESP32-C6-Zero) runs the same `algorithm/` code as the PC, using MicroPython.
By default it talks to the PC over Wi-Fi ([why_wifi.md](why_wifi.md)).

Commands are for Windows PowerShell, run from the project folder. Use `py` if `python` or `pip` is
not found.

## 1. Install the tools

```powershell
py -m pip install -r requirements-esp32.txt
py -m mpremote connect list          # shows the board's port, e.g. COM3
```

## 2. Put MicroPython on the board (once)

Download the `ESP32_GENERIC_C6` file (`.bin`) from <https://micropython.org/download/ESP32_GENERIC_C6/>, then:

```powershell
py -m esptool --chip esp32c6 --port COM3 erase_flash
py -m esptool --chip esp32c6 --port COM3 write_flash 0x0 <file>.bin
```

If it cannot connect: hold **BOOT**, press **RESET**, let go of **BOOT**, and try again.

## 3. Copy our code to the board

```powershell
py -m esp32.upload --port COM3 --transport wifi      # or usb / ble
```

This copies the files, sets the link and runs a quick test on the board. It must print
`SELF-TEST PASSED`.

## 4. Connect and run

| Link | First | Then |
|---|---|---|
| Wi-Fi | join the network **ELEVATOR-ESP32** (password `elevator123`) | `py -m tester run --link wifi` |
| USB | close other programs that use the port | `py -m tester run --link usb --port COM3` |
| BLE | turn Bluetooth on (no pairing) | `py -m tester run --link ble` |

To check Wi-Fi: `Test-NetConnection 192.168.4.1 -Port 5000` must say `True`. While on the board's
network the PC has no internet.

Options: `--note "..."` saves a comment with the results; `--tag v2` keeps several versions of one
link; `--pattern up_peak --rate 16 --duration 1800` sets the traffic (default: `lunch`, 10 calls a
minute, 10 minutes). Then `py -m tester report` makes a table and `py -m tester plot` makes charts.

## Files

| File | Runs on | Job |
|---|---|---|
| `esp32/protocol.py` | board and PC | reads one message and answers it |
| `esp32/device_links.py` | board | Wi-Fi, BLE and USB connections |
| `esp32/main.py`, `esp32/settings.py` | board | starts at power-on; settings |
| `esp32/upload.py` | PC | copies the code and tests it |
| `simulator/links.py`, `simulator/remote_dispatcher.py` | PC | the PC side of each connection |
| `tester/` | PC | measurements |

All measurements are saved in `results/transport/`: the passengers used, each message's times, the
board and PC details, and the git version.
