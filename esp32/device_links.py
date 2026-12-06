"""Device-side transports (MicroPython only). Each offers readline() -> str and write(str).

Framing is the same everywhere: one JSON message per line, terminated by "\\n".
"""
import socket
import sys
import time


class UsbLink:
    """USB-C: the board's USB serial port (the same port the REPL uses)."""

    def readline(self):
        return sys.stdin.readline()

    def write(self, line):
        sys.stdout.write(line + "\n")


class WifiLink:
    """Wi-Fi: the board is an access point and serves one TCP client at a time."""

    def __init__(self, ssid, password, port):
        import network
        self.ap = network.WLAN(network.AP_IF)
        self.ap.active(True)
        self.ap.config(essid=ssid, password=password, authmode=3)  # 3 = WPA2-PSK
        while not self.ap.active():
            time.sleep_ms(100)
        self.server = socket.socket()
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("0.0.0.0", port))
        self.server.listen(1)
        self.client, self.buf = None, b""
        print("wifi ready: %s on %s:%d" % (ssid, self.ap.ifconfig()[0], port))

    def readline(self):
        """Read in chunks and split on newlines. Version 1 used socket.readline(), which in
        MicroPython reads the stream byte by byte; it measured ~0.25 ms per byte and ~70 ms per
        small message (results/transport/wifi_v1)."""
        while b"\n" not in self.buf:
            if self.client is None:
                self.client, _ = self.server.accept()
                try:
                    self.client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # no Nagle delay
                except (AttributeError, OSError):
                    pass
                self.buf = b""
            data = self.client.recv(1024)
            if not data:                              # client disconnected: wait for the next
                self.client.close()
                self.client, self.buf = None, b""
                continue
            self.buf += data
        line, self.buf = self.buf.split(b"\n", 1)
        return line.decode()

    def write(self, line):
        data = (line + "\n").encode()
        sent = 0
        while sent < len(data):                       # a send may accept only part of the data
            sent += self.client.send(data[sent:])


_IRQ_CENTRAL_CONNECT = 1
_IRQ_CENTRAL_DISCONNECT = 2
_IRQ_GATTS_WRITE = 3
_IRQ_MTU_EXCHANGED = 21
_UART = "6E400001-B5A3-F393-E0A9-E50E24DCCA9E"      # Nordic UART Service
_RX = "6E400002-B5A3-F393-E0A9-E50E24DCCA9E"        # PC writes here
_TX = "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"        # device notifies here


class BleLink:
    """BLE: Nordic UART Service. Messages longer than one packet are split by the sender and
    rebuilt by the receiver up to the newline."""

    def __init__(self, name):
        import bluetooth
        self.name = name.encode()
        self.ble = bluetooth.BLE()
        self.ble.active(True)
        self.ble.config(mtu=247)
        self.ble.irq(self._irq)
        tx = (bluetooth.UUID(_TX), bluetooth.FLAG_READ | bluetooth.FLAG_NOTIFY)
        rx = (bluetooth.UUID(_RX), bluetooth.FLAG_WRITE | bluetooth.FLAG_WRITE_NO_RESPONSE)
        ((self.tx, self.rx),) = self.ble.gatts_register_services(((bluetooth.UUID(_UART), (tx, rx)),))
        self.ble.gatts_set_buffer(self.rx, 512, True)
        self.conn, self.mtu, self.buf, self.lines = None, 23, b"", []
        self._advertise()
        print("ble ready: advertising %s" % name)

    def _advertise(self):
        payload = bytes([2, 0x01, 0x06, len(self.name) + 1, 0x09]) + self.name   # flags + name
        self.ble.gap_advertise(100000, adv_data=payload)

    def _irq(self, event, data):
        if event == _IRQ_CENTRAL_CONNECT:
            self.conn = data[0]
        elif event == _IRQ_CENTRAL_DISCONNECT:
            self.conn, self.buf = None, b""
            self._advertise()
        elif event == _IRQ_MTU_EXCHANGED:
            self.mtu = data[1]
        elif event == _IRQ_GATTS_WRITE and data[1] == self.rx:
            self.buf += self.ble.gatts_read(self.rx)
            while b"\n" in self.buf:
                line, self.buf = self.buf.split(b"\n", 1)
                self.lines.append(line.decode())

    def readline(self):
        while not self.lines:
            time.sleep_ms(1)
        return self.lines.pop(0)

    def write(self, line):
        data = (line + "\n").encode()
        size = self.mtu - 3                            # ATT header takes 3 bytes of each packet
        for i in range(0, len(data), size):
            for _ in range(50):                        # the stack may be briefly out of buffers
                try:
                    self.ble.gatts_notify(self.conn, self.tx, data[i:i + size])
                    break
                except OSError:
                    time.sleep_ms(2)
