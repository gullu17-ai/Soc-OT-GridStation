# Smart Electrical Grid SOC: Demo and Understanding Guide

Prepared for Muhammad Abdullah (23I-2064) and Momin Amin (23I-2081).

This guide describes the repository implementation. Commands marked **Kali** run on the SOC VM; commands marked **Ubuntu** run inside `soc-grid-ot`. Browser addresses are opened from Kali unless stated otherwise.

## 1. The project in one minute

> Our project demonstrates a Security Operations Center for a simulated electrical grid. A Python process simulator on Ubuntu exposes electrical readings through Modbus/TCP. FUXA displays those readings as an operator HMI. Kali continuously polls the simulator, displays live telemetry, and runs three controlled scenarios. We capture the packets, record labeled events, and investigate the evidence in Wireshark and Splunk. A separate deterministic simulation provides repeatable test data and detection results.

The project answers three security questions:

1. Is an unexpected source communicating with a substation?
2. Has a configuration register been written without authorization?
3. Are telemetry readings outside the expected range?

The process is software. The packets exchanged between Kali and Ubuntu are real network traffic.

## 2. Understand the parts before demonstrating them

| Component | Where it runs | What it actually does |
|---|---|---|
| Process simulator | Ubuntu `soc-grid-ot` | Changes software register values once per second and answers Modbus requests |
| FUXA | Ubuntu, browser port 1881 | Reads process values and displays the operator HMI |
| GridWatch SOC website | Kali, browser port 8080 | Displays live readings, launches controlled scenarios, and offers evidence downloads |
| Live monitor | Background thread in Kali website server | Reads registers, converts raw values, and appends stream records |
| Live scenario runner | Kali | Performs controlled Modbus reads/writes and captures their traffic |
| Wireshark | Kali | Displays and decodes captured network packets |
| Splunk | Existing Splunk installation | Indexes JSON evidence, executes searches, and displays the SIEM dashboard |
| Offline simulation | Kali | Generates repeatable synthetic logs and a PCAP without sending packets |

FUXA is the HMI, not the process generator. The Python process simulator generates the values. The SOC website and Splunk are separate applications. Docker runs FUXA in the supplied deployment; the Python process service does not need Docker to generate Modbus responses.

The Ubuntu simulator supports Modbus unit IDs 1 and 2 within one server. These are logical units, not two physical PLCs. The current Kali monitor and live attack runner use unit ID 1. Do not describe the live dashboard as independently monitoring PLC2/unit 2 without verifying or adding that behavior.

## 3. Network map and browser links

| System | Lab IP | Interface in the verified setup | Service |
|---|---|---|---|
| Kali SOC | `10.20.0.20/16` | `eth1` | SOC website on `127.0.0.1:8080` |
| Ubuntu OT | `10.20.10.10/16` | `ens34` | Modbus on TCP/5020; FUXA on TCP/1881 |

- SOC website: <http://127.0.0.1:8080>
- FUXA HMI: <http://10.20.10.10:1881>
- Splunk: <http://localhost:8000> when Splunk runs on Kali; otherwise use the actual Splunk host.

Both OT adapters must share the same isolated virtual network. With `/16`, both lab addresses are in `10.20.0.0/16` and can communicate directly. The management/NAT adapter is separate and its DHCP address may change.

The documented offline management identity is `10.20.0.10`. Kali uses `.0.20` as the live test client. The live runner records `.0.10` as the approved source in its abnormal-communication scenario; it does not switch between distinct source IPs during a run.

## 4. End-to-end live workflow

```text
Ubuntu Python process model updates registers every second
                 |
                 +--> FUXA reads localhost:5020 --> operator HMI
                 |
                 +<-- Kali Modbus reads over eth1 --> live SOC telemetry
                                      |
                          user presses Run live attacks
                                      |
                         tcpdump starts packet capture
                                      |
                    baseline read --> controlled read/write stages
                                      |
                    25-second telemetry anomaly --> restoration
                                      |
                      PCAP + JSONL + labels + manifest + ZIP
                                      |
                     Wireshark analysis + Splunk ingestion
```

