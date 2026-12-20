import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from tgpomodoro.stats import StudyStats, Summary


class StatsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "sub" / "stats.json"
        self.stats = StudyStats(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_kosong(self):
        self.assertEqual(self.stats.today(date(2026, 12, 9)), Summary(0, 0))
        self.assertEqual(self.stats.week(date(2026, 12, 9)), Summary(0, 0))

    def test_hari_ini_dan_minggu_ini(self):
        # 9 Des 2026 = Rabu; minggu ini = Sen 7 s/d Min 13 Des
        self.stats.record_focus_session(25, datetime(2026, 12, 9, 8, 0))
        self.stats.record_focus_session(25, datetime(2026, 12, 9, 9, 0))
        self.stats.record_focus_session(25, datetime(2026, 12, 7, 10, 0))   # Senin, minggu ini
        self.stats.record_focus_session(25, datetime(2026, 12, 6, 10, 0))   # Minggu lalu
        today = date(2026, 12, 9)
        self.assertEqual(self.stats.today(today), Summary(2, 50))
        self.assertEqual(self.stats.week(today), Summary(3, 75))

    def test_tersimpan_antar_instance(self):
        self.stats.record_focus_session(25, datetime(2026, 12, 9))
        again = StudyStats(self.path)
        self.assertEqual(again.today(date(2026, 12, 9)), Summary(1, 25))

    def test_file_rusak_dipindah_dan_mulai_baru(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{rusak")
        self.assertEqual(self.stats.today(date(2026, 12, 9)), Summary(0, 0))
        self.assertTrue(self.path.with_name("stats.json.bak").exists())
        self.stats.record_focus_session(25, datetime(2026, 12, 9))
        self.assertEqual(self.stats.today(date(2026, 12, 9)), Summary(1, 25))


if __name__ == "__main__":
    unittest.main()
