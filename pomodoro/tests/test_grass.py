import json
import tempfile
import unittest
from pathlib import Path

from tgpomodoro.config import load_break_screen_enabled
from tgpomodoro.grass_model import BLADE_COUNT, blades, progress, stage_text


class ProgressTest(unittest.TestCase):
    def test_batas(self):
        self.assertEqual(progress(0, 4), 0.0)
        self.assertEqual(progress(2, 4), 0.5)
        self.assertEqual(progress(4, 4), 1.0)
        self.assertEqual(progress(9, 4), 1.0)   # lewat target tetap penuh
        self.assertEqual(progress(3, 0), 0.0)   # target tidak valid
        self.assertEqual(progress(-1, 4), 0.0)


class BladesTest(unittest.TestCase):
    def test_makin_banyak_sesi_makin_rimbun_dan_tinggi(self):
        kosong, separuh, penuh = blades(0.0), blades(0.5), blades(1.0)
        self.assertGreater(len(kosong), 0)                 # selalu ada tunas kecil
        self.assertLess(len(kosong), len(separuh))
        self.assertLess(len(separuh), len(penuh))
        self.assertEqual(len(penuh), BLADE_COUNT)
        avg = lambda bs: sum(b.height for b in bs) / len(bs)
        self.assertLess(avg(kosong), avg(penuh))

    def test_posisi_tetap_dan_nilai_dalam_batas(self):
        self.assertEqual(blades(0.7), blades(0.7))
        for b in blades(1.0):
            self.assertTrue(0.0 <= b.x <= 1.0)
            self.assertTrue(0.0 < b.height <= 1.0)
            self.assertTrue(-1.0 <= b.lean <= 1.0)
            self.assertIn(b.shade, (0, 1, 2))

    def test_progres_di_luar_batas_dipotong(self):
        self.assertEqual(blades(5.0), blades(1.0))
        self.assertEqual(blades(-1.0), blades(0.0))


class StageTextTest(unittest.TestCase):
    def test_tiap_tahap(self):
        self.assertIn("Belum ada sesi", stage_text(0, 4))
        self.assertIn("Tunas pertama", stage_text(1, 4))
        self.assertIn("2 dari 4", stage_text(2, 4))
        self.assertIn("rimbun", stage_text(4, 4))
        self.assertIn("6 sesi", stage_text(6, 4))


class BreakScreenSwitchTest(unittest.TestCase):
    def _cfg(self, data):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        tmp.write(data if isinstance(data, str) else json.dumps(data))
        tmp.close()
        self.addCleanup(Path(tmp.name).unlink)
        return tmp.name

    def test_bawaan_aktif(self):
        self.assertTrue(load_break_screen_enabled(self._cfg({"timer": {"focus_min": 25}})))
        self.assertTrue(load_break_screen_enabled("/tidak/ada/config.json"))
        self.assertTrue(load_break_screen_enabled(self._cfg("{rusak")))

    def test_dimatikan_hanya_dengan_false(self):
        self.assertFalse(load_break_screen_enabled(self._cfg({"timer": {"break_screen": False}})))
        self.assertTrue(load_break_screen_enabled(self._cfg({"timer": {"break_screen": 0}})))
        self.assertTrue(load_break_screen_enabled(self._cfg({"timer": {"break_screen": True}})))


if __name__ == "__main__":
    unittest.main()