Kali is polling: it asks the server for values and the server replies. The process does not independently push every measurement to Kali. A successful telemetry sample requires three reads: registers 0-5, register 20, and register 30. Each read currently opens a new TCP connection, so many handshakes and connection closures are expected.

The monitor waits about one second between sampling attempts; networking time can make the sample interval slightly longer. A sample is an application event, not one packet. One sample produces several TCP packets, so dashboard event counts and Wireshark packet counts will differ.

## 5. Registers, values, and Modbus

A register is a numbered 16-bit storage location in the simulated device. Modbus lets a client read or write these locations. Function 3 reads holding registers; function 6 writes one holding register. The simulator also implements functions 4 and 16, but the demo client uses 3 and 6.

| Zero-based register address | Meaning | Convert raw value to displayed value | Normal / attack |
|---|---|---|---|
| 0 | Voltage | divide by 10 | about 230 V / 400 V |
| 1 | Frequency | divide by 100 | about 50 Hz / 47.50 Hz |
| 2 | Demand | divide by 10 | about 60 kW / 999 kW |
| 3 | Current | divide by 100 | simplified model / 24.98 A |
| 4 | Breaker state | 1 means closed | 1 in both modes |
| 5 | Alarm | 0 means clear, 1 means active | 0 / 1 |
| 20 | Telemetry test mode | 0 normal, 1 anomalous | 0 / 1 |
| 30 | Voltage setpoint register | divide by 10 | 230 V; test write 245 V |

Example: raw `4000` in register 0 means `400.0 V`. Register 30 receives `2450`, meaning a stored setpoint of `245.0 V`.

The model is deliberately simplified. Current is a generated illustrative value, not a validated power-system calculation. Writing register 30 changes stored configuration and generates a log; the current model does not use that setpoint to drive its normal voltage calculation. The demo proves configuration modification, not a physical voltage response to that setting.

The default Modbus TCP port is 502. This live lab uses 5020. The offline PCAP uses 502. Wireshark may need **Decode As** for live captures because 5020 is a nonstandard port.

Modbus/TCP has a transaction header, unit ID, function code, and data such as register address/count/value. A write acknowledgment echoes the write request. The simulator does not implement authentication or encryption on Modbus itself; authorization is represented by lab policy and scenario metadata.

## 6. Pre-demo checks: do these before the teacher arrives

### Kali: open the project

```bash
cd /home/kali/Desktop/SOC_Project
ip -br addr
```

If `eth1` is missing `10.20.0.20/16`, add it once:

```bash
sudo ip address add 10.20.0.20/16 dev eth1
```

An existing-address error means it is already assigned. This is a temporary address and may disappear after reboot. The earlier `Cannot assign requested address` failure happened because the program tried to bind its socket to `.0.20` before Kali owned that IP.

```bash
ip route get 10.20.10.10
ping -c 2 10.20.10.10
```

The route should use `eth1`. Start the website only if it is not already running:

```bash
./scripts/run_dashboard.sh
```

Keep that terminal running. In another Kali terminal:

```bash
curl -fsS http://127.0.0.1:8080/api/live/status | python3 -m json.tool
curl -fsS http://127.0.0.1:8080/api/live/stream | python3 -c 'import json,sys; print(json.dumps(json.load(sys.stdin)["status"],indent=2))'
```

You want `available: true`, `connected: true`, a recent `last_sample_at`, and an increasing event count. Endpoint availability checks TCP reachability; the stream check demonstrates actual successful Modbus readings. Check the stream twice to establish that it is fresh.

### Ubuntu: verify services

```bash
hostname
ip -br addr
systemctl is-active smart-grid-process.service
ss -lnt | grep -E ':(5020|1881)\b'
sudo docker ps --filter name=fuxa
```

If needed:

```bash
sudo systemctl restart smart-grid-process.service
sudo docker restart fuxa
sudo journalctl -u smart-grid-process.service -n 30 --no-pager
```

### Prepare the screens

