# exam-mode

**Penanggung jawab: Arkan — Exam Mode Developer & Quality Assurance**

Modul inti Python untuk Mode Ujian TouchGrass OS. Dibuat berdasarkan
[`docs/kontrak.md`](../docs/kontrak.md) pada main commit `6eff37c`, dengan
pola package/CLI yang seragam dengan modul Pomodoro di branch fursan.

> **Status integrasi:** controller, countdown, penyimpanan persisten, kode
> pengawas/darurat, konfigurasi, dan antarmuka keputusan allowlist tersedia.
> Pemblokiran saat ujian dijalankan `tgexam/enforce.py` (service root
> `touchgrass-exam-enforcer`): situs di luar `exam.allow_sites` diblokir lewat
> kebijakan Firefox `WebsiteFilter`, aplikasi menu di luar `exam.allow_apps`
> ditutup. Firefox yang terbuka ditutup sekali saat ujian mulai supaya kebijakan
> berlaku; setelah ujian selesai, buka ulang Firefox untuk melepas blokir situs.

## Di ISO TouchGrass

- Buka **TouchGrass Mode Ujian** dari menu aplikasi.
- Kode demo (diset `iso/build.sh`): pengawas `pengawas123`, darurat `darurat123`.
  Ganti saat build dengan env `EXAM_SUPERVISOR_CODE` dan `EXAM_EMERGENCY_CODE`.
- Bawaan: durasi 60 menit, aplikasi `firefox`, `mousepad`, `libreoffice`, `atril`,
  situs `upi.edu` dan `wikipedia.org` (termasuk subdomain).
- Cek service: `systemctl status touchgrass-exam-enforcer`.

## Struktur

```text
exam-mode/
├── config.example.json   # contoh konfigurasi lengkap, tanpa hash atau kode asli
├── README.md
└── tgexam/
    ├── __init__.py
    ├── __main__.py
    ├── paths.py          # lokasi kontrak + override dev
    ├── storage.py        # JSON atomik dan lock
    ├── security.py       # hash dan verifikasi kode
    ├── config.py         # baca/tulis section exam dan security.emergency_hash
    ├── engine.py         # start, end, expiry, emergency, recovery
    ├── policy.py         # keputusan allowlist / darurat / Mode Fokus
    ├── cli.py            # perintah untuk developer/pengawas
    └── gui.py            # jendela kendali GTK 3
```

## Cara instalasi

Gunakan VM Xubuntu yang sudah disiapkan kelompok. Python 3.10+ dan library
standar untuk logika/CLI. GUI memakai GTK 3 lewat PyGObject, mengikuti
dependensi yang sudah dicantumkan di `iso/build.sh`.

Jika paket GUI belum ada pada VM pengembangan, pemasangan oleh pengelola VM:

```bash
sudo apt install python3-gi gir1.2-gtk-3.0
```

Tidak perlu membuat repository baru. Jangan jalankan GUI dengan sudo.
Perintah berikut menggunakan konfigurasi dan status sementara yang terpisah
dari sistem; hanya untuk pengembangan, tidak melakukan pemblokiran sungguhan.

## Cara menjalankan

Dari root repository yang sudah ada:

```bash
cd exam-mode
DEV_DIR="$(mktemp -d)"
cp config.example.json "$DEV_DIR/config.json"
export TOUCHGRASS_CONFIG="$DEV_DIR/config.json"
export TOUCHGRASS_EXAM="$DEV_DIR/exam.json"
printf 'Workspace uji: %s\n' "$DEV_DIR"
python3 -m tgexam configure --duration 1 --apps mousepad firefox --sites example.org
python3 -m tgexam set-codes
python3 -m tgexam gui
```

Masukkan dua kode berbeda (minimal 6 karakter) dan konfirmasi pada terminal;
tidak ada kode pengawas atau darurat bawaan. Gunakan kode khusus VM, bukan
password pribadi. Kode tidak ditampilkan maupun diberikan sebagai argumen.

Pada GUI: **Mulai ujian** (kode pengawas), **Akhiri ujian** (kode pengawas),
**Kode darurat** (kode darurat), dan **Akhiri override darurat** (kode pengawas).
Menutup jendela tidak menghentikan sesi. Pengaturan durasi/allowlist tersedia
melalui CLI, dan nantinya melalui Panel Pengaturan Azzuri.

### CLI

Gunakan shell dengan dua env var yang sama (jika membuka terminal baru,
isi dengan direktori uji tadi). Jangan mengganti environment ke
file sistem sebelum integrasi deployment disetujui.

