# Protocol Stack

| Layer | Normal use | Security evidence |
|---|---|---|
| Application | Modbus/TCP function 3 for substation register reads | Function 6 identifies the controlled configuration write |
| Application | Compact JSON meter telemetry | Meter ID, voltage, demand, frequency, and cycle are human-readable |
| Transport | TCP destination port 502 | Source-to-destination policy and Modbus function codes |
| Transport | UDP destination port 20000 | One telemetry report per datagram, easy to filter and export |
| Network | IPv4 private lab range `10.20.0.0/16` | Zone and role inferred from source/destination address |
| Link/capture | Synthetic Ethernet in classic PCAP | Wireshark-compatible packet timestamps and frames |
| SOC event | JSON Lines | Stable fields for Splunk, Wazuh, tests, and ground truth |

## Modbus/TCP representation

The PCAP uses a valid seven-byte Modbus Application Protocol header followed by the PDU.
Normal requests use function code 3 (`Read Holding Registers`). The unauthorized change
uses function code 6 (`Write Single Register`). This is intentionally a minimum protocol
representation for analysis, not a full PLC or physical-process emulator.

## Telemetry representation

Meters send JSON over UDP to make the simulated measurement stream inspectable without a
proprietary utility protocol decoder. This choice models the data semantics required by
the assignment while clearly identifying the protocol as `SG-Telemetry/JSON`, not as a
claim of IEC 61850, DNP3, or production AMI compatibility.

## Authentication and management logs

Authentication and configuration evidence is generated in `events.jsonl`. The controlled
configuration attack includes a failed login and an unapproved register write from the
same source address, allowing temporal correlation in a SIEM.