1. SOC website, showing fresh telemetry.
2. FUXA, showing changing normal values.
3. Wireshark, ready to capture `eth1`.
4. Splunk Search & Reporting, with the time picker set to **All time**.
5. Architecture diagram and this guide.

Keep the existing offline evidence available as a repeatable backup. Do not describe it as a current live capture.

## 7. A 12-15 minute presentation script

| Time | What to show | What to explain |
|---|---|---|
| 0-2 min | Architecture | Ubuntu process, FUXA HMI, Kali SOC, Wireshark, Splunk |
| 2-4 min | Normal live telemetry and FUXA | Polling, registers, scaling, fresh timestamps |
| 4-6 min | Run live attacks | Read, configuration write, 25-second abnormal telemetry, recovery |
| 6-9 min | Wireshark | Modbus requests, function 6 writes, request/response correlation |
| 9-12 min | Splunk searches and dashboard | Ingested events, indicators, alerts, three scenarios |
| 12-15 min | Ground truth, results, limitations | Reproducibility, independent evidence, mitigations |

Suggested division: Abdullah presents architecture, normal operation, and the live run. Momin presents Wireshark, Splunk, results, and mitigations. Both should be ready to explain every component.

### Opening narration

> First we establish normal operation. These changing measurements come from the Ubuntu software process simulator through real Modbus requests. FUXA represents the operator's view; our SOC view records the same process state from Kali. Next we generate controlled activity and examine both the packets and structured evidence.

### During the live run

1. Start Wireshark capture on `eth1` with capture filter `host 10.20.10.10 and tcp port 5020`.
2. Observe a few seconds of normal activity.
3. Open the SOC **Live lab** page and press **Run live attacks** once.
4. Switch to FUXA during the 25-second anomaly.
5. Explain the visible 400 V, 999 kW, and alarm state.
6. Wait for normal readings to return.
7. Stop Wireshark and save the capture.
8. Download the evidence ZIP and use its JSONL files for Splunk.

Only the telemetry-anomaly stage lasts 25 seconds. The abnormal read and configuration-write stages are quick. The complete request takes slightly longer because capture setup, reads, recovery, and packaging also take time.

## 8. What Run live attacks actually executes

| Order | Action | Evidence |
|---|---|---|
| 1 | Start tcpdump on Kali `eth1` | Real Modbus PCAP |
| 2 | Read registers 0-5 | `LIVE-001`, baseline snapshot |
| 3 | Read registers 0-1 as the labeled unapproved read | `LIVE-002`, expected approved source `.0.10` |
| 4 | Write 2450 to register 30 and read it back | `LIVE-003`, unauthorized configuration record |
| 5 | Restore register 30 to 2300 | Cleanup write in PCAP |
| 6 | Write 1 to register 20 | Activate unusual telemetry |
| 7 | Wait 25 seconds, then read process values | `LIVE-004`, abnormal telemetry snapshot |
| 8 | Write 0 to register 20, wait, read normal values | `LIVE-005`, recovery snapshot |
| 9 | Attempt cleanup writes again, stop capture | Register 20 to 0; register 30 to 2300 |
| 10 | Save records, labels, alerts, metadata, hashes, ZIP | Downloadable evidence bundle |

A successful live run normally creates five summary records, three attack-labeled records, and three `SG-LIVE` alerts. The PCAP contains more packets, including background monitor polls. The continuous telemetry stream is a different file from the five-record live-run summary.

Cleanup is attempted in a `finally` block, including after errors. If network access is lost, writes can fail; recovery must then be checked on the actual endpoint. The metadata cleanup fields record intended cleanup values, not an independent guarantee that a disconnected device was restored.

The runner replaces `evidence/live/latest/` on the next run. Save a copy of a completed ZIP before repeating a demonstration.

## 9. Explain the three attacks precisely

### Attack 1: abnormal communication

The policy says substation Modbus requests should originate from the approved management source. The offline dataset shows a rogue meter `.20.50` connecting to a substation. The live runner uses Kali `.0.20`, and records an unapproved read relative to approved source `.0.10`.

