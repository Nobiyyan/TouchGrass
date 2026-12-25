import json
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    import psutil  # noqa: F401
except ImportError:  # tes tidak menyentuh proses sungguhan, jadi psutil boleh tiruan
    sys.modules["psutil"] = types.SimpleNamespace(Error=type("Error", (Exception,), {}), process_iter=None)

import focus_blocker as fb  # noqa: E402

UID = 1000


class Proses:
    def __init__(self, name, *cmdline, uid=UID, error=None):
        self.info = {"name": name, "cmdline": list(cmdline) or None, "uids": types.SimpleNamespace(real=uid)}
        self.ditutup, self.error = False, error

    def terminate(self):
        if self.error:
            raise self.error
        self.ditutup = True


def jalankan(target, *proses):
    with mock.patch.object(fb.psutil, "process_iter", lambda _attrs: iter(proses)):
        nama = fb.tutup_aplikasi(target, UID)
    return nama, [p.ditutup for p in proses]


class Tutup(unittest.TestCase):
    def test_hanya_aplikasi_target_yang_ditutup(self):
        nama, ditutup = jalankan({"mousepad"}, Proses("mousepad", "/usr/bin/mousepad"), Proses("atril", "atril"))
        self.assertEqual((nama, ditutup), ({"mousepad"}, [True, False]))

    def test_aplikasi_berupa_skrip(self):
        self.assertEqual(jalankan({"catfish"}, Proses("catfish", "/usr/bin/python3", "/usr/bin/catfish"))[1], [True])
        self.assertEqual(jalankan({"catfish"}, Proses("python3", "python3", "-B", "/usr/bin/catfish"))[1], [True])
        self.assertEqual(jalankan({"alat"}, Proses("python3", "python3", "/usr/share/alat/alat.py"))[1], [True])

    def test_nama_file_yang_dibuka_bukan_aplikasi(self):
        self.assertEqual(jalankan({"steam"}, Proses("mousepad", "mousepad", "/home/a/steam"))[1], [False])

    def test_proses_root_dan_pengguna_lain_aman(self):
        self.assertEqual(jalankan({"x"}, Proses("x", "x", uid=0), Proses("x", "x", uid=1001))[1], [False, False])

    def test_satu_proses_gagal_yang_lain_tetap_ditutup(self):
        gagal = Proses("x", "x", error=fb.psutil.Error())
        self.assertEqual(jalankan({"x"}, gagal, Proses("kthread"), Proses("x", "x"))[1], [False, False, True])


class Berkas(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.status, self.config = Path(folder.name, "state.json"), Path(folder.name, "config.json")

    def tulis_status(self, state="focus", umur=0, **lain):
        waktu = (datetime.now() - timedelta(seconds=umur)).isoformat(timespec="seconds")
        self.status.write_text(json.dumps({"state": state, "updated_at": waktu, **lain}), encoding="utf-8")

    def tulis_config(self, apps):
        self.config.write_text(json.dumps({"blocklist": {"apps": apps}}), encoding="utf-8")


class Fokus(Berkas):
    def test_hanya_saat_fokus_dan_status_masih_baru(self):
        self.assertFalse(fb.sedang_fokus(self.status))  # belum ada file
        for state, umur, hasil in (("focus", 0, True), ("focus", 12, True), ("focus", 20, False),
                                   ("paused", 0, False), ("break", 0, False), ("idle", 0, False)):
            self.tulis_status(state, umur)
            self.assertIs(fb.sedang_fokus(self.status), hasil, (state, umur))

    def test_status_rusak_tidak_memblokir(self):
        for isi in ("{rusak", "[]", "{}", '{"state": "focus"}', '{"state": "focus", "updated_at": 5}'):
            self.status.write_text(isi, encoding="utf-8")
            self.assertFalse(fb.sedang_fokus(self.status), isi)


class Target(Berkas):
    def test_alias_dan_bagian_desktop(self):
        self.tulis_config(["steam", "libreoffice", "thunar", "xfce4-panel", "python3", "", 5])
        self.assertEqual(fb.baca_target(self.config), {"steam", "libreoffice", "soffice.bin", "oosplash"})

    def test_config_hilang_atau_rusak(self):
        self.assertEqual(fb.baca_target(self.config), set())
        for isi in ("{rusak", "[]", '{"blocklist": 5}', '{"blocklist": {"apps": "steam"}}'):
            self.config.write_text(isi, encoding="utf-8")
            self.assertEqual(fb.baca_target(self.config), set(), isi)


class Alur(Berkas):
    def setUp(self):
        super().setUp()
        self.tulis_config(["steam"])
        self.tulis_status()
        self.pemblokir = fb.Pemblokir(self.status, self.config)
        self.pemilik = types.SimpleNamespace(st_uid=UID, st_gid=UID)
        for nama, ganti in (("tutup_aplikasi", {"return_value": {"steam"}}), ("beri_tahu", {})):
            patch = mock.patch.object(fb, nama, **ganti)
            setattr(self, nama, patch.start())
            self.addCleanup(patch.stop)

    def sekali(self):
        with mock.patch.object(Path, "stat", lambda _path, **_kw: self.pemilik):
            return self.pemblokir.sekali()

    def test_menutup_dan_memberi_tahu_pemilik_timer(self):
        self.assertEqual(self.sekali(), {"steam"})
        self.tutup_aplikasi.assert_called_once_with({"steam"}, UID)
        self.beri_tahu.assert_called_once_with(UID, UID, "steam")

    def test_pemberitahuan_tidak_berulang_terus(self):
        with mock.patch.object(fb.time, "monotonic", side_effect=[100, 102, 111]):
            for _ in range(3):
                self.sekali()
        self.assertEqual(self.tutup_aplikasi.call_count, 3)
        self.assertEqual(self.beri_tahu.call_count, 2)

    def test_diam_saat_tidak_fokus_atau_daftar_kosong_atau_milik_root(self):
        self.pemilik.st_uid = 0
        self.sekali()
        self.pemilik.st_uid = UID
        self.tulis_status("break")
        self.sekali()
        self.tulis_status()
        self.tulis_config([])
        self.sekali()
        self.tutup_aplikasi.assert_not_called()


if __name__ == "__main__":
    unittest.main()
