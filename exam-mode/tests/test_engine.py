"""Aturan Zen Mode: mulai, waktu habis, dan berhenti sebelum waktunya. Butuh Linux (fcntl)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    import fcntl  # noqa: F401
except ImportError:
    raise unittest.SkipTest("fcntl hanya ada di Linux")

from tgexam import cli
from tgexam.engine import GIVE_UP_WAIT_SEC, ExamEngine
from tgexam.storage import ExamError

CONFIG = {"exam": {"allow_apps": ["firefox", "mousepad"], "allow_sites": ["upi.edu"], "duration_min": 60},
          "blocklist": {"sites": ["x.com"]}}


class ZenCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.config, self.status = Path(folder.name) / "config.json", Path(folder.name) / "exam.json"
        self.config.write_text(json.dumps(CONFIG), encoding="utf-8")
        self.now = 1_000_000.4

    def engine(self):
        return ExamEngine(self.config, self.status, clock=lambda: self.now)


class StartAndExpire(ZenCase):
    def test_mulai_tanpa_kode_dan_selesai_sendiri(self):
        self.engine().start()
        self.assertEqual(self.engine().status()["remaining_sec"], 3600)  # durasi dari config
        self.now += 3599
        state = self.engine().status()  # objek baru: sama seperti jendela dibuka ulang atau laptop restart
        self.assertEqual((state["active"], state["remaining_sec"]), (True, 1))
        self.assertEqual((state["allow_apps"], state["allow_sites"]), (("firefox", "mousepad"), ("upi.edu",)))
        self.now += 1
        self.assertFalse(self.engine().current().active)
        self.engine().refresh()
        saved = json.loads(self.status.read_text(encoding="utf-8"))
        self.assertEqual((saved["active"], saved["end_reason"]), (False, "expired"))

    def test_durasi_dipilih_saat_mulai(self):
        self.assertEqual(self.engine().start(1).duration_min, 1)
        self.assertEqual(self.engine().status()["remaining_sec"], 60)
        self.assertEqual(json.loads(self.config.read_text(encoding="utf-8")), CONFIG)  # config tidak ikut berubah

    def test_durasi_di_luar_batas_ditolak(self):
        for minutes in (0, -1, 1441, 1.5, "5", True):
            with self.assertRaises(ExamError, msg=repr(minutes)):
                self.engine().start(minutes)
        self.assertFalse(self.status.exists())

    def test_mulai_dua_kali_tidak_mengulang_waktu(self):
        self.engine().start(10)
        self.now += 60
        with self.assertRaises(ExamError):
            self.engine().start(10)
        self.assertEqual(self.engine().status()["remaining_sec"], 540)

    def test_status_rusak_dilaporkan(self):
        self.status.write_text("{rusak", encoding="utf-8")
        for call in (self.engine().current, self.engine().start):
            with self.assertRaises(ExamError):
                call()
        self.assertEqual(self.status.read_text(encoding="utf-8"), "{rusak")


class Stop(ZenCase):
    def test_kalimat_harus_benar(self):
        self.engine().start(10)
        for phrase in ("", "menyerah", "saya tidak menyerah"):
            with self.assertRaises(ExamError):
                self.engine().stop(phrase)
        self.assertTrue(self.engine().current().active)
        self.engine().stop("  Saya  menyerah ")
        state = self.engine().status()
        self.assertEqual((state["active"], state["end_reason"], state["remaining_sec"]), (False, "stopped", 0))
        self.engine().start(5)  # bisa langsung mulai lagi

    def test_tidak_ada_yang_dihentikan(self):
        with self.assertRaises(ExamError):
            self.engine().stop("saya menyerah")

    def test_cli_menunggu_dulu(self):
        self.engine().start(10)
        order = []
        with mock.patch.object(cli, "ExamEngine", self.engine), mock.patch("builtins.print"), \
             mock.patch.object(cli.time, "sleep", side_effect=order.append), \
             mock.patch("builtins.input", side_effect=lambda _text: order.append("tanya") or "saya menyerah"):
            self.assertEqual(cli.main(["stop"]), 0)
        self.assertEqual(order, [GIVE_UP_WAIT_SEC, "tanya"])
        self.assertFalse(self.engine().current().active)


class Configure(ZenCase):
    def test_tanpa_kode_kecuali_sedang_berjalan(self):
        self.engine().configure(minutes=30, sites=["Wikipedia.org"])
        saved = json.loads(self.config.read_text(encoding="utf-8"))
        self.assertEqual(saved["exam"], {**CONFIG["exam"], "duration_min": 30, "allow_sites": ["wikipedia.org"]})
        self.assertEqual(saved["blocklist"], CONFIG["blocklist"])
        self.engine().start(10)
        with self.assertRaises(ExamError):
            self.engine().configure(minutes=60)
        self.now += 600
        self.engine().configure(minutes=60)


if __name__ == "__main__":
    unittest.main()
