| Link | Correct runs | Connect (s) | RTT mean (ms) | RTT p50 | RTT p95 | RTT max | Device compute (ms) | Transport (ms) | Messages/s | Errors |
|---|---|---|---|---|---|---|---|---|---|---|
| local | 3/3 | 0.01 | 1.12 | 0.05 | 4.77 | 12.66 | 1.107 | 0.01 | 894 | 0 |
| usb | 3/3 | 0.04 | 151.10 | 5.76 | 659.85 | 1470.59 | 147.049 | 4.05 | 7 | 0 |
| wifi_fast | 3/3 | 0.02 | 45.55 | 12.69 | 131.77 | 429.86 | 15.632 | 29.91 | 22 | 0 |
| wifi_if12 | 1/1 | 0.04 | 90.90 | 82.44 | 210.12 | 343.29 | 56.717 | 34.18 | 11 | 0 |
| wifi_up16 | 1/1 | 0.01 | 89.65 | 94.00 | 204.43 | 1120.89 | 52.191 | 37.46 | 11 | 0 |
| wifi_v1 | 3/3 | 0.02 | 230.78 | 117.46 | 717.49 | 1621.68 | 149.720 | 81.06 | 4 | 0 |
| wifi_v2 | 3/3 | 0.02 | 159.57 | 17.20 | 675.40 | 1507.18 | 150.816 | 8.76 | 6 | 0 |
| ble | 3/3 | 3.78 | 255.51 | 120.38 | 779.83 | 1614.96 | 149.698 | 105.81 | 4 | 0 |

Conditions:

| Link | Date | Device | Single-precision float | PC | Commit | Note |
|---|---|---|---|---|---|---|
| local | 2026-12-06T20:08:43 | cpython 3.13.5 (win32) | False | Windows-11-10.0.26300-SP0 | 45b41bb |  |
| usb | 2026-12-06T20:10:53 | micropython 1.29.0 (ESP32C6 module with ESP32-C6) | True | Windows-11-10.0.26300-SP0 | 45b41bb | USB-C cable |
| wifi_fast | 2026-12-08T13:50:10 | micropython 1.29.0 (ESP32C6 module with ESP32-C6) | True | Windows-11-10.0.26300-SP0 | 66c650f | fast insertion, light load |
| wifi_if12 | 2026-12-08T13:55:18 | micropython 1.29.0 (ESP32C6 module with ESP32-C6) | True | Windows-11-10.0.26300-SP0 | 66c650f | fast insertion, heavy interfloor |
| wifi_up16 | 2026-12-08T13:53:15 | micropython 1.29.0 (ESP32C6 module with ESP32-C6) | True | Windows-11-10.0.26300-SP0 | 66c650f | fast insertion, heavy up_peak |
| wifi_v1 | 2026-12-06T20:28:05 | micropython 1.29.0 (ESP32C6 module with ESP32-C6) | True | Windows-11-10.0.26300-SP0 | 45b41bb | Wi-Fi AP, laptop ~0.5 m |
| wifi_v2 | 2026-12-06T20:43:47 | micropython 1.29.0 (ESP32C6 module with ESP32-C6) | True | Windows-11-10.0.26300-SP0 | 435c7f4 | Wi-Fi AP, laptop ~0.5 m, chunked reads + TCP_NODELAY |
| ble | 2026-12-06T20:50:50 | micropython 1.29.0 (ESP32C6 module with ESP32-C6) | True | Windows-11-10.0.26300-SP0 | 435c7f4 | BLE NUS, laptop ~0.5 m |

Echo round trip by payload size (mean ms):

| Link | 16 B | 64 B | 256 B | 1024 B |
|---|---|---|---|---|
| local | 0.01 | 0.01 | 0.01 | 0.01 |
| usb | 5.38 | 9.43 | 26.54 | 99.90 |
| wifi_fast | 12.91 | 6.48 | 8.27 | 26.40 |
| wifi_if12 | 5.78 | 6.24 | 8.60 | 21.42 |
| wifi_up16 | 6.21 | 6.15 | 16.45 | 54.38 |
| wifi_v1 | 72.47 | 74.64 | 121.15 | 320.76 |
| wifi_v2 | 7.99 | 7.48 | 8.79 | 17.72 |
| ble | 121.94 | 123.98 | 121.96 | 143.90 |
