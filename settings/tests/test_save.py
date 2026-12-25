"""Penyimpan dites lewat proses sungguhan, sama seperti dipanggil GUI. Butuh Linux (fcntl)."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

try:
    import fcntl  # noqa: F401
except ImportError:
    raise unittest.SkipTest("fcntl hanya ada di Linux")

from tgsettings import client
from tgsettings.save import EXAM_MODE_DIR

sys.path.insert(0, str(EXAM_MODE_DIR))
from tgexam.security import make_hash  # noqa: E402

RAW = {
    "timer": {"focus_min": 25, "break_screen": True, "catatan": "jangan hilang"},
    "blocklist": {"apps": [], "sites": ["x.com"]},
    "exam": {"allow_apps": ["firefox"], "allow_sites": ["upi.edu"], "duration_min": 60,
             "supervisor_hash": make_hash("pengawas123")},
    "security": {"emergency_hash": "DARURAT"},
}


class Save(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.config, self.exam = self.dir / "config.json", self.dir / "exam.json"
        self.config.write_text(json.dumps(RAW), encoding="utf-8")
        env = mock.patch.dict(os.environ, TOUCHGRASS_CONFIG=str(self.config), TOUCHGRASS_EXAM=str(self.exam))
        env.start()
        self.addCleanup(env.stop)

    def read(self):
        return json.loads(self.config.read_text(encoding="utf-8"))

    def refused(self, patch, code, word):
        ok, message = client.send(patch, code)
        self.assertFalse(ok)
        self.assertIn(word, message)
        self.assertEqual(self.read(), RAW)

    def test_saves_and_keeps_the_rest(self):
        self.config.chmod(0o644)
        ok, message = client.send({"timer": {"focus_min": 1}, "blocklist": {"sites": ["X.com", "a.com"]}})
        self.assertTrue(ok, message)
        expected = {**RAW, "timer": {**RAW["timer"], "focus_min": 1},
                    "blocklist": {"apps": [], "sites": ["x.com", "a.com"]}}
        self.assertEqual(self.read(), expected)
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o644)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["config.json", "config.json.lock"])

    def test_helper_validates_again(self):
        self.refused({"security": {"emergency_hash": ""}}, "", "tidak boleh diubah")
        self.refused({"exam": {"supervisor_hash": ""}}, "pengawas123", "tidak boleh diubah")
        self.refused({"timer": {"focus_min": 0}}, "", "harus angka")

    def test_exam_needs_supervisor_code(self):
        self.refused({"exam": {"duration_min": 90}}, "", "Kode pengawas salah")
        self.refused({"exam": {"duration_min": 90}}, "salah", "Kode pengawas salah")
        ok, message = client.send({"exam": {"duration_min": 90}}, "pengawas123")
        self.assertTrue(ok, message)
        self.assertEqual(self.read()["exam"]["duration_min"], 90)
        self.assertEqual(self.read()["exam"]["supervisor_hash"], RAW["exam"]["supervisor_hash"])

    def test_exam_section_locked_while_running(self):
        for state in (json.dumps({"active": True, "ends_at": time.time() + 600}), json.dumps({"active": True}), "{rusak"):
            self.exam.write_text(state, encoding="utf-8")
            self.refused({"exam": {"duration_min": 90}}, "pengawas123", "Ujian sedang berlangsung")
        self.assertTrue(client.send({"timer": {"focus_min": 2}})[0])  # yang bukan ujian tetap boleh

    def test_finished_exam_does_not_lock(self):
        for state in ({"active": False}, {"active": True, "ends_at": time.time() - 5}):
            self.exam.write_text(json.dumps(state), encoding="utf-8")
            self.assertTrue(client.send({"exam": {"allow_sites": [f"a{len(state)}.com"]}}, "pengawas123")[0])

    def test_corrupt_config_is_never_overwritten(self):
        self.config.write_text("{rusak", encoding="utf-8")
        ok, message = client.send({"timer": {"focus_min": 2}})
        self.assertFalse(ok)
        self.assertIn("tidak bisa dibaca", message)
        self.assertEqual(self.config.read_text(encoding="utf-8"), "{rusak")

    def test_not_json(self):
        done = subprocess.run([sys.executable, "-m", "tgsettings.save"], input="halo", capture_output=True,
                              text=True, cwd=client.ROOT)
        self.assertEqual(done.returncode, 1)
        self.assertIn("bukan JSON", done.stderr)

    def test_settings_password_protects_save(self):
        ok, message = client.send(
            {},
            new_password="ContohUji123!"
        )

        self.assertTrue(ok, message)

        before = self.read()

        self.assertNotEqual(
            before["security"]["settings_password_hash"],
            "ContohUji123!"
        )

        ok, _ = client.send({
            "timer": {"focus_min": 2}
        })

        self.assertFalse(ok)
        self.assertEqual(self.read(), before)

        ok, _ = client.send(
            {"timer": {"focus_min": 2}},
            settings_password="Salah123!"
        )

        self.assertFalse(ok)
        self.assertEqual(self.read(), before)

        ok, message = client.send(
            {"timer": {"focus_min": 2}},
            settings_password="ContohUji123!"
        )

        self.assertTrue(ok, message)
        self.assertEqual(self.read()["timer"]["focus_min"], 2)

    def test_settings_password_change(self):
        ok, message = client.send(
            {},
            new_password="ContohUji123!"
        )

        self.assertTrue(ok, message)

        before = self.read()

        ok, _ = client.send(
            {},
            settings_password="Salah123!",
            new_password="PasswordBaru123!"
        )

        self.assertFalse(ok)
        self.assertEqual(self.read(), before)

        ok, message = client.send(
            {},
            settings_password="ContohUji123!",
            new_password="PasswordBaru123!"
        )

        self.assertTrue(ok, message)

        self.assertFalse(client.send(
            {"timer": {"focus_min": 2}},
            settings_password="ContohUji123!"
        )[0])

        self.assertTrue(client.send(
            {"timer": {"focus_min": 2}},
            settings_password="PasswordBaru123!"
        )[0])

class Pkexec(unittest.TestCase):
    def test_exit_codes(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("TOUCHGRASS_CONFIG", None)
            for code, ok, word in ((0, True, "Tersimpan"), (126, False, "Dibatalkan"), (127, False, "Belum diizinkan"),
                                   (1, False, "alasannya")):
                done = subprocess.CompletedProcess([], code, "", "baris lain\nalasannya\n")
                with mock.patch("subprocess.run", return_value=done) as run:
                    result = client.send({}, "kode-rahasia")
                self.assertEqual(result[0], ok)
                self.assertIn(word, result[1])
                self.assertEqual(run.call_args.args[0], ["pkexec", client.HELPER])  # kode tidak lewat argumen


if __name__ == "__main__":
    unittest.main()