The live monitor also polls from `.0.20`, so source IP alone does not distinguish the labeled attack from the live baseline. The specific read of two registers and the runner's event/time records identify this demonstration stage. This is a policy demonstration with a known limitation, not proof that every `.0.20` packet is malicious.

### Attack 2: unauthorized configuration change

The live runner writes register 30 from 2300 to 2450, reads back the result, then restores 2300. A Modbus function-6 packet proves that a write was transmitted; its acknowledgment/readback supports that the change reached the simulator. Authorization comes from the policy and metadata, not from packet bytes alone.

The offline scenario additionally contains a failed engineering login and a configuration event from `.30.66`. Those authentication records are synthetic application events. The live runner does not perform an actual login attack or bypass a login system.

### Attack 3: unusual telemetry

The runner sets register 20 to 1. The model then returns fixed anomalous values: 400 V, 47.50 Hz, 999 kW, and alarm 1. FUXA and the Kali monitor observe those values by reading the server. After register 20 returns to 0, the model resumes its normal generated values.

This is deliberate manipulation of the simulator's test mode. It is not packet interception, man-in-the-middle modification, or exploitation of a physical meter.

## 10. Wireshark demonstration and filters

Capture filters select packets before recording and use tcpdump syntax. Display filters select already captured packets and use Wireshark syntax.

Capture filter:

```text
host 10.20.10.10 and tcp port 5020
```

Display filter for live traffic:

```wireshark
ip.addr == 10.20.10.10 && tcp.port == 5020
```

Select a packet with payload, then **Analyze > Decode As > TCP port 5020 > Modbus/TCP**. The protocol selector may be named `MBTCP`. Expand both Modbus/TCP and Modbus in the packet details.

After decoding:

```wireshark
tcp.dstport == 5020 && modbus.func_code == 3
```

```wireshark
tcp.dstport == 5020 && modbus.func_code == 6
```

Payload filters for this implementation's short, single-request frames work even without protocol decoding:

```wireshark
tcp.dstport == 5020 && tcp.payload[7:5] == 03:00:00:00:02
```

This selects the controlled two-register read. The same bytes could occur in legitimate reads; correlate timing and the live event record.

```wireshark
tcp.dstport == 5020 && tcp.payload[7:5] == 06:00:1e:09:92
```

This selects register 30 (`0x001e`) written to 2450 (`0x0992`).

```wireshark
tcp.dstport == 5020 && tcp.payload[7:5] == 06:00:14:00:01
```

This selects register 20 (`0x0014`) written to 1.

```wireshark
tcp.srcport == 5020 && tcp.payload[9:6] == 0f:a0:12:8e:27:06
```

This selects the start of the six-register anomalous response: raw voltage 4000, frequency 4750, and demand 9990. These byte-offset filters assume the request/response starts at the start of a TCP payload and is not fragmented or coalesced. Decoded protocol fields are preferable when available.

Useful recovery write filters:

```wireshark
tcp.dstport == 5020 && tcp.payload[7:5] == 06:00:14:00:00
```

```wireshark
tcp.dstport == 5020 && tcp.payload[7:5] == 06:00:1e:08:fc
```

The second restores register 30 to 2300. For each screenshot show the filter, selected packet, source/destination, expanded fields, and packet count. Also show **Statistics > Protocol Hierarchy** and **Statistics > Conversations**.

For the offline capture use TCP/502, the offline source addresses, and UDP/20000 telemetry. See `docs/wireshark-guide.md`. Do not apply offline UDP telemetry filters to the live Modbus capture.

## 11. Evidence files: what each proves

