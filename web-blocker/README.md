# web-blocker

**Penanggung jawab:** M. Nawab Rasyid

Modul pemblokir situs untuk TouchGrass OS: membaca status sesi dari `pomodoro`, memodifikasi entri domain blokir di file `hosts` secara otomatis saat Mode Fokus aktif, dan menyajikan halaman info blokir lokal saat pengguna mengakses situs yang diblokir.
Keputusan tim dan kontrak antarmuka ada di `docs/kontrak.md`.

## Struktur

```
web-blocker/
├── blocker.py          # engine sinkronisasi status timer ke file hosts (sync/watch/status)
├── block_page.py       # server HTTP lokal untuk menampilkan halaman blokir
├── blocked.html        # tampilan halaman info blokir (offline, tanpa aset internet)
├── default_sites.json  # daftar situs blokir bawaan awal
├── touchgrass-webblocker.service  # service root: blocker.py watch
├── touchgrass-blockpage.service   # service root: halaman blokir di port 80
├── tests/
│   ├── __init__.py
│   └── test_blocker.py # unit test (unittest)
└── README.md
```

## Cara instalasi

Tidak butuh paket tambahan di luar library standar Python. Saat build ISO, `iso/build.sh` menyalin folder ini ke `/opt/touchgrass/web-blocker`.

Pengubahan `/etc/hosts` dan penggunaan port `80` memerlukan hak akses `root`. Karena itu `iso/build.sh` juga memasang dan mengaktifkan dua service `systemd`, jadi pengguna biasa tidak perlu `sudo`:

| Service | Tugas |
|---|---|
| `touchgrass-webblocker` | Menjalankan `blocker.py watch --interval 1`. Kalau service berhenti, blokir di `/etc/hosts` dilepas. |
| `touchgrass-blockpage` | Menjalankan `block_page.py` di `http://127.0.0.1` port `80`. |

Cara cek di TouchGrass OS:

```bash
systemctl status touchgrass-webblocker touchgrass-blockpage
python3 /opt/touchgrass/web-blocker/blocker.py status
```

## Cara menjalankan

Untuk pengujian lokal (tanpa `root`), arahkan file lewat *environment variable* ke folder sementara yang bisa ditulis.

**Linux (bash):**

```bash
export TOUCHGRASS_CONFIG=/tmp/tg_test/config.json
export TOUCHGRASS_STATE=/tmp/tg_test/state.json
export TOUCHGRASS_HOSTS=/tmp/tg_test/hosts.txt

python3 web-blocker/blocker.py sync               # sinkronisasi sekali
python3 web-blocker/blocker.py status             # tampilkan ringkasan status JSON
python3 web-blocker/blocker.py watch --interval 1 # pantau state.json tiap 1 detik

# Server halaman blokir (gunakan port 8080 untuk pengujian tanpa root)
python3 web-blocker/block_page.py --port 8080
```

**Windows (PowerShell):**

```powershell
$env:TOUCHGRASS_CONFIG = "C:\temp\tg_test\config.json"
$env:TOUCHGRASS_STATE  = "C:\temp\tg_test\state.json"
$env:TOUCHGRASS_HOSTS  = "C:\temp\tg_test\hosts.txt"

python web-blocker/blocker.py sync
python web-blocker/blocker.py status
python web-blocker/blocker.py watch --interval 1
python web-blocker/block_page.py --port 8080
```

Perintah `block_page.py` menerima opsi `--host` (default `127.0.0.1`) dan `--port` (default `80`). Untuk mengakses halaman blokir di mode uji lokal, buka `http://127.0.0.1:8080` di browser.

## Dependensi

- Python 3.9+ (hanya library standar, tanpa instalasi paket `pip`).
- Di lingkungan produksi Linux (Xubuntu/ISO): hak akses `root` untuk menulis `/etc/hosts` dan menjalankan `block_page.py` di port `80`. Mode pengujian lokal tidak memerlukan `root`.

## Contoh konfigurasi

Modul membaca `blocklist.sites` dari `config.json` (default Linux: `/etc/touchgrass/config.json`, dapat di-override dengan `TOUCHGRASS_CONFIG`):

```json
{
  "blocklist": {
    "sites": [
      "https://instagram.com/explore",
      "youtube.com"
    ]
  }
}
```

