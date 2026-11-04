# Technical Report: SOC for a Smart Electrical Grid

**Prepared by**

- Muhammad Abdullah - 23I-2064
- Momin Amin - 23I-2081

**Submission date:** 4 November 2026

## 1. Executive summary

This project implements a safe prototype SOC for a simulated electrical-grid environment.
Four smart meters report telemetry to a management host, which polls two substation
gateways using Modbus/TCP. The laboratory generates normal activity and three controlled
attack scenarios: abnormal device communication, an unauthorized configuration change,
and unusual telemetry. Evidence is produced as structured JSON logs, event-level ground
truth, a Wireshark-compatible PCAP, local alerts, metrics, and integrity hashes.

## 2. Scope and safety

The implementation uses only synthetic devices, private addresses, and generated traffic.
Offline packets are written directly to a PCAP. The optional live demonstration transmits
only between authorized Kali and Ubuntu VMs on an isolated virtual network. The project is
not a utility emulator, does not claim production protocol fidelity, and must not be used
against deployed meters or operational networks.

## 3. Architecture and protocols

The field zone contains four meter identities. The station zone contains two Modbus unit
identities. `GRID-MGMT-01` is the only authorized initiator for substation Modbus traffic.
Meters publish JSON telemetry over UDP/20000, while management polling uses Modbus/TCP on
TCP/502. JSON Lines form the SIEM event layer. See `architecture.md` and
`protocol-stack.md` for diagrams and detailed boundaries.

```mermaid
flowchart LR
    M[Four simulated smart meters] -->|UDP JSON telemetry| G[Grid management]
    G -->|Modbus/TCP reads| S[Two simulated substations]
    M -. abnormal Modbus path .-> S
    E[Unauthorized engineering source] -. failed login and register write .-> S
    M -. 400 V and 999 kW telemetry .-> G
    G --> L[JSONL logs and ground truth]
    S --> L
    L --> D[Local detector]
    L --> SIEM[Splunk Enterprise]
    P[PCAP generator] --> W[Wireshark]
```

| Layer | Laboratory protocol or format | Purpose |
|---|---|---|
| Application | Modbus/TCP function 3 and function 6 | Substation reads and controlled register writes |
| Application | Synthetic JSON telemetry | Voltage, frequency, demand and current reporting |
| Transport | TCP/502 offline and TCP/5020 live | Modbus request/response traffic |
| Transport | UDP/20000 offline | Synthetic telemetry transport |
| Network/link | IPv4 and Ethernet | Private laboratory addressing and packet capture |
| SOC evidence | JSON Lines, CSV and PCAP | SIEM ingestion, ground truth and Wireshark analysis |

## 4. Implementation

The Python standard-library implementation uses a fixed random seed and fixed UTC start
time. Every run creates the same readings, timestamps, packet bytes, labels, detections,
metrics, and SHA-256 hashes. A dependency-free packet writer creates valid Ethernet,
IPv4, TCP, UDP, and minimal Modbus frames. Five transparent rules detect policy and
process-envelope violations.

## 5. Attack generation and expected indicators

### 5.1 Abnormal device communication

A simulated rogue meter source (`10.20.20.50`) sends Modbus traffic directly to
`SUBSTATION-B`. The main indicator is a TCP/502 flow to a substation from a source other
than `10.20.0.10`. Rule `SG001` detects this path violation.

### 5.2 Unauthorized configuration change

A simulated engineering source (`10.20.30.66`) fails authentication and then issues a
Modbus function-6 write with no change ticket. Rule `SG005` flags the failed login, while
rule `SG002` identifies the protected write because the source and authorization state
violate policy.

### 5.3 Unusual telemetry

`METER-003` reports 400 V and 999 kW. Rules `SG003` and `SG004` independently identify
the voltage and demand envelope violations.

## 6. Detection and analysis

The local detector provides repeatable reference results. Splunk Enterprise was configured
with separate `smartgrid_events` and `smartgrid_detections` indexes, the JSON evidence was
successfully ingested, the supplied searches were executed, and the dashboard was verified.
Wazuh local rules are supplied as an optional alternative but were not deployed. Wireshark
filters isolate normal Modbus reads, the unauthorized source paths, register writes, and
the anomalous telemetry payload.

A local GridWatch SOC website provides an additional presentation layer. It visualizes
the simulated topology, process telemetry, alerts, attack scenarios, and recent events,
and exposes a safe control to regenerate the offline evidence. It binds only to
`127.0.0.1`; Splunk or Wazuh remains the required SIEM demonstration platform.

