# Smart Electrical Grid SOC Lab

![SmartGrid SOC](web/assets/smartgrid-soc-logo.png)

A safe, reproducible Security Operations Center project for a simulated smart electrical
grid. It includes deterministic offline evidence, an optional isolated live Modbus/FUXA
lab, three controlled attacks, Wireshark-ready PCAP files, ground-truth labels, local
detections, and Splunk/Wazuh configuration.

> **Safety:** Use only synthetic devices and isolated lab networks. Never point this
> project at production smart meters, utility networks, or systems you do not own.

## Project status

| Component | Status |
|---|---|
| Offline meters, substations and management simulation | Implemented and tested |
| Normal telemetry, authentication, Modbus traffic and logs | Implemented and tested |
| Three required attacks and ground truth | Implemented and tested |
| Offline PCAP, JSONL, CSV labels, detections and SHA-256 hashes | Implemented and tested |
| Local SOC dashboard | Implemented |
| Ubuntu Modbus process simulator and FUXA HMI | Implemented and previously live-verified |
| 25-second live telemetry attack and FUXA warning | Implemented |
| Splunk ingestion, searches, results and dashboard | Implemented and verified in Splunk Enterprise |
| Wazuh decoder, rules and ingestion snippet | Supplied; must be imported and evidenced by students |
| Wireshark and Splunk screenshots | Captured and included under `docs/report-assets/` |

See [`docs/implementation-status.md`](docs/implementation-status.md) for the verification
boundary. Splunk is verified; Wazuh remains supplied but unverified.

## Architecture

```mermaid
flowchart LR
    M[Four simulated smart meters] -->|UDP JSON telemetry| G[Grid management]
    G -->|Modbus/TCP reads| S[Two simulated substations]
    M -. abnormal Modbus path .-> S
    E[Unauthorized engineering source] -. failed login and write .-> S
    M -. 400 V / 999 kW telemetry .-> G
    G --> L[JSONL evidence]
    S --> L
    L --> D[Local detector]
    L --> SIEM[Splunk or Wazuh]
    P[PCAP generator] --> W[Wireshark]
```

The optional live lab uses Kali at `10.20.0.20` and the Ubuntu OT VM `soc-grid-ot` at
`10.20.10.10`. FUXA listens on TCP/1881 and the safe Python Modbus simulator listens on
TCP/5020.

## Requirements

### Offline mode

- Python 3.10 or newer.
- No third-party Python packages.
- Wireshark or TShark for packet analysis.
- Either Splunk or Wazuh for the required SIEM demonstration.

### Optional live mode

- Kali Linux SOC machine.
- Ubuntu 22.04 OT VM named `soc-grid-ot`.
- Kali `10.20.0.20/16` and Ubuntu `10.20.10.10/16` on an isolated virtual network.
- Docker on Ubuntu for FUXA. The provided installer installs it.
- `tcpdump` and capture permission on Kali for dashboard-triggered PCAPs.

## Quick start: offline simulation

```bash
git clone git@github.com:gullu17-ai/Soc-OT-GridStation.git
cd Soc-OT-GridStation
./scripts/run_demo.sh
```

This creates reproducible evidence in `evidence/latest/` and runs the complete automated
test suite. Generated evidence is intentionally excluded from Git because every user
should produce and document their own run.

Run the stages manually if preferred:

```bash
python3 run_simulation.py --output evidence/latest
python3 -m unittest discover -s tests -v
```

Expected reference result:

- 69 structured events and 67 generated packets.
- Four ground-truth attack events.
- Five local alerts covering all three required scenarios.
- Attack-event recall of 100% on the deterministic reference data.

## Start the SOC dashboard

```bash
./scripts/run_dashboard.sh
```

Open <http://127.0.0.1:8080>. The dashboard binds only to loopback. Its visible panels
show connected live systems and live evidence; deterministic offline evidence remains
under `evidence/latest/` for Wireshark and SIEM work.

If the Ubuntu OT VM is unavailable, the dashboard reports the Modbus link as offline and
disables the live attack button.

## Set up the Ubuntu OT VM

Copy the deployment folder to `soc-grid-ot` and run the installer:

```bash
scp -r deployment/ot_vm ot@VM_MANAGEMENT_IP:~/
ssh ot@VM_MANAGEMENT_IP
cd ~/ot_vm
sudo ./install.sh
```

The installer creates the `smart-grid-process.service` Modbus simulator, Modbus unit IDs
1 and 2 on TCP/5020, FUXA on TCP/1881, and a generated light-theme HMI.

Verify on Ubuntu:

```bash
systemctl --no-pager --full status smart-grid-process.service
sudo docker ps --filter name=fuxa
ss -lnt | grep -E ':(1881|5020)\b'
```

Verify from Kali:

```bash
sudo ip address add 10.20.0.20/16 dev eth1
ping -c 2 10.20.10.10
curl -I http://10.20.10.10:1881
```

Open FUXA at <http://10.20.10.10:1881>.

## Run the controlled live attacks

