# Smart Grid SOC Runbook

This runbook covers clean installation, operation, evidence generation, live-lab recovery
and common failures.

## 1. Clean offline setup

```bash
git clone git@github.com:gullu17-ai/Soc-OT-GridStation.git
cd Soc-OT-GridStation
python3 --version
./scripts/run_demo.sh
```

Python 3.10 or newer is required. No `pip install` step is needed.

## 2. Regenerate deterministic evidence

```bash
rm -rf evidence/latest
python3 run_simulation.py --output evidence/latest
python3 -m unittest discover -s tests -v
```

## 3. Start and stop the dashboard

```bash
./scripts/run_dashboard.sh
```

Open <http://127.0.0.1:8080>. Stop with `Ctrl+C`. If port 8080 is occupied, use
`./scripts/run_dashboard.sh 8081`.

## 4. Configure the isolated network

Use two VM adapters: a management adapter for SSH/downloads and a separate isolated OT
adapter shared only by Kali and Ubuntu. Do not put a default route on the OT adapter.

```bash
sudo ip address add 10.20.0.20/16 dev eth1
ip -brief address show eth1
```

Ubuntu must use `10.20.10.10/16` on the same isolated virtual switch.

## 5. Install or repair the Ubuntu OT VM

```bash
scp -r deployment/ot_vm ot@VM_MANAGEMENT_IP:~/
ssh ot@VM_MANAGEMENT_IP
cd ~/ot_vm
sudo ./install.sh
```

Service checks:

```bash
systemctl is-active smart-grid-process.service
systemctl --no-pager status smart-grid-process.service
sudo journalctl -u smart-grid-process.service -n 100 --no-pager
sudo docker ps --filter name=fuxa
ss -lnt | grep -E ':(1881|5020)\b'
```

Restart components:

```bash
sudo systemctl restart smart-grid-process.service
sudo docker restart fuxa
```

Reapply an updated FUXA project:

```bash
python3 /opt/smart-grid/fuxa/configure_fuxa.py --url http://127.0.0.1:1881
```

## 6. Validate connectivity from Kali

```bash
ping -c 2 10.20.10.10
timeout 3 bash -c '</dev/tcp/10.20.10.10/5020'
curl -fsS http://10.20.10.10:1881/api/version
curl -fsS http://127.0.0.1:8080/api/live/status | python3 -m json.tool
```

## 7. Run a live demonstration

1. Open FUXA at `http://10.20.10.10:1881`.
2. Open the SOC dashboard at `http://127.0.0.1:8080`.
3. Start Wireshark on Kali `eth1` with capture filter `tcp port 5020`.
4. Open the dashboard **Live lab** page and press **Run live attacks** once.
5. Observe the 25-second countdown and FUXA warning.
6. Wait for automatic recovery before starting another run.
7. Download the evidence ZIP.

Expected attack state:

| Field | Value |
|---|---:|
| Voltage | 400.0 V |
| Frequency | 47.50 Hz |
| Demand | 999.0 kW |
| Current | 24.98 A |
| Alarm | 1 |
| Telemetry mode | 1 |

Expected recovery: telemetry mode `0`, alarm `0`, and voltage setpoint `230.0 V`.

## 8. Validate live evidence

```bash
find evidence/live/latest -maxdepth 1 -type f -printf '%f %s bytes\n' | sort
python3 -m json.tool evidence/live/latest/run_metadata.json
unzip -l evidence/live/latest/smart-grid-live-evidence.zip
```

Reject and rerun a capture if `smart_grid_live.pcap` is only 24 bytes or if the ZIP is
missing. A 24-byte PCAP contains only its global header and no packets.

## 9. Wireshark workflow

```bash
wireshark evidence/latest/smart_grid_traffic.pcap
```

Capture approved traffic, all three attacks, Protocol Hierarchy and IPv4 Conversations.
Record the filter and matching packet count beside every screenshot.

## 10. Splunk workflow

1. Create indexes `smartgrid_events` and `smartgrid_detections`.
2. Replace `/ABSOLUTE/PATH/TO/SOC_Project` in `siem/splunk/inputs.conf`.
3. Install `inputs.conf` and `props.conf` under an app's `local/` directory.
4. Run every query in `siem/splunk/searches.spl`.
5. Import `siem/splunk/dashboard.xml` as a Classic XML dashboard.
6. Capture ingestion, each attack result and the final dashboard.

For one-time upload, select Splunk's existing `_json` source type. Upload
`evidence/latest/events.jsonl` to `smartgrid_events` and
`evidence/latest/detections.jsonl` to `smartgrid_detections`. Do not replace the built-in
source type. Set the time range to **All time**.

## 11. Wazuh workflow

1. Replace the path in `siem/wazuh/ossec-snippet.xml`.
2. Add the `<localfile>` entry to the manager or agent configuration.
3. Install `siem/wazuh/rules.xml` as local rules.
4. Test events with the Wazuh rule-testing utility.
5. Restart the relevant Wazuh service.
6. Search for rule IDs `110101`, `110102` and `110103`.
7. Build panels for rule count, severity, scenario, source IP and timeline.

## 12. Troubleshooting

### Modbus endpoint unavailable

- Confirm the Ubuntu VM is powered on.
- Reapply `10.20.0.20/16` to Kali after reboot.
- Confirm Ubuntu still owns `10.20.10.10/16`.
- Check the process service and TCP/5020 listener.
- Confirm both OT adapters use the same isolated virtual switch.

### FUXA opens but values do not change

- Check `smart-grid-process.service`.
- Confirm FUXA uses `127.0.0.1:5020`, unit ID 1.
- Restart FUXA and reapply `configure_fuxa.py`.
- Hard-refresh the browser after project changes.

### Live attack produces incomplete evidence

- Confirm Kali has source address `10.20.0.20`.
- Confirm `tcpdump` and capture permission.
- Delete incomplete `evidence/live/latest/` and rerun after connectivity is fixed.

### Dashboard reports old data

- Restart `scripts/run_dashboard.sh` after Python changes.
- Hard-refresh after HTML, JavaScript or CSS changes.
- Generated live evidence is local and excluded from Git.
