"""A Dispatcher whose algorithm runs on the device, reached through a Link (task 11)."""
import json
import time

from algorithm.dispatcher import Dispatcher


class RemoteDispatcher(Dispatcher):
    """Sends every call over the link and waits for the reply (stop-and-wait).

    `exchanges` records each round trip for the transport experiment:
    type, bytes sent/received, round-trip time and the device's own compute time.
    """

    def __init__(self, link):
        self.link = link
        self.exchanges = []

    def call(self, kind, body):
        msg = {"type": kind}
        msg.update(body)
        line = json.dumps(msg, separators=(",", ":"))
        t0 = time.perf_counter()
        self.link.send_line(line)
        reply_line = self.link.recv_line()
        rtt_ms = (time.perf_counter() - t0) * 1000
        reply = json.loads(reply_line)
        if reply["type"] == "error":
            raise RuntimeError("device error: %s" % reply["message"])
        self.exchanges.append({"type": kind, "bytes_out": len(line) + 1, "bytes_in": len(reply_line) + 1,
                               "rtt_ms": rtt_ms, "compute_ms": reply["compute_us"] / 1000})
        return reply

    def start(self, config):
        self.call("start", {"config": config})

    def on_request(self, request):
        reply = self.call("request", request)
        return {"request_id": reply["request_id"], "elevator_id": reply["elevator_id"]}

    def on_state(self, state):
        self.call("state", state)