1. Start the Ubuntu OT VM and verify FUXA and TCP/5020.
2. Start the local SOC dashboard.
3. Open the dashboard's **Live lab** page.
4. Start Wireshark on the isolated Kali interface, normally `eth1`.
5. Press **Run live attacks**.

The live runner performs only these fixed lab actions against `10.20.10.10:5020`:

1. An unapproved Modbus read.
2. A protected test-register write followed by restoration.
3. A 25-second unusual-telemetry state showing 400 V and 999 kW.

During scenario 3, FUXA changes from `SYSTEM NORMAL` to
`LIVE ATTACK IN PROGRESS`. The runner restores register 20 to `0` and register 30 to
`2300`, even after most failures.

The completed run creates `evidence/live/latest/smart-grid-live-evidence.zip` containing
the PCAP, JSONL events, detections, ground truth, integrity manifest, import instructions,
and SIEM configuration. A valid PCAP must be larger than its 24-byte header.

## Wireshark analysis

```bash
wireshark evidence/latest/smart_grid_traffic.pcap
```

Useful offline filters:

```text
tcp.port == 502 && ip.src == 10.20.0.10
tcp.dstport == 502 && ip.src == 10.20.20.50
modbus.func_code == 6
udp.port == 20000 && frame contains "999.0"
```

Live-lab filter:

```text
ip.addr == 10.20.10.10 && tcp.port == 5020
```

Capture screenshots for the normal baseline, each attack, Protocol Hierarchy and IPv4
Conversations. Full instructions are in [`docs/wireshark-guide.md`](docs/wireshark-guide.md).

## SIEM setup

Only one external SIEM is required unless your instructor says otherwise.

### Splunk

- Configuration: `siem/splunk/inputs.conf` and `siem/splunk/props.conf`.
- Searches: `siem/splunk/searches.spl`.
- Classic XML dashboard: `siem/splunk/dashboard.xml`.
- Replace the placeholder absolute project path before use.
- Use indexes `smartgrid_events` and `smartgrid_detections`; the verified manual-upload
  workflow is documented in `docs/siem-guide.md`.

### Wazuh

- Ingestion snippet: `siem/wazuh/ossec-snippet.xml`.
- Rules: `siem/wazuh/rules.xml`.
- Optional named decoder: `siem/wazuh/decoder.xml`.
- Validate rules before restarting the Wazuh manager.

Detailed steps and required screenshots are in [`docs/siem-guide.md`](docs/siem-guide.md).

## Required attacks

| Scenario | Main indicator | Local rule |
|---|---|---|
| Abnormal device communication | Meter-zone source initiates Modbus to a substation | `SG001` |
| Unauthorized configuration | Failed login and function-6 write without authorization | `SG002`, `SG005` |
| Unusual telemetry | 400 V and 999 kW process values | `SG003`, `SG004` |

## Evidence files

| File | Purpose |
|---|---|
| `events.jsonl` | Normal and attack events for SIEM ingestion |
| `smart_grid_traffic.pcap` | Wireshark-compatible synthetic traffic |
| `ground_truth_labels.csv` | Event-level normal/attack labels |
| `detections.jsonl` | Local deterministic alert results |
| `metrics.json` | Detection summary |
| `sha256_manifest.json` | Evidence integrity hashes |

## Documentation

- [`docs/RUNBOOK.md`](docs/RUNBOOK.md) — setup, operation and troubleshooting.
- [`docs/DEMO-CHECKLIST.md`](docs/DEMO-CHECKLIST.md) — presentation and evidence checklist.
- [`docs/architecture.md`](docs/architecture.md) — assets, trust boundaries and flow.
- [`docs/protocol-stack.md`](docs/protocol-stack.md) — protocol layers.
- [`docs/attack-scenarios.md`](docs/attack-scenarios.md) — procedures and indicators.
- [`docs/technical-report.md`](docs/technical-report.md) — report draft.
- [`output/pdf/Smart_Electrical_Grid_SOC_Technical_Report.pdf`](output/pdf/Smart_Electrical_Grid_SOC_Technical_Report.pdf) — submission-ready PDF report.
- [`docs/live-lab-guide.md`](docs/live-lab-guide.md) — VM and FUXA details.

## Repository structure

```text
config/                 Offline topology and thresholds
deployment/ot_vm/       Ubuntu process simulator, service and FUXA generator
docs/                   Architecture, protocol, runbook and report material
evidence/               Locally generated evidence; outputs are ignored by Git
siem/splunk/            Splunk ingestion, searches and dashboard
siem/wazuh/             Wazuh ingestion, decoder and rules
smartgrid_soc/          Simulator, detector, PCAP, live runner and monitor
tests/                  Automated safety and reproducibility tests
web/                    Local SOC dashboard
run_simulation.py       Offline simulation entry point
web_server.py           Loopback-only dashboard and API
```

## Final submission reminder

Add team names and export the technical report to the format required by the instructor.
The repository includes verified Wireshark and Splunk evidence; Wazuh remains an optional,
unverified alternative because the project requirement is satisfied using Splunk.
