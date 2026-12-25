import subprocess
import unittest
import wave
from unittest import mock

from tgpomodoro import notify


class NotifyTest(unittest.TestCase):
    def test_perintah_tidak_ada_tidak_error(self):
        with mock.patch("shutil.which", return_value=None), mock.patch("subprocess.Popen") as popen:
            self.assertFalse(notify.notify("Waktunya istirahat"))
            self.assertFalse(notify.play_sound("focus_started"))
            popen.assert_not_called()

    def test_perintah_dijalankan(self):
        with mock.patch("shutil.which", return_value="/usr/bin/x"), mock.patch("subprocess.Popen") as popen:
            self.assertTrue(notify.notify("Waktunya istirahat"))
            self.assertIn("Waktunya istirahat", popen.call_args[0][0])

    def test_tiap_sesi_punya_bunyi_sendiri(self):
        dipakai = []
        with mock.patch("shutil.which", return_value="/usr/bin/x"), mock.patch("threading.Thread") as thread:
            for event in ("focus_started", "short_break_started", "long_break_started"):
                self.assertTrue(notify.play_sound(event))
                players, file = thread.call_args.kwargs["args"]
                self.assertEqual(players[0], ["pw-play"])
                with wave.open(file) as f:
                    self.assertGreater(f.getnframes() / f.getframerate(), 2)
                dipakai.append(file)
            self.assertFalse(notify.play_sound("stopped"))
        self.assertEqual(len(set(dipakai)), 3)

    def test_pemutar_gagal_lanjut_ke_berikutnya(self):
        hasil = [OSError("x"), subprocess.CompletedProcess([], 1), subprocess.CompletedProcess([], 0)]
        with mock.patch("subprocess.run", side_effect=hasil) as run, self.assertLogs(notify.log, "WARNING"):
            self.assertTrue(notify._play_first_working([["a"], ["b"], ["c"], ["d"]], "x.wav"))
        self.assertEqual([c.args[0] for c in run.call_args_list], [["a", "x.wav"], ["b", "x.wav"], ["c", "x.wav"]])

    def test_gagal_jalan_tidak_error(self):
        with mock.patch("shutil.which", return_value="/usr/bin/x"), mock.patch("subprocess.Popen", side_effect=OSError("x")):
            self.assertFalse(notify.notify("x"))


if __name__ == "__main__":
    unittest.main()
