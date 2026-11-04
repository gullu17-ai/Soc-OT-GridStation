# Live OT Lab Guide

This optional mode complements the default offline simulation. It creates real packets
only inside an isolated virtual lab and must never be connected to a production utility
network.

## Virtual machine roles

| System | Suggested address | Purpose |
|---|---:|---|
| Ubuntu OT VM | `10.20.10.10/16` | Modbus process simulation and FUXA HMI |
| Kali SOC VM | `10.20.0.20/16` | Dashboard, Wireshark, controlled traffic, and SIEM forwarding |

Keep a separate NAT or host-only management adapter for SSH and software downloads. The
OT adapter should be an isolated virtual switch shared only by the lab VMs.

## Ubuntu OT VM installation

Copy `deployment/ot_vm` to the Ubuntu VM, then run:

```bash
cd ot_vm
sudo ./install.sh
```

The dependency-free Python process simulator can run even when Docker or FUXA is not yet
installed. The full installer creates:

- FUXA at `http://10.20.10.10:1881`.
- A system service named `smart-grid-process.service`.
- A Modbus/TCP endpoint at `10.20.10.10:5020`, with unit IDs `1` and `2`.
- Persistent FUXA data under `/opt/smart-grid/fuxa`.

## Register map

| Address | Scale | Meaning | Normal value |
|---:|---:|---|---:|
| `0` | x10 | Voltage | about `2300` (230.0 V) |
| `1` | x100 | Frequency | about `5000` (50.00 Hz) |
| `2` | x10 | Demand | about `600` (60.0 kW) |
| `3` | x100 | Current | derived |
| `4` | none | Breaker state | `1` |
| `5` | none | Alarm | `0` |
| `20` | none | Telemetry mode | `0`; controlled anomaly is `1` |
| `30` | x10 | Voltage setpoint | `2300` |

The installer configures FUXA with a Modbus TCP device using host `127.0.0.1`, port
`5020`, and device ID `1`. It creates live numeric tags for registers `0` through `5`,
plus monitored test-state registers `20` and `30`, and generates a minimal smart-grid HMI.
Use register `20` only for the controlled unusual-telemetry demonstration.

## Verification

On the Ubuntu VM:

```bash
systemctl --no-pager --full status smart-grid-process.service
sudo docker ps --filter name=fuxa
ss -lnt | grep -E ':(1881|5020)\b'
```

On Kali, assign the isolated adapter an address in `10.20.0.0/16`, then verify:

```bash
ping -c 2 10.20.10.10
curl -I http://10.20.10.10:1881
```

Capture only the isolated adapter in Wireshark. The useful display filter is:

```text
ip.addr == 10.20.10.10 && tcp.port == 5020
```

## Controlled scenarios

1. **Abnormal communication:** initiate a Modbus read from a Kali address not listed as
   the approved management host.
2. **Unauthorized configuration change:** write a test value to holding register `30`,
   record the packet and service log, then restore `2300`.
3. **Unusual telemetry:** write `1` to holding register `20`, observe voltage `4000` and
   demand `9990`, then restore register `20` to `0`.

These actions affect only software registers in the simulator. Save the Wireshark capture,
the exact start/end times, the source address, and the before/after register values as
ground-truth evidence.

## Dashboard live runner

Start the local dashboard on Kali and press **Run live attacks**. The unusual-telemetry
stage remains active for 25 seconds, during which FUXA displays `LIVE ATTACK IN PROGRESS`
and the process values change to `400 V` and `999 kW`. The server allows only
the fixed target `10.20.10.10:5020`, uses Kali source `10.20.0.20`, records `eth1`, and
restores mode register `20` to `0` and configuration register `30` to `2300` even when a
run fails. When complete, **Download evidence ZIP** provides the PCAP, SIEM-ready JSONL,
ground-truth CSV, local detections, SHA-256 manifest, import notes, and supplied Splunk and
Wazuh content. The dashboard remains loopback-only.

## Verification boundary

The deployment files are implemented in this repository. A live component is verified
only after its service, listening port, and client interaction have been checked on the
actual VM. SIEM ingestion remains external product configuration and must be evidenced
with screenshots before being described as complete.

The reference VM deployment was verified on 2026-10-24: the process service was active,
both ports were reachable from Kali over the isolated adapter, the FUXA HMI displayed
changing normal values, the controlled telemetry attack displayed `400 V` and `999 kW`,
and the screen returned automatically to normal values after register cleanup.
