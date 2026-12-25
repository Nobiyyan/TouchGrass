import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tgexam import enforce


class ExecNameTest(unittest.TestCase):
    def test_perintah_biasa(self):
        self.assertEqual(enforce.exec_name("mousepad %U"), "mousepad")

    def test_snap_dengan_env(self):
        line = "env BAMF_DESKTOP_FILE_HINT=/var/lib/snapd/desktop/applications/firefox_firefox.desktop /snap/bin/firefox %u"
        self.assertEqual(enforce.exec_name(line), "firefox")

    def test_path_lengkap(self):
        self.assertEqual(enforce.exec_name("/usr/bin/xfce4-terminal"), "xfce4-terminal")


class MenuAppsTest(unittest.TestCase):
    def _desktop(self, d, name, exec_line, extra=""):
        (d / f"{name}.desktop").write_text(
            f"[Desktop Entry]\nType=Application\nName={name}\nExec={exec_line}\n{extra}"
            "[Desktop Action new]\nExec=lain --new\n",
            encoding="utf-8",
        )

    def test_baca_menu_dan_lewati_pembungkus(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            self._desktop(d, "terminal", "xfce4-terminal")
            self._desktop(d, "firefox", "env A=1 /snap/bin/firefox %u")
            self._desktop(d, "pomodoro", "python3 /opt/touchgrass/pomodoro/run_gui.py")
            self._desktop(d, "skrip", "sh -c 'echo hi'")
            apps = enforce.menu_apps([d, Path(tmp) / "tidak-ada"])
        self.assertEqual(apps, {"xfce4-terminal", "firefox"})


class BlockedNamesTest(unittest.TestCase):
    def test_allowlist_dan_bagian_desktop_tidak_ditutup(self):
        apps = {"firefox", "mousepad", "xfce4-terminal", "thunar", "xfce4-panel", "soffice", "thunderbird"}
        blocked = enforce.blocked_names(["firefox", "mousepad", "libreoffice"], apps=apps)
        self.assertEqual(blocked, {"xfce4-terminal", "soffice", "thunderbird"})

    def test_alias_libreoffice(self):
        self.assertIn("soffice.bin", enforce.allowed_names(["libreoffice"]))

    def test_nama_dipotong_15_karakter_seperti_kernel(self):
        blocked = enforce.blocked_names([], apps={"xfce4-settings-manager"})
        self.assertEqual(blocked, {"xfce4-settings-"})


class SitePolicyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "firefox" / "policies" / "policies.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_pasang_lalu_cabut(self):
        self.assertTrue(enforce.apply_site_policy(["upi.edu"], self.path))
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["policies"]["WebsiteFilter"],
                         {"Block": ["<all_urls>"], "Exceptions": ["*://*.upi.edu/*"]})
        self.assertFalse(enforce.apply_site_policy(["upi.edu"], self.path))  # tidak ditulis ulang
        self.assertTrue(enforce.remove_site_policy(self.path))
        self.assertNotIn("WebsiteFilter", json.loads(self.path.read_text(encoding="utf-8"))["policies"])
        self.assertFalse(enforce.remove_site_policy(self.path))

    def test_kebijakan_lain_dipertahankan(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text('{"policies": {"DisableTelemetry": true}}', encoding="utf-8")
        enforce.apply_site_policy(["upi.edu"], self.path)
        enforce.remove_site_policy(self.path)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")),
                         {"policies": {"DisableTelemetry": True}})

    def test_file_rusak_dibuat_ulang(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{rusak", encoding="utf-8")
        self.assertTrue(enforce.apply_site_policy(["upi.edu"], self.path))

    def test_cabut_saat_file_tidak_ada(self):
        self.assertFalse(enforce.remove_site_policy(self.path))


class EnforceOnceTest(unittest.TestCase):
    def _engine(self, **state):
        base = dict(active=False, emergency_override=False, allow_apps=(), allow_sites=())
        base.update(state)
        return SimpleNamespace(current=lambda: SimpleNamespace(**base))

    def test_ujian_aktif(self):
        with mock.patch.object(enforce, "apply_site_policy", return_value=True) as apply_, \
             mock.patch.object(enforce, "kill_matching", return_value=[]) as kill, \
             mock.patch.object(enforce, "blocked_names", return_value={"xfce4-terminal"}):
            self.assertTrue(enforce.enforce_once(self._engine(active=True, allow_sites=("upi.edu",))))
        apply_.assert_called_once_with(("upi.edu",))
        kill.assert_any_call({"firefox"})  # Firefox ditutup sekali supaya kebijakan berlaku
        kill.assert_any_call({"xfce4-terminal"})

    def test_override_darurat_melepas_semua(self):
        with mock.patch.object(enforce, "remove_site_policy", return_value=True) as remove, \
             mock.patch.object(enforce, "kill_matching") as kill:
            self.assertFalse(enforce.enforce_once(self._engine(active=True, emergency_override=True)))
        remove.assert_called_once()
        kill.assert_not_called()

    def test_tidak_aktif(self):
        with mock.patch.object(enforce, "remove_site_policy", return_value=False), \
             mock.patch.object(enforce, "kill_matching") as kill:
            self.assertFalse(enforce.enforce_once(self._engine()))
        kill.assert_not_called()


if __name__ == "__main__":
    unittest.main()
