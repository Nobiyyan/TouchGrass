import tempfile
import unittest
from pathlib import Path

from tgsettings.apps import exec_name, installed_apps


class Apps(unittest.TestCase):
    def test_exec_name(self):
        for line, expected in (("firefox %u", "firefox"), ("/usr/bin/atril %U", "atril"),
                               ("env A=1 /snap/bin/firefox %u", "firefox"), ('"/opt/My App/app" -x', "app"),
                               ("", None)):
            self.assertEqual(exec_name(line), expected)

    def test_installed_apps(self):
        files = {
            "writer": "Type=Application\nName=LibreOffice Writer\nExec=libreoffice --writer %U",
            "start": "Type=Application\nName=LibreOffice\nExec=libreoffice %U",
            "text": "Type=Application\nName=Text Editor\nName[id]=Penyunting Teks\nExec=mousepad %U"
                    "\n[Desktop Action new]\nName=Jendela Baru\nExec=mousepad -o window",
            "hidden": "Type=Application\nName=X\nExec=x\nNoDisplay=true",
            "wrapped": "Type=Application\nName=TouchGrass Timer\nExec=python3 run_gui.py",
            "core": "Type=Application\nName=Files\nExec=thunar %U",
            "link": "Type=Link\nName=Web\nURL=https://upi.edu",
        }
        with tempfile.TemporaryDirectory() as folder:
            for name, body in files.items():
                Path(folder, name + ".desktop").write_text("[Desktop Entry]\n" + body, encoding="utf-8")
            self.assertEqual(installed_apps([Path(folder), Path(folder, "tidak-ada")]),
                             [("libreoffice", "LibreOffice"), ("mousepad", "Penyunting Teks")])


if __name__ == "__main__":
    unittest.main()
