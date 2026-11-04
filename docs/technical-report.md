# Technical Report: SOC for a Smart Electrical Grid

## 1. Executive summary

This project implements a safe prototype SOC for a simulated electrical-grid environment.
Four smart meters report telemetry to a management host, which polls two substation
gateways using Modbus/TCP. The laboratory generates normal activity and three controlled
attack scenarios: abnormal device communication, an unauthorized configuration change,
and unusual telemetry. Evidence is produced as structured JSON logs, event-level ground
truth, a Wireshark-compatible PCAP, local alerts, metrics, and integrity hashes.

## 2. Scope and safety

The implementation uses only synthetic devices, private addresses, and generated traffic.
Packets are written directly to an offline PCAP and are never transmitted. The project is
not a utility emulator, does not claim production protocol fidelity, and must not be used
against deployed meters or operational networks.

## 3. Architecture and protocols

The field zone contains four meter identities. The station zone contains two Modbus unit
identities. `GRID-MGMT-01` is the only authorized initiator for substation Modbus traffic.
Meters publish JSON telemetry over UDP/20000, while management polling uses Modbus/TCP on
TCP/502. JSON Lines form the SIEM event layer. See `architecture.md` and
`protocol-stack.md` for diagrams and detailed boundaries.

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

The local detector provides repeatable reference results. Splunk searches and dashboard
XML are provided for raw-event investigation. Wazuh local rules are provided for the same
three scenarios. Wireshark filters isolate normal Modbus reads, the two unauthorized
source paths, and the anomalous telemetry payload.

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

Add the following GUI evidence to the final submitted report:

- Screenshot 1: Wireshark normal Modbus baseline.
- Screenshot 2: abnormal meter-to-substation communication.
- Screenshot 3: unauthorized Modbus function-6 write.
- Screenshot 4: anomalous telemetry JSON.
- Screenshot 5: SIEM dashboard.
- Screenshot 6–8: one SIEM result per attack scenario.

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
transport, packet loss, or a full HMI. Future work can add an isolated containerized PLC,
stateful baselining, broader normal variation, precision/recall evaluation, and validated
deployment on a selected SIEM.

## 10. Responsibility distribution

- Simulation lead: topology, normal traffic, logs, and architecture documentation.
- Attack lead: scenario execution, expected indicators, PCAP, and ground truth.
- Detection lead: Wireshark analysis, SIEM ingestion, searches, rules, and dashboard.
- All members: integration, tests, evidence review, and final presentation.
