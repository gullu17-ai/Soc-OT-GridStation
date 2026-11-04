import copy
import unittest

from smartgrid_soc.config import load_config, validate_config


class ConfigTests(unittest.TestCase):
    def test_default_config_is_safe_offline_lab(self):
        config = load_config()
        self.assertEqual(config["network"]["mode"], "offline-pcap")
        self.assertTrue(config["network"]["lab_cidr"].startswith("10."))

    def test_rejects_live_mode(self):
        config = copy.deepcopy(load_config())
        config["network"]["mode"] = "live"
        with self.assertRaisesRegex(ValueError, "offline-pcap"):
            validate_config(config)


if __name__ == "__main__":
    unittest.main()