The verified local run generated 69 events and 67 packets. Four events were labeled as
attack evidence, and five alerts were raised: one each for abnormal communication,
unauthorized authentication, unauthorized configuration, unusual voltage, and unusual
demand. All three scenarios were detected, and event-level attack recall was 1.00 on this
deterministic data set. Wireshark/TShark identified Ethernet, IPv4, TCP, UDP, and Modbus
traffic and decoded the attack requests as Modbus function 3 and function 6 respectively.

### 6.1 Wireshark evidence

Normal Modbus/TCP baseline from the approved management source:

![Normal Modbus activity](report-assets/wireshark/01-normal-modbus-activity.png)

Controlled abnormal device-to-substation request:

![Abnormal device communication](report-assets/wireshark/02-abnormal-device-communication.png)

Controlled unauthorized configuration write:

![Unauthorized configuration change](report-assets/wireshark/03-unauthorized-configuration-change.png)

Controlled telemetry manipulation activation and resulting abnormal responses:

![Unusual telemetry activation](report-assets/wireshark/04-unusual-telemetry-activation.png)

![Abnormal telemetry responses](report-assets/wireshark/05-abnormal-telemetry-responses.png)

### 6.2 Splunk evidence

Normal events indexed for comparison:

![Splunk normal activity](report-assets/splunk/01-normal-activity.png)

Abnormal communication and unauthorized configuration investigation results:

![Splunk abnormal communication](report-assets/splunk/02-abnormal-communication.png)

![Splunk unauthorized configuration](report-assets/splunk/03-unauthorized-configuration.png)

Unusual telemetry result and the two corresponding detection alerts:

![Splunk unusual telemetry](report-assets/splunk/04-unusual-telemetry.png)

![Splunk telemetry alerts](report-assets/splunk/05-telemetry-detection-alerts.png)

The final dashboard reports 69 ingested events, five alerts, and all three attack scenarios:

![Splunk dashboard overview](report-assets/splunk/07-dashboard-overview.png)

![Splunk dashboard evidence](report-assets/splunk/08-dashboard-comparison-and-evidence.png)

## 7. Evaluation method

Event IDs join ground truth and detections. Attack-event recall is calculated as the
fraction of labeled attack event IDs with at least one alert. Normal events are included
to test obvious false positives. This small deterministic data set demonstrates rule
operation; it is not statistically representative of a production grid and does not
establish field detection performance.

## 8. Mitigations

- Enforce network segmentation so meter zones cannot initiate substation control traffic.
- Allowlist management and engineering sources at substation firewalls.
- Require strong authentication, change tickets, and independent approval for writes.
- Alert on Modbus write functions and correlate them with identity and maintenance windows.
- Validate telemetry against physical limits, rate-of-change, and neighboring meters.
- Use passive monitoring through SPAN/TAP infrastructure to avoid inline process risk.
- Synchronize clocks and retain tamper-evident logs for incident reconstruction.

## 9. Limitations and future work

The lab uses minimal Modbus framing and a documented custom JSON telemetry format. It does
not simulate breaker physics, IEC 61850 GOOSE, DNP3 Secure Authentication, encrypted
transport, packet loss, or production equipment. Splunk is verified; the supplied Wazuh
content remains unverified. Future work can add stateful baselining, broader normal
variation, precision/recall evaluation, and additional authorized protocol simulators.

## 10. Deliverable verification

| Required deliverable | Completion evidence |
|---|---|
| Architecture diagram | Section 3 and `architecture.md` |
| Protocol stack discussion | Section 3 and `protocol-stack.md` |
| Reproducible simulation | `scripts/run_demo.sh`, `RUNBOOK.md`, tests and fixed-seed evidence generation |
| Three controlled attacks | Section 5, `attack-scenarios.md`, PCAP, JSONL and ground-truth CSV |
| Wireshark analysis | Section 6.1 and `report-assets/wireshark` |
| SIEM searches and dashboard | Section 6.2, `siem/splunk` and `report-assets/splunk` |
| Technical report and mitigations | This document, including Sections 7 through 9 |

## 11. Responsibility distribution

- Muhammad Abdullah (23I-2064) and Momin Amin (23I-2081) jointly completed the
  simulation, attack generation, detection, integration, testing, evidence review, and
  report preparation.
- Both students must be able to explain the architecture, normal activity, all three
  controlled attacks, Wireshark evidence, Splunk investigation, dashboard, limitations,
  and mitigations.