| File | Location | Meaning |
|---|---|---|
| Continuous `live_events.jsonl` | `evidence/live/stream/` | Monitor samples for the current dashboard session |
| Run `live_events.jsonl` | `evidence/live/latest/` | Five summary records from a completed controlled live run |
| `live_detections.jsonl` | `evidence/live/latest/` | Three scenario-based live alert records |
| `smart_grid_live.pcap` | `evidence/live/latest/` | Actual traffic captured on the lab interface |
| `ground_truth_labels.csv` | `evidence/live/latest/` | Known action labels and event/time mapping |
| `run_metadata.json` | `evidence/live/latest/` | Target, source, duration, and intended cleanup settings |
| `sha256_manifest.json` | `evidence/live/latest/` | File hashes and sizes for integrity comparison |
| `smart-grid-live-evidence.zip` | `evidence/live/latest/` | Bundle for transfer and investigation |
| Offline events, detections, PCAP, metrics | `evidence/latest/` | Repeatable synthetic evaluation dataset |

Ground truth means the action's known label supplied by the experiment. A SHA-256 hash helps show whether bytes changed after hashing; it does not prove who created them or that the original labels were correct.

The stream monitor's `ground_truth` is computed from test mode/voltage/demand, rather than independently verified annotations. Keep that distinction when discussing evaluation.

## 12. Splunk: import and demonstrate

### Import the right files

1. Extract the completed evidence ZIP.
2. Create/use index `smartgrid_events` for `live_events.jsonl`.
3. Create/use index `smartgrid_detections` for `live_detections.jsonl`.
4. Use the existing `_json` source type. Do not overwrite its definition.
5. Select **All time** while checking results.
6. Record the uploaded source paths so searches can distinguish live from offline evidence.

The bundled live import note currently suggests putting both files in `smartgrid_events`. Use the separate indexes above to match `siem/splunk/dashboard.xml`. The bundled default SPL detection searches target the offline schema, so use the live queries below for live-run records.

The website does not automatically configure Splunk ingestion. File monitoring can automate future imports after it has been configured. A static uploaded dataset does not update just because the process is live.

### Live dataset verification

```spl
index=smartgrid_events event_id=LIVE-*
| stats count by scenario ground_truth
```

### Live normal operation and recovery

```spl
index=smartgrid_events event_id=LIVE-* ground_truth=normal
| table _time event_id scenario action address count values
```

### Live abnormal communication

```spl
index=smartgrid_events event_id=LIVE-* action=unapproved_modbus_read
| table _time event_id src_ip dst_ip dst_port address count expected_source
```

This retrieves runner-labeled evidence. It is not an independent behavioral detection.

### Live configuration writes

```spl
index=smartgrid_events event_id=LIVE-* action=write_single_register address=30
| table _time event_id src_ip dst_ip address value authorized change_ticket
```

### Live unusual telemetry: numeric evidence

```spl
index=smartgrid_events event_id=LIVE-*
| where voltage_v<207 OR voltage_v>253 OR demand_kw>250
| table _time event_id voltage_v frequency_hz demand_kw current_a alarm scenario
```

This applies numeric conditions rather than selecting the scenario label alone. Continuous stream samples can also be searched this way if separately ingested, using their `STREAM-*` IDs and source path.

### Live alerts and scenario coverage

```spl
index=smartgrid_detections rule_id=SG-LIVE-*
| table _time event_id rule_id name severity scenario src_ip dst_ip
```

```spl
index=smartgrid_detections rule_id=SG-LIVE-*
| stats count as alerts dc(scenario) as scenarios
```

For one live run in a clean dataset expect three alerts and three scenarios. Repeated uploads or runs can increase counts. `LIVE-001` through `LIVE-005` are reused on later runs, so an event ID alone is not globally unique; use source path and time to isolate a run. Deduplicating only on event ID can discard valid later runs.

### Existing dashboard

The repository dashboard queries `smartgrid_events` and `smartgrid_detections`. A clean offline import previously produced 69 events, five alerts, and three scenarios. Those are offline dataset counts, not a fixed live event count. The live summary has a different schema and normally produces five events and three alerts. Mixing datasets or duplicating uploads changes the totals, and some event-type panels are designed for the offline records.

The indexed alert files are local program output displayed by Splunk. Showing them is not the same as proving Splunk independently raised scheduled alerts. For an independent SIEM demonstration, show the numeric/policy query logic and its raw-event matches, and configure an actual saved alert if required by the assessor.

## 13. Offline workflow and detection rules

