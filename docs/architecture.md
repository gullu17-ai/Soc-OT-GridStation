# Architecture and Data Flow

## Design goals

The laboratory separates generation, evidence, and detection. It is deterministic for
repeatable demonstrations, creates only private-address synthetic traffic, and never
transmits a packet. The same event IDs support evidence correlation across files.

```mermaid
flowchart TB
  subgraph Field[Field zone - simulated]
    M1[METER-001]
    M2[METER-002]
    M3[METER-003]
    M4[METER-004]
  end
  subgraph Station[Substation zone - simulated]
    SA[SUBSTATION-A / Modbus unit 1]
    SB[SUBSTATION-B / Modbus unit 2]
  end
  subgraph Control[Operations zone - simulated]
    GM[GRID-MGMT-01]
  end
  subgraph Evidence[Evidence and SOC]
    PCAP[(smart_grid_traffic.pcap)]
    LOG[(events.jsonl)]
    GT[(ground_truth_labels.csv)]
    DET[Local detector]
    SIEM[Splunk or Wazuh]
  end

  M1 & M2 & M3 & M4 -->|SG-Telemetry/JSON over UDP 20000| GM
  GM -->|Modbus/TCP 502 reads| SA & SB
  Field -. prohibited direct path .-> Station
  Control --> LOG
  Field --> LOG
  Station --> LOG
  Field & Station & Control --> PCAP
  LOG --> DET --> SIEM
  LOG --> SIEM
  LOG --> GT
```

## Assets and trust rules

| Zone | Assets | Allowed behavior |
|---|---|---|
| Operations | `GRID-MGMT-01` (`10.20.0.10`) | Read substation registers; receive telemetry |
| Substation | `SUBSTATION-A/B` (`10.20.10.10/11`) | Respond to approved management polling |
| Meter | `METER-001..004` (`10.20.20.1..4`) | Send bounded telemetry to management |
| Test attack | `.20.50`, `.30.66` | Appear only during labeled attack scenarios |

The core invariant is that only the management host may initiate Modbus traffic to a
substation. Meter telemetry must remain within 207–253 V and 0–25 kW.

## Evidence pipeline

1. `Simulation` creates seeded readings and attack events.
2. Each event receives a timestamp, event ID, scenario, and ground-truth class.
3. Network events become valid Ethernet/IPv4/TCP or UDP records in a classic PCAP.
4. JSONL events are evaluated by five deterministic rule IDs (`SG001`–`SG005`).
5. SHA-256 hashes make accidental post-run evidence changes visible.

## Safety controls

- `config.py` rejects any mode except `offline-pcap`.
- All configured asset addresses must be unique and inside a private CIDR.
- The simulator imports no socket API and sends no live traffic.
- Tests confirm the safe mode and reproducible output.
