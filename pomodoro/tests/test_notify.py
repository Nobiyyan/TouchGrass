import unittest
from unittest import mock

from tgpomodoro import notify


class NotifyTest(unittest.TestCase):
    def test_perintah_tidak_ada_tidak_error(self):
        with mock.patch("shutil.which", return_value=None), mock.patch("subprocess.Popen") as popen:
            self.assertFalse(notify.notify("Waktunya istirahat"))
            self.assertFalse(notify.play_sound())
            popen.assert_not_called()

    def test_perintah_dijalankan(self):
        with mock.patch("shutil.which", return_value="/usr/bin/x"), mock.patch("subprocess.Popen") as popen:
            self.assertTrue(notify.notify("Waktunya istirahat"))
            self.assertIn("Waktunya istirahat", popen.call_args[0][0])
            self.assertTrue(notify.play_sound())
            self.assertEqual(popen.call_args[0][0][0], "canberra-gtk-play")

    def test_gagal_jalan_tidak_error(self):
        with mock.patch("shutil.which", return_value="/usr/bin/x"), mock.patch("subprocess.Popen", side_effect=OSError("x")):
            self.assertFalse(notify.notify("x"))


if __name__ == "__main__":
    unittest.main()