Run on Kali:

```bash
cd /home/kali/Desktop/SOC_Project
./scripts/run_demo.sh
```

This generates evidence and runs the test suite. It does not transmit grid traffic or change the Ubuntu process. Its fixed seed and fixed start time make the evidence repeatable. Opening that PCAP in Wireshark analyzes generated packet records; it is separate from capturing current network activity.

The offline topology models four meters, two substations, and the approved management identity. Normal meter messages use JSON over UDP/20000; management polling uses Modbus/TCP on 502.

| Rule | Condition in the offline detector | Evidence |
|---|---|---|
| SG001 | Substation TCP/502 request from a non-management source | EVT-0066 |
| SG002 | Configuration write from a non-management source or without successful auth | EVT-0068 |
| SG003 | Meter voltage outside 207-253 V | EVT-0069 |
| SG004 | Meter demand outside 0-25 kW | EVT-0069 |
| SG005 | Failed authentication from the controlled engineering source | EVT-0067 |

The offline detector checks event fields; it does not use the `ground_truth` field to decide whether to alert. The live runner's `build_detections`, by contrast, maps scenario names to `SG-LIVE-001..003`. Explain this limitation openly.

The live monitor considers mode 1, voltage outside 207-253 V, or demand above 250 kW anomalous. The live normal demand is about 60 kW. The offline per-meter demand rule uses 25 kW. These thresholds apply to different simulated datasets and must not be interchanged.

Why five alerts for three offline attacks? One unauthorized-change scenario has a failed-login event and a write event; one telemetry event violates two limits. A scenario, event, alert, and packet are different units.

Attack-event recall means the fraction of attack-labeled event IDs that receive at least one alert. Recall 1.00 on this tiny controlled dataset demonstrates coverage of these examples. It does not establish production detection accuracy, precision, or false-positive behavior on realistic traffic.

## 14. Important source files for the viva

| File | What to explain |
|---|---|
| `deployment/ot_vm/process_simulator.py` | Register storage, one-second process updates, Modbus server, JSON service logs |
| `deployment/ot_vm/configure_fuxa.py` | HMI tags and process screen configuration |
| `smartgrid_soc/live_lab.py` | Fixed lab endpoint, request encoding, capture, attack order, cleanup, ZIP |
| `smartgrid_soc/live_monitor.py` | Three reads per sample, conversion, live event stream |
| `web_server.py` | Local website/API and live monitor startup |
| `smartgrid_soc/simulator.py` | Deterministic event generation |
| `smartgrid_soc/pcap.py` | Offline packet encoding |
| `smartgrid_soc/detector.py` | Five offline rules |
| `config/topology.json` | Offline assets, addresses, seed, and start time |
| `siem/splunk/searches.spl` | Offline SPL investigation searches |
| `siem/splunk/dashboard.xml` | SIEM dashboard panels |
| `tests/` | Automated behavior and reproducibility checks |

## 15. Likely viva questions and answers

**What is a SOC?** A combination of monitoring, analysis, detection, and response processes. This prototype demonstrates collection, investigation, alerts, evidence, and mitigations for a specific OT domain.

**What is OT?** Operational technology monitors or controls physical processes. Our process is simulated, allowing safe experimentation.

**What is an HMI?** A Human-Machine Interface used by an operator to view or control process state. FUXA supplies that role here.

**What is the PLC here?** A Python Modbus process simulator acting as a software device endpoint. There is no physical PLC in this implementation.

**Is FUXA generating the values?** The Python model generates them; FUXA reads and displays them.

**Is the traffic real?** In live mode, Kali and Ubuntu exchange actual TCP/Modbus packets. In offline mode, a program writes packet records directly into a PCAP.

**Why two VMs?** They separate the process endpoint and SOC/test client and let us capture traffic crossing the lab interface. Logical unit IDs remain within the Ubuntu server.

**How do you prove live data?** Show a fresh successful sample timestamp, increasing counts, changing readings, and matching Wireshark requests/responses.

