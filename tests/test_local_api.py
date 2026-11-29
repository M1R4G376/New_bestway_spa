import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).parents[1] / "custom_components/new_bestway_spa/local_api.py"
SPEC = importlib.util.spec_from_file_location("bestway_local_api", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)
BestwayLocalAPI = MODULE.BestwayLocalAPI


class HydrojetProPacketTests(unittest.TestCase):
    def setUp(self):
        self.api = BestwayLocalAPI({"mac": "001122334455"})

    def test_packet_v4_status_mapping(self):
        raw = bytearray(45)
        raw[0] = 0b00000111  # power, Celsius, lock
        raw[1] = 38          # target temperature
        raw[2] = 2           # heater phase
        raw[3] = 3           # filter phase
        raw[4] = 40          # bubble level L1
        raw[5] = 1           # hydrojet on
        raw[38] = 35         # water temperature
        raw[41:45] = (1 << 2).to_bytes(4, "little")

        status = self.api._normalise(bytes(raw))

        self.assertEqual(status["power_state"], 1)
        self.assertEqual(status["temperature_unit"], 1)
        self.assertEqual(status["locked"], 1)
        self.assertEqual(status["temperature_setting"], 38)
        self.assertEqual(status["heater_state"], 2)
        self.assertEqual(status["filter_state"], 3)
        self.assertEqual(status["wave_state"], 40)
        self.assertEqual(status["hydrojet_state"], 1)
        self.assertEqual(status["water_temperature"], 35)
        self.assertEqual(status["warning"], "E03")

    def test_status_rejects_truncated_datapoint(self):
        with self.assertRaises(Exception):
            self.api._normalise(bytes(44))

    def test_temperature_and_boolean_encoding(self):
        raw = bytearray(45)
        raw[0] = 0b00000010  # Celsius
        attr, values = self.api._encode_value("temperature_setting", 39, raw)
        self.assertEqual(attr, 8)
        self.assertEqual(values[1], 39)

        attr, values = self.api._encode_value("hydrojet_state", 1, raw)
        self.assertEqual(attr, 12)
        self.assertEqual(values[5], 1)

    def test_bubble_switch_on_uses_full_level(self):
        raw = bytes(45)
        attr, values = self.api._encode_value("wave_state", 1, raw)
        self.assertEqual(attr, 11)
        self.assertEqual(values[4], 100)

    def test_bubble_select_level_is_preserved(self):
        raw = bytes(45)
        _, level_1 = self.api._encode_value("wave_state", 40, raw)
        _, level_2 = self.api._encode_value("wave_state", 100, raw)
        self.assertEqual(level_1[4], 40)
        self.assertEqual(level_2[4], 100)

    def test_verification_requires_expected_temperature(self):
        status = {"temperature_setting": 38}
        self.assertTrue(self.api._verify("temperature_setting", 38, status))
        self.assertFalse(self.api._verify("temperature_setting", 39, status))

    def test_bubble_readback_verifies_exact_level(self):
        self.assertTrue(self.api._verify("wave_state", 40, {"wave_state": 40}))
        self.assertFalse(self.api._verify("wave_state", 40, {"wave_state": 100}))
        self.assertTrue(self.api._verify("wave_state", 1, {"wave_state": 100}))

    def test_state_verification_accepts_active_filter_phases_and_exact_bubble_levels(self):
        for phase in (1, 2, 3):
            self.assertTrue(self.api._verify("filter_state", 1, {"filter_state": phase}))
        self.assertFalse(self.api._verify("filter_state", 0, {"filter_state": 1}))
        self.assertTrue(self.api._verify("wave_state", 40, {"wave_state": 40}))
        self.assertFalse(self.api._verify("wave_state", 40, {"wave_state": 100}))
        self.assertTrue(self.api._verify("wave_state", 1, {"wave_state": 100}))

    def test_frame_contains_gizwits_header_and_command(self):
        frame = self.api._frame(0x0006)
        self.assertEqual(frame[:4], b"\x00\x00\x00\x03")
        self.assertIn(b"\x00\x06", frame)


if __name__ == "__main__":
    unittest.main()