Aturan pemrosesan domain:
- URL dinormalisasi otomatis (menghapus skema, port, *path*, *query*, komentar, dan entri tidak valid seperti `localhost`). Entri yang rusak dilewati, situs lain tetap diblokir.
- Domain utama otomatis dipasangkan dengan varian `www.`, dan sebaliknya (`www.x.com` juga memblokir `x.com`), untuk IPv4 (`127.0.0.1`) dan IPv6 (`::1`).
- Entri blokir di file `hosts` dibungkus di antara penanda `# >>> TOUCHGRASS START` dan `# <<< TOUCHGRASS END` agar entri bawaan sistem tetap aman.
- File `default_sites.json` berisi daftar situs blokir bawaan awal. Daftar yang sama sudah diisi ke `config.json` oleh `iso/build.sh`; `blocker.py` sendiri hanya membaca `config.json`.

Status timer dibaca dari `state.json` (default Linux: `/run/touchgrass/state.json`, dapat di-override dengan `TOUCHGRASS_STATE`):

```json
{"state": "focus", "remaining_sec": 1500, "round": 1, "updated_at": "2026-12-03T10:00:00"}
```

Blokir hanya aktif apabila `state == "focus"` **dan** usia `updated_at` ≤ 15 detik. Selain itu (`idle`, `paused`, `break`, file hilang/rusak, atau timestamp basi > 15 detik), blokir otomatis dinonaktifkan.

## Langkah pengujian

1. **Unit test (`unittest`):**
   ```bash
   cd web-blocker
   python3 -m unittest -v   # di Windows gunakan: python -m unittest -v
   ```
   Cakupan pengujian (14 test): normalisasi & ekspansi domain, entri situs yang rusak, aturan status `focus` dan batas basi 15 detik, dukungan format timestamp UTC `Z`, penanganan `state.json`/`config.json` hilang atau rusak, penulisan file `hosts` idempoten serta pelestarian baris bawaan, pembersihan header `Host`, dan *escaping* HTML pada `block_page.py`.

2. **Uji integrasi dengan modul `pomodoro`:**
   Jalankan `pomodoro` mode teks dipercepat (`python -m tgpomodoro --speed 60`) dengan `TOUCHGRASS_STATE` yang sama, lalu jalankan `python web-blocker/blocker.py watch --interval 1` di terminal terpisah. Pastikan transisi status berubah otomatis: `focus` → blokir aktif, `break`/`paused`/`idle` → blokir nonaktif, dan status tetap → tidak menulis ulang file.

3. **Uji tampilan halaman blokir:**
   Jalankan `python web-blocker/block_page.py --port 8080`, buka `http://127.0.0.1:8080` di browser, dan pastikan kartu "Mode Fokus Aktif" tampil tanpa aset eksternal dengan respons HTTP `403` dan header `Cache-Control: no-store`.

## Status dan bug yang belum selesai

Selesai:
- `default_sites.json`, `blocker.py` (`sync`, `status`, `watch`), `blocked.html`, dan `block_page.py`.
- Dua service `systemd` yang dipasang otomatis oleh `iso/build.sh`.
- 14 unit test di `tests/test_blocker.py` lulus.
- Uji tampilan halaman blokir lokal di Chrome (`http://127.0.0.1:8080`) dan uji integrasi langsung bersama `pomodoro` (`--speed 60`).

Belum / catatan teknis:
- Belum diuji langsung di VM Xubuntu 26.04 dengan `/etc/hosts` asli, port `80`, dan browser terpasang.
- Situs saat Mode Ujian (`exam.allow_sites`) tidak ditangani modul ini, tetapi oleh `exam-mode` lewat kebijakan Firefox.
- Daftar situs yang disimpan Panel Pengaturan (`settings/`) sudah dicoba terbaca dengan config sementara, tetapi belum di VM.
- Keterbatasan metode `hosts`: pada situs **HTTPS**, pengalihan ke `127.0.0.1` akan menampilkan peringatan koneksi/SSL di browser (bukan halaman HTML `blocked.html`) kecuali dipasang sertifikat CA lokal. Mitigasi *DNS-over-HTTPS* (DoH) di browser perlu diperhatikan saat pengujian ISO.
- Catatan khusus pengujian di Windows: sempat muncul `WARNING [WinError 5] Access is denied` pada `tgpomodoro` saat menimpa `state.json` lama; terselesaikan setelah menghapus file `state.json` lama (tidak berdampak pada sistem file Linux).
