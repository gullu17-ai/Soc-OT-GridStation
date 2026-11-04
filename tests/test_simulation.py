import csv
import json
import tempfile
import unittest
from pathlib import Path

from smartgrid_soc.config import load_config
from smartgrid_soc.simulator import run


class SimulationTests(unittest.TestCase):
    def test_complete_run_is_reproducible_and_labeled(self):
        config = load_config()
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            first_metrics = run(config, first)
            second_metrics = run(config, second)
            self.assertEqual(first_metrics, second_metrics)
            self.assertEqual((Path(first) / "sha256_manifest.json").read_text(),
                             (Path(second) / "sha256_manifest.json").read_text())
            self.assertEqual(first_metrics["detected_scenarios"], [
                "attack_abnormal_communication",
                "attack_unauthorized_configuration",
                "attack_unusual_telemetry",
            ])
            self.assertEqual(first_metrics["attack_event_recall"], 1.0)

            with (Path(first) / "ground_truth_labels.csv").open() as source:
                labels = list(csv.DictReader(source))
            events = [json.loads(line) for line in
                      (Path(first) / "events.jsonl").read_text().splitlines()]
            self.assertEqual(len(labels), len(events))
            self.assertGreater(sum(row["class"] == "normal" for row in labels), 30)


if __name__ == "__main__":
    unittest.main()