```bash
python3 -m tgexam config
python3 -m tgexam configure --duration 30 --apps mousepad firefox --sites example.org
python3 -m tgexam start
python3 -m tgexam status
python3 -m tgexam policy
python3 -m tgexam policy --app mousepad
python3 -m tgexam policy --site https://example.org
python3 -m tgexam end
python3 -m tgexam emergency
python3 -m tgexam reset-emergency
```

`configure`: 1–1440 menit, daftar aplikasi/situs dapat dikosongkan dengan
`--apps` atau `--sites` tanpa nilai. List kosong berarti tidak ada item
opsional yang diizinkan saat ujian; pengecualian komponen sistem harus
ditetapkan pemilik pemblokir sebelum pemblokiran nyata diterapkan.
Jika kode pengawas sudah ada, perubahan konfigurasi dan kode memerlukan
kode pengawas saat ini. Konfigurasi dan kode tidak dapat diubah lewat modul
ini ketika ujian aktif. Panel Pengaturan juga perlu menerapkan aturan itu.

### Countdown dan pemulihan

Status disimpan di `/var/lib/touchgrass/exam.json` (default), tidak di
`/run/touchgrass/state.json`. Deadline memakai epoch UTC dan tidak direset
saat proses berhenti; setelah restart/reboot, pembacaan pertama menghitung
waktu yang masih tersisa. Waktu yang berlalu saat laptop mati tetap dihitung
(usulan kebijakan). Setelah deadline, status efektif tidak aktif; watcher
atau GUI mencatat transisi expired secara permanen.

```bash
python3 -m tgexam watch
```

Watcher dapat dijalankan di terminal lain dengan env var yang sama. Untuk
pemulihan otomatis setelah reboot di ISO, Rayyan perlu memasang mekanisme
boot yang tepat dan menentukan akun/izin untuk watcher dan akses state.
Jangan mengaktifkan service root, mengubah izin direktori sistem, atau
membatasi login tanpa keputusan tim dan snapshot VM.

## Dependensi

- Python 3.10+ dan Linux (`fcntl`, `hashlib`, `json`).
- GTK 3 untuk GUI: `python3-gi`, `gir1.2-gtk-3.0` (tidak dibutuhkan CLI).
- Tidak membutuhkan pip atau paket kriptografi pihak ketiga.

## Contoh konfigurasi

Lihat [config.example.json](config.example.json). Konfigurasi resmi tetap
`/etc/touchgrass/config.json` dan section sesuai kontrak:

- `exam.duration_min`, `exam.allow_apps`, `exam.allow_sites`,
  `exam.supervisor_hash`.
- `security.emergency_hash`.
- Section milik modul lain, termasuk `security.settings_password_hash`,
  dipertahankan. Tidak menulis status timer Pomodoro.

Kode disimpan sebagai PBKDF2-HMAC-SHA256 dengan salt acak, tidak plaintext;
format hash, aturan validasi domain, dan format status ujian adalah usulan
integrasi (lihat [dokumen integrasi](../docs/integrasi-exam-mode.md)).
Jangan commit file konfigurasi yang berisi hash asli.

## Langkah pengujian

Rencana [black-box testing](../docs/blackbox-testing.md) mencakup fungsi
Exam Mode dan fitur lintas modul. Kolom hasil aktual, status, dan bukti uji
sengaja belum diisi; pengujian formal menunggu VM/build dan modul terkait.
Tidak ada pengujian otomatis yang ditambahkan ke `tests/` untuk saat ini.

## Status dan bug yang belum selesai

- Implementasi inti dan CLI tersedia; GUI perlu dicoba di desktop Xubuntu.
- Keputusan allow/deny dan override tersedia melalui `policy`, tetapi
  penegakan nyata harus dilakukan pemblokir aplikasi/situs. Kode darurat
  mengakhiri sesi dan menghasilkan prioritas emergency-off secara persisten;
  tidak mengubah file status Pomodoro. Pemblokir harus menghormati kebijakan ini.
- Format ID aplikasi, aturan kecocokan hostname, format hash bersama, aturan
  perlindungan state/config, dan service boot belum disetujui seluruh pihak.
- Build sekarang menyalin kode Exam Mode, tetapi belum memasang launcher
  dan service; keputusan deployment milik Rayyan.
- Karena akses direct-dev masih memungkinkan pengguna mengedit file sendiri,
  ini bukan sandbox OS yang tahan manipulasi. Akun terbatas, otorisasi
  pengaturan, IPC/daemon berprivilege, proteksi terhadap manipulasi jam,
  aturan kegagalan pemblokir, dan pembatasan metode keluar perlu desain/QA
  terpisah bersama tim. Jangan mengklaim ujian anti-bypass.
- Kontrak asli tidak diubah; usulan harus melalui PR dan review pemilik modul.
