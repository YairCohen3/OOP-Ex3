"""Upload the firmware to the ESP32 with mpremote, choosing the transport, then self-test on the device.

    python -m esp32.upload --port COM5 --transport wifi
"""
import argparse
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEVICE_FILES = ["protocol.py", "device_links.py", "main.py"]
SELF_TEST = (
    "import json, protocol\n"
    "s = protocol.DeviceServer()\n"
    "cfg = json.loads(%s)\n"
    "print(s.handle_line(json.dumps({'type': 'start', 'config': cfg})))\n"
    "print(s.handle_line('{\"type\":\"request\",\"request_id\":\"R1\",\"time_s\":0,\"src\":0,\"dst\":15}'))\n"
)


LOG = []


def say(text):
    print(text)
    LOG.append(text)


def mpremote(port, *args, check=True):
    cmd = [sys.executable, "-m", "mpremote", "connect", port, *args]
    shown = [str(Path(a).relative_to(ROOT)) if a.startswith(str(ROOT)) else a for a in cmd[2:]]
    say("> " + " ".join(shown))
    return subprocess.run(cmd, check=check, capture_output=True, text=True)


def main():
    p = argparse.ArgumentParser(description="Upload the elevator firmware to the ESP32.")
    p.add_argument("--port", required=True, help="serial port, e.g. COM5")
    p.add_argument("--transport", choices=["wifi", "ble", "usb"], required=True)
    args = p.parse_args()

    settings = (ROOT / "esp32" / "settings.py").read_text(encoding="utf-8")
    settings = settings.replace('TRANSPORT = "wifi"', 'TRANSPORT = "%s"' % args.transport)
    with tempfile.TemporaryDirectory() as tmp:
        settings_file = Path(tmp) / "settings.py"
        settings_file.write_text(settings, encoding="utf-8")

        mpremote(args.port, "fs", "mkdir", ":algorithm", check=False)   # fails harmlessly if it exists
        for f in sorted((ROOT / "algorithm").glob("*.py")):
            mpremote(args.port, "fs", "cp", str(f), ":algorithm/" + f.name)
        for name in DEVICE_FILES:
            mpremote(args.port, "fs", "cp", str(ROOT / "esp32" / name), ":" + name)
        mpremote(args.port, "fs", "cp", str(settings_file), ":settings.py")

    config = (ROOT / "contract" / "example.config.json").read_text(encoding="utf-8")
    test = mpremote(args.port, "exec", SELF_TEST % repr(config.replace("\n", "")), check=False)
    say(test.stdout or test.stderr)
    ok = '"elevator_id": "E1"' in test.stdout or '"elevator_id":"E1"' in test.stdout
    say("SELF-TEST " + ("PASSED: the algorithm runs on the device" if ok else "FAILED (see output above)"))
    mpremote(args.port, "reset")
    say("Uploaded. The board restarted with TRANSPORT = %s." % args.transport)
    log_dir = ROOT / "results" / "transport"
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().isoformat(timespec="seconds")
    (log_dir / ("upload_%s.log" % args.transport)).write_text(
        "date: %s\n%s\n" % (stamp, "\n".join(LOG)), encoding="utf-8")


if __name__ == "__main__":
    main()