**Why use Modbus?** It is a simple industrial protocol with visible read/write semantics suitable for a controlled demonstration. This does not claim complete electrical-utility protocol fidelity.

**Why is a write suspicious?** A write changes state, but it is only unauthorized when it violates source, identity, change-approval, or operational policy. Legitimate maintenance also uses writes.

**Can Wireshark determine authorization?** It can show the operation and endpoints. Authorization requires policy and contextual evidence.

**Why do values return to normal?** Register 20 is reset to 0, and the process update loop resumes normal generated readings.

**Why does the setpoint write not change the voltage curve?** The current model stores/logs the setpoint but does not connect it to the normal voltage formula.

**Why are there many TCP packets?** Each sample makes multiple Modbus reads and each read opens its own TCP connection. Handshakes, acknowledgments, and closes add packets.

**Are the live alerts independent detections?** The run-summary alerts map known scenario records to alert IDs. The telemetry monitor also applies numeric/test-mode checks. Full independent network detection is a future improvement.

**Is Wazuh verified?** Optional Wazuh content is supplied. The report's demonstrated SIEM platform is Splunk; Wazuh deployment should not be claimed without verification.

**What are the limitations?** Simplified process physics, different live/offline schemas, scenario-based live alerts, no Modbus authentication, unit-1-only live polling, and a small controlled evaluation set.

**How would you improve it?** Poll both units, separate approved and rogue clients, unify event schemas, create independent detections from observed traffic, configure continuous SIEM ingestion, and test against broader normal behavior.

**What mitigations follow?** Segment meter and control networks; allowlist control clients; restrict register writes; correlate changes with authenticated maintenance and approvals; monitor telemetry ranges; preserve synchronized logs and packet evidence.

## 16. Troubleshooting during the presentation

| Symptom | Check / recovery |
|---|---|
| Cannot assign requested address | Kali must own `10.20.0.20/16` on eth1 |
| Endpoint unavailable | VM power, shared OT virtual switch, `.10.10` address, process service, TCP/5020 |
| Website works but no live samples | Check `/api/live/stream`; HTTP success alone does not prove Modbus success |
| FUXA values frozen | Check process service and FUXA localhost:5020 unit-1 configuration |
| Wireshark shows TCP only | Decode TCP/5020 as Modbus/TCP |
| No packets match | Confirm correct live/offline PCAP, port, source, direction, and interface |
| Capture fails | Verify tcpdump exists and `sudo -n` capture permission is configured |
| Evidence download exists but values look old | Check run metadata timestamp; a previous ZIP can remain while current connection is offline |
| Splunk query returns nothing | Index, source path, JSON extraction, schema, time range, and successful upload |
| Dashboard still says 69 | It may be showing the uploaded offline dataset; check indexes and sources |
| Duplicate Splunk totals | Repeated uploads or multiple runs; isolate by source and time |
| Alarm does not clear | Check connectivity and register 20; cleanup writes may have failed |

Emergency lab recovery from Kali, after the live runner has finished:

```bash
cd /home/kali/Desktop/SOC_Project
python3 -c 'from smartgrid_soc.live_lab import write_register; write_register(20, 0); write_register(30, 2300)'
```

Then wait for the next process update and verify normal readings and alarm 0 in the SOC website/FUXA. These commands target only the fixed software lab endpoint configured by the project.

## 17. What to save after the demo

1. A normal-operation screenshot with fresh timestamps.
2. FUXA showing the active telemetry anomaly and its recovery.
3. Wireshark screenshots of the controlled read, setpoint write, mode activation, abnormal response, and recovery.
4. A completed live evidence ZIP with its run timestamp.
5. Splunk import details, each relevant search, and the dashboard.
6. Clear labels identifying which screenshots use live evidence and which use the offline dataset.

Closing narration:

> We demonstrated a complete laboratory workflow: normal process monitoring, controlled actions, recovery, packet analysis, labeled evidence, and SIEM investigation. Our repeatable offline dataset validates the supplied rules, and our live environment demonstrates actual Modbus communication and process-state changes. We have also identified the prototype's limits and the steps needed for stronger independent detection.
