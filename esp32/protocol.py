"""Message handling on the device. Runs on MicroPython (ESP32) and on CPython (PC tests).

One message per line, JSON, wrapped in an envelope with a "type" field (see docs/03-low-level-design.md):
  start   {"type":"start","config":{...}}  -> {"type":"ok"}
  request {"type":"request", ...Request}   -> {"type":"response", ...Response}
  state   {"type":"state", ...ElevatorState} -> {"type":"ok"}
  echo    {"type":"echo","pad":"..."}      -> {"type":"echo","pad":"..."}   (transport test only)
  info    {"type":"info"}                  -> {"type":"info", platform details}  (experiment log)
Every reply carries "compute_us": time spent handling the message on the device, so the tester can
separate computation from transmission.
"""
import json

try:                                    # MicroPython
    from time import ticks_us, ticks_diff
except ImportError:                     # CPython
    from time import perf_counter_ns

    def ticks_us():
        return perf_counter_ns() // 1000

    def ticks_diff(a, b):
        return a - b

from algorithm.dispatcher import InsertionDispatcher


def device_info():
    """Where the algorithm is running: implementation, version, machine, float precision."""
    import sys
    impl = sys.implementation
    return {"type": "info", "implementation": impl.name,
            "version": ".".join(str(v) for v in impl.version[:3]),
            "machine": getattr(impl, "_machine", sys.platform),
            "single_precision_float": 16777217.0 == 16777216.0}


class DeviceServer:
    def __init__(self, dispatcher_class=InsertionDispatcher):
        self.dispatcher_class = dispatcher_class
        self.dispatcher = None

    def handle_line(self, line):
        """Handle one received line and return the reply line (without the newline)."""
        t0 = ticks_us()
        try:
            msg = json.loads(line)
            kind = msg.pop("type")         # strip the envelope: the rest is the contract object
            if kind == "start":
                self.dispatcher = self.dispatcher_class()
                self.dispatcher.start(msg["config"])
                reply = {"type": "ok"}
            elif kind == "request":
                reply = {"type": "response"}
                reply.update(self.dispatcher.on_request(msg))
            elif kind == "state":
                self.dispatcher.on_state(msg)
                reply = {"type": "ok"}
            elif kind == "echo":
                reply = {"type": "echo", "pad": msg.get("pad", "")}
            elif kind == "info":
                reply = device_info()
            else:
                reply = {"type": "error", "message": "unknown type %s" % kind}
        except Exception as e:             # never crash the device on a bad message
            reply = {"type": "error", "message": "%s: %s" % (type(e).__name__, e)}
        reply["compute_us"] = ticks_diff(ticks_us(), t0)
        return json.dumps(reply)
