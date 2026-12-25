import unittest

from tgpomodoro.config import TimerConfig
from tgpomodoro.engine import Snapshot
from tgpomodoro.view_model import build_view, format_time

CFG = TimerConfig(25, 5, 15, 4)


def snap(state, phase, remaining, rnd):
    return Snapshot(state=state, phase=phase, remaining_sec=remaining, round=rnd)


class ViewModelTest(unittest.TestCase):
    def test_format_time(self):
        self.assertEqual(format_time(1500), "25:00")
        self.assertEqual(format_time(65), "01:05")
        self.assertEqual(format_time(0), "00:00")
        self.assertEqual(format_time(-3), "00:00")
        self.assertEqual(format_time(6000), "100:00")

    def test_idle_tampilkan_durasi_fokus_dari_config(self):
        v = build_view(snap("idle", "idle", 0, 1), TimerConfig(50, 5, 15, 4))
        self.assertEqual((v.title, v.time_text, v.main_text), ("Siap", "50:00", "Mulai"))
        self.assertTrue(v.main_primary)
        self.assertFalse(v.show_stop)

    def test_fokus(self):
        v = build_view(snap("focus", "focus", 1122, 2), CFG)
        self.assertEqual((v.title, v.time_text, v.round_text), ("Fokus", "18:42", "Putaran 2 dari 4"))
        self.assertEqual(v.main_text, "Jeda")
        self.assertFalse(v.main_primary)
        self.assertTrue(v.show_stop)

    def test_dijeda(self):
        v = build_view(snap("paused", "focus", 1122, 2), CFG)
        self.assertEqual((v.title, v.main_text), ("Fokus (dijeda)", "Lanjut"))
        self.assertTrue(v.main_primary)

    def test_istirahat(self):
        v = build_view(snap("break", "short_break", 250, 2), CFG)
        self.assertEqual((v.title, v.time_text, v.main_text), ("Istirahat", "04:10", "Jeda"))
        long_ = build_view(snap("break", "long_break", 900, 4), CFG)
        self.assertEqual(long_.title, "Istirahat")

    def test_warna_berbeda_tiap_kondisi(self):
        colors = {
            build_view(snap(s, p, 10, 1), CFG).color
            for s, p in (("idle", "idle"), ("focus", "focus"), ("paused", "focus"), ("break", "short_break"))
        }
        self.assertEqual(len(colors), 4)

    def test_putaran_tidak_melebihi_total_saat_config_diperkecil(self):
        v = build_view(snap("focus", "focus", 100, 4), TimerConfig(25, 5, 15, 3))
        self.assertEqual(v.round_text, "Putaran 4 dari 4")


if __name__ == "__main__":
    unittest.main()
