"""Device settings. Change TRANSPORT and re-upload this file to switch the experiment."""

TRANSPORT = "wifi"            # "wifi", "ble" or "usb"

# Wi-Fi: the ESP32 creates its own access point; the PC connects to it.
AP_SSID = "ELEVATOR-ESP32"
AP_PASSWORD = "elevator123"   # at least 8 characters
TCP_PORT = 5000               # the device's address on its own network is 192.168.4.1

# BLE: the device advertises this name and offers the Nordic UART Service.
BLE_NAME = "ELEVATOR"
