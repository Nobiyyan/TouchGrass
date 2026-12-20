import json
import tempfile
import unittest
from pathlib import Path

from tgpomodoro.config import TimerConfig, load_timer_config


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "config.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_file_hilang_pakai_bawaan(self):
        self.assertEqual(load_timer_config(self.path), TimerConfig(25, 5, 15, 4))

    def test_nilai_dibaca_dari_section_timer(self):
        self.path.write_text(json.dumps({"timer": {"focus_min": 50, "short_break_min": 10, "long_break_min": 30, "rounds": 3}}))
        self.assertEqual(load_timer_config(self.path), TimerConfig(50, 10, 30, 3))

    def test_sebagian_kosong_pakai_bawaan(self):
        self.path.write_text(json.dumps({"timer": {"focus_min": 40}}))
        self.assertEqual(load_timer_config(self.path), TimerConfig(40, 5, 15, 4))

    def test_nilai_tidak_valid_pakai_bawaan(self):
        self.path.write_text(json.dumps({"timer": {"focus_min": 0, "short_break_min": -1, "long_break_min": "15", "rounds": True}}))
        self.assertEqual(load_timer_config(self.path), TimerConfig())

    def test_json_rusak_pakai_bawaan(self):
        self.path.write_text("{bukan json")
        self.assertEqual(load_timer_config(self.path), TimerConfig())

    def test_section_lain_diabaikan(self):
        self.path.write_text(json.dumps({"blocklist": {"apps": ["x"]}}))
        self.assertEqual(load_timer_config(self.path), TimerConfig())


if __name__ == "__main__":
    unittest.main()
