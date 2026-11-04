# Wireshark Report Evidence

Source captures: `smart_grid_traffic.pcap` and `smart_grid_live.pcap`

| File | Intended evidence | Verification | Interpretation |
| --- | --- | --- | --- |
| `01-normal-modbus-activity.png` | Normal activity | Verified | Shows 16 baseline Modbus/TCP read-holding-register requests from the approved management source `10.20.0.10` to simulated meters on standard TCP port 502. |
| `02-abnormal-device-communication.png` | Abnormal communication | Verified | Frame 44 is a request from `10.20.0.20` to `10.20.10.10:5020`. Payload `03 00 00 00 02` is function 3, start address 0, quantity 2. |
| `03-unauthorized-configuration-change.png` | Unauthorized configuration change | Verified | Frame 52 contains `06 00 1e 09 92`: function 6, register 30, value 2450. |
| `04-unusual-telemetry-activation.png` | Unusual telemetry activation | Verified | Frame 82 contains `06 00 14 00 01`: function 6, register 20, value 1, enabling the controlled abnormal telemetry mode. |
| `05-abnormal-telemetry-responses.png` | Abnormal telemetry responses | Verified | The filter finds 26 server responses containing `0f a0 12 8e 27 06`, representing values 4000, 4750 and the abnormal value 9990. |

## Report Captions

1. Normal Modbus/TCP polling from the approved management source (`10.20.0.10`) to the simulated smart meters using function 3 on TCP port 502.
2. Controlled abnormal communication request reading only two registers from the simulated endpoint.
3. Controlled unauthorized configuration write changing register 30 to 2450.
4. Controlled telemetry manipulation activation by writing value 1 to register 20.
5. Repeated abnormal telemetry responses containing the outlier value 9990 during the attack window.
