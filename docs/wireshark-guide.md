# Wireshark Analysis Guide

Open `evidence/latest/smart_grid_traffic.pcap` in Wireshark. The file is generated, so the
capture interface column may show no live interface; this is expected.

## Baseline evidence

Filter:

```wireshark
tcp.port == 502 && ip.src == 10.20.0.10
```

Confirm repeated management-to-substation reads. If Wireshark does not automatically
decode Modbus, select a TCP/502 packet and use **Analyze → Decode As → Modbus/TCP**.

For normal telemetry:

```wireshark
udp.port == 20000 && ip.src != 10.20.20.3
```

Use **Follow → UDP Stream** or inspect packet bytes to see the JSON fields.

## Attack 1: abnormal communication

```wireshark
tcp.dstport == 502 && ip.src == 10.20.20.50
```

Capture a screenshot showing source, destination, destination port, and Modbus function 3.

## Attack 2: unauthorized change

```wireshark
tcp.dstport == 502 && ip.src == 10.20.30.66
```

The Modbus request uses function 6. A precise function-code filter is:

```wireshark
modbus.func_code == 6
```

Capture the packet list and expanded Modbus details, including register/value if displayed.

## Attack 3: unusual telemetry

```wireshark
udp.port == 20000 && ip.src == 10.20.20.3 && frame contains "999.0"
```

Inspect packet bytes or follow the UDP stream. Capture the JSON showing 400 V, 999 kW,
46.2 Hz, and cycle 99.

## Useful statistics

- **Statistics → Protocol Hierarchy**: document Ethernet, IPv4, TCP, UDP, and Modbus.
- **Statistics → Conversations → IPv4**: compare approved and attack source/destination pairs.
- **File → Export Packet Dissections**: export selected packets as text for an appendix.

## Evidence checklist

Record the PCAP SHA-256 from `sha256_manifest.json`, filter text, matching packet count,
and one screenshot per scenario. Wireshark results are not claimed as verified until a
student opens the generated PCAP and records these screenshots.
