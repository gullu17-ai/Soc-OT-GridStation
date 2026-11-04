# SIEM Ingestion and Investigation

Choose either Splunk or Wazuh. The local detector is a reproducible reference, not a
replacement for demonstrating the selected SIEM.

## Splunk

1. Create indexes named `smartgrid_events` and `smartgrid_detections`.
2. Copy `siem/splunk/props.conf` into an app's `local` directory.
3. Copy `siem/splunk/inputs.conf`, replace `/ABSOLUTE/PATH/TO/SOC_Project`, and restart
   the relevant Splunk component.
4. Run the validation and detection searches from `siem/splunk/searches.spl`.
5. Import `siem/splunk/dashboard.xml` as a Classic XML dashboard.
6. Save the three scenario searches as alerts if required by the marking rubric.

For one-time manual upload, use Splunk's existing `_json` source type. Upload
`events.jsonl` to `smartgrid_events` and `detections.jsonl` to
`smartgrid_detections`. Do not replace the built-in `_json` source type. Set the search
time range to **All time** before running the supplied searches.

## Wazuh

1. Replace the absolute path in `siem/wazuh/ossec-snippet.xml` and add its `<localfile>`
   block to the manager configuration.
2. Install `siem/wazuh/rules.xml` as a local rules file. The events are native JSON, so
   Wazuh's JSON decoder handles fields; `decoder.xml` is included for installations that
   route files through a named prematch decoder.
3. Validate configuration with the manager's rule-test tool before restart.
4. Restart the manager/agent and search for rule IDs `110101`, `110102`, and `110103`.
5. Build dashboard panels for rule count, severity, scenario, source IP, and event timeline.

## Expected results

The local reference detector should report all three attack scenarios. The unusual
telemetry event produces two alerts because voltage and demand violate separate rules.
Exact Splunk/Wazuh event counts depend on whether both raw events and precomputed
detections are ingested; avoid double-counting them in one panel.

## Screenshot checklist

- Data ingestion/source configuration.
- One search result for each required attack.
- Alert/rule detail showing severity and source/destination context.
- Dashboard overview with timeline and alerts by rule.
- Normal-event search demonstrating comparison data.

The included screenshots verify the Splunk Enterprise workflow. Wazuh deployment remains
environment-specific and unverified until run on a Wazuh manager.
