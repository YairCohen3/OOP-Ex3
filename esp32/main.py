"""Runs automatically when the ESP32 boots: serve the allocation algorithm over the chosen transport."""
import settings
from device_links import BleLink, UsbLink, WifiLink
from protocol import DeviceServer


def make_link():
    if settings.TRANSPORT == "wifi":
        return WifiLink(settings.AP_SSID, settings.AP_PASSWORD, settings.TCP_PORT)
    if settings.TRANSPORT == "ble":
        return BleLink(settings.BLE_NAME)
    return UsbLink()


def main():
    link = make_link()
    server = DeviceServer()
    print("READY %s" % settings.TRANSPORT)
    while True:
        line = link.readline().strip()
        if line:
            link.write(server.handle_line(line))


main()
