"""PC side of the ESP32 connection (task 11): the links, and RemoteDispatcher.

Every link sends and receives one JSON message per line:

    link.open()            connect
    link.send_line(text)   send one message
    link.recv_line()       wait for one reply (raises TimeoutError)
    link.close()

Hardware libraries (pyserial, bleak) are imported only when that link is opened, so the rest of
the project and the CI do not need them.
"""
import json
import queue
import socket
import threading
import time

from algorithm.dispatcher import Dispatcher


class Link:
    name = "link"

    def open(self):
        pass

    def send_line(self, line):
        raise NotImplementedError

    def recv_line(self):
        raise NotImplementedError

    def close(self):
        pass


class LoopbackLink(Link):
    """No hardware: runs the device's message handler in this process. Used for tests and as the
    zero-transport baseline of the experiment."""
    name = "local"

    def open(self):
        from esp32.protocol import DeviceServer
        self.server, self.pending = DeviceServer(), None

    def send_line(self, line):
        self.pending = self.server.handle_line(line)

    def recv_line(self):
        reply, self.pending = self.pending, None
        return reply


class TcpLink(Link):
    """Wi-Fi: TCP client to the ESP32 access point (default 192.168.4.1:5000)."""
    name = "wifi"

    def __init__(self, host="192.168.4.1", port=5000, timeout_s=5.0):
        self.host, self.port, self.timeout_s = host, port, timeout_s

    def open(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout_s)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # send small messages at once
        self.file = self.sock.makefile("rb")

    def send_line(self, line):
        self.sock.sendall((line + "\n").encode())

    def recv_line(self):
        try:
            data = self.file.readline()
        except socket.timeout:
            raise TimeoutError("no reply from %s:%d" % (self.host, self.port))
        if not data:
            raise ConnectionError("device closed the connection")
        return data.decode().strip()

    def close(self):
        self.file.close()
        self.sock.close()


class SerialLink(Link):
    """USB-C: the board's serial port (e.g. COM5 on Windows)."""
    name = "usb"

    def __init__(self, port, timeout_s=5.0):
        self.port, self.timeout_s = port, timeout_s

    def open(self):
        import serial
        self.ser = serial.Serial()
        self.ser.port, self.ser.baudrate, self.ser.timeout = self.port, 115200, self.timeout_s
        self.ser.dtr = self.ser.rts = False   # on the ESP32-C6 these lines can reset the board
        self.ser.open()
        self.ser.reset_input_buffer()

    def send_line(self, line):
        self.ser.write((line + "\n").encode())

    def recv_line(self):
        while True:
            data = self.ser.readline()
            if not data:
                raise TimeoutError("no reply on %s" % self.port)
            text = data.decode(errors="replace").strip()
            if text.startswith("{"):          # skip boot messages and prints that are not replies
                return text

    def close(self):
        self.ser.close()


NUS_RX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"   # we write here
NUS_TX = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"   # device notifies here


class BleLink(Link):
    """BLE: Nordic UART Service via `bleak`. bleak is asynchronous, so it runs in its own thread
    and replies are handed over through a queue."""
    name = "ble"

    def __init__(self, device_name="ELEVATOR", timeout_s=5.0, write_response=False):
        self.device_name, self.timeout_s, self.write_response = device_name, timeout_s, write_response

    def open(self):
        import asyncio
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.lines, self.buf = queue.Queue(), b""
        self._run(self._connect())

    def _run(self, coro):
        import asyncio
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout=30)

    async def _connect(self):
        from bleak import BleakClient, BleakScanner
        device = await BleakScanner.find_device_by_name(self.device_name, timeout=10)
        if device is None:
            raise ConnectionError("BLE device %r not found" % self.device_name)
        self.client = BleakClient(device)
        await self.client.connect()
        self.chunk = max(20, self.client.mtu_size - 3)
        await self.client.start_notify(NUS_TX, self._on_notify)

    def _on_notify(self, _sender, data):
        self.buf += bytes(data)
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            self.lines.put(line.decode())

    def send_line(self, line):
        data = (line + "\n").encode()
        for i in range(0, len(data), self.chunk):
            self._run(self.client.write_gatt_char(NUS_RX, data[i:i + self.chunk],
                                                  response=self.write_response))

    def recv_line(self):
        try:
            return self.lines.get(timeout=self.timeout_s)
        except queue.Empty:
            raise TimeoutError("no BLE reply from %r" % self.device_name)

    def close(self):
        self._run(self.client.disconnect())
        self.loop.call_soon_threadsafe(self.loop.stop)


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
