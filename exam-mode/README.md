# exam-mode (Zen Mode)

**Penanggung jawab: Arkan — Zen Mode Developer & Quality Assurance**

Zen Mode membuat laptop hanya bisa membuka aplikasi dan situs yang dipilih,
sampai waktunya habis. Dipakai sendiri oleh pemilik laptop, jadi tidak ada kode
atau pengawas.

> Nama awalnya Mode Ujian. Nama folder (`exam-mode`), paket (`tgexam`), kunci
> config (`exam`), dan file status (`exam.json`) sengaja tidak diganti supaya
> [`docs/kontrak.md`](../docs/kontrak.md) dan modul lain tidak ikut berubah.

## Cara kerja

1. Buka **TouchGrass Zen Mode** dari menu aplikasi, pilih lamanya, tekan **Mulai**.
2. Selama berjalan, service root `touchgrass-exam-enforcer` (`tgexam/enforce.py`):
   - menutup aplikasi menu di luar `exam.allow_apps`;
   - memblokir situs di luar `exam.allow_sites` lewat kebijakan Firefox
     `WebsiteFilter`. Firefox yang sedang terbuka ditutup sekali saat mulai
     supaya kebijakan berlaku.
3. Waktunya habis: selesai sendiri. Buka ulang Firefox untuk melepas blokir situs.
4. Mau berhenti sebelum waktunya: tekan **Berhenti**, tunggu 30 detik, lalu ketik
   `saya menyerah`. Jeda ini sengaja ada supaya tidak berhenti karena iseng.

Menutup jendela atau me-restart laptop tidak menghentikan Zen Mode. Waktu yang
lewat saat laptop mati tetap dihitung.

Bawaan di ISO: 60 menit, aplikasi `firefox`, `mousepad`, `libreoffice`, `atril`,
situs `upi.edu` dan `wikipedia.org` (termasuk subdomain). Semuanya bisa diubah di
**Pengaturan TouchGrass > Zen Mode**, kecuali saat Zen Mode sedang berjalan.

## Struktur

```text
exam-mode/
├── config.example.json              # contoh konfigurasi lengkap
├── touchgrass-exam.desktop          # launcher di menu aplikasi
├── touchgrass-exam-enforcer.service # service penegak (root)
├── tests/                           # unit test (tidak ikut ke ISO)
└── tgexam/
    ├── paths.py    # lokasi file sesuai kontrak + override untuk uji coba
    ├── storage.py  # JSON atomik dan lock
    ├── config.py   # baca/tulis section exam
    ├── engine.py   # mulai, waktu habis, berhenti
    ├── enforce.py  # penegak: tutup aplikasi, blokir situs
    ├── policy.py   # keputusan izin/tolak untuk satu aplikasi atau situs
    ├── cli.py      # perintah untuk developer
    └── gui.py      # jendela GTK 3
```

## Cara instalasi

Terpasang otomatis oleh `iso/build.sh`: kode di `/opt/touchgrass/exam-mode`,
launcher di menu, dan service penegak yang menyala saat boot.

## Dependensi

Python 3.10+ di Linux (`fcntl`). GTK 3 untuk jendela: `python3-gi`,
`gir1.2-gtk-3.0`. Tidak butuh pip.

## Cara menjalankan untuk uji coba

Memakai config dan status sementara, jadi tidak memblokir apa pun:

```bash
cd exam-mode
DEV_DIR="$(mktemp -d)"
cp config.example.json "$DEV_DIR/config.json"
export TOUCHGRASS_CONFIG="$DEV_DIR/config.json" TOUCHGRASS_EXAM="$DEV_DIR/exam.json"
python3 -m tgexam                     # jendela
python3 -m tgexam start --minutes 1   # atau dari terminal
python3 -m tgexam status
python3 -m tgexam stop                # tunggu 30 detik, lalu ketik kalimatnya
```

Perintah lain: `config`, `configure --duration 30 --apps mousepad firefox --sites
example.org`, `policy --app mousepad`, `policy --site https://example.org`.

## Contoh konfigurasi

Bagian `exam` di `/etc/touchgrass/config.json`:

```json
{"exam": {"allow_apps": ["mousepad", "firefox"], "allow_sites": ["example.org"], "duration_min": 60}}
```

Durasi 1–1440 menit. Daftar kosong berarti tidak ada yang diizinkan, selain bagian
desktop seperti panel dan pengelola file.

## Langkah pengujian

```bash
cd exam-mode && python3 -m unittest discover -s tests -t .
```

Di TouchGrass OS:

1. Cek service: `systemctl status touchgrass-exam-enforcer`.
2. Buka Zen Mode, isi 2 menit, tekan Mulai.
3. Buka aplikasi yang tidak ada di daftar: tertutup sendiri dalam beberapa detik.
4. Buka Firefox: `upi.edu` bisa, situs lain diblokir.
5. Tunggu sampai habis: semua aplikasi bisa dibuka lagi. Buka ulang Firefox: semua situs bisa.
6. Ulangi, lalu coba Berhenti sebelum waktunya.

## Status dan bug yang belum selesai

- Situs hanya diblokir di Firefox. Browser lain ditutup kalau tidak diizinkan.
- Aplikasi yang tidak terdaftar di menu (tidak punya file `.desktop`) tidak ditutup.
- Ini alat bantu untuk diri sendiri, bukan penguncian: pemilik laptop yang paham
  tetap bisa mengakalinya.
