# settings

Panel Pengaturan TouchGrass: mengatur durasi timer, situs dan aplikasi yang diblokir, serta Mode Ujian tanpa mengedit JSON.

**Penanggung jawab:** 

## Cara instalasi
Terpasang otomatis oleh `iso/build.sh`:

| Yang dipasang | Lokasi |
|---|---|
| Modul | `/opt/touchgrass/settings` |
| Penyimpan (root) | `/usr/local/sbin/touchgrass-settings-save` |
| Izin `pkexec` | `/usr/share/polkit-1/actions/id.touchgrass.settings.policy` |
| Launcher | `/usr/share/applications/touchgrass-settings.desktop` |

## Cara menjalankan
Di TouchGrass OS: menu aplikasi > **Pengaturan TouchGrass**.

Untuk uji coba tanpa root, arahkan ke salinan config sendiri. Perubahan ditulis langsung ke file itu:

```
cp /etc/touchgrass/config.json /tmp/config.json
TOUCHGRASS_CONFIG=/tmp/config.json python3 settings/run_gui.py
```

### Yang terjadi saat Simpan ditekan
1. Jendela berjalan sebagai user biasa dan hanya mengirim nilai yang berubah.
2. `pkexec` meminta kata sandi, lalu menjalankan penyimpan sebagai root.
3. Penyimpan memeriksa ulang semua nilai, menggabungkannya dengan config lama, lalu menulis file secara atomik.

Hash kode dan bagian lain di config tidak bisa diubah dari sini. Nilai Mode Ujian hanya bisa diubah dengan kode pengawas, dan tidak bisa diubah selama ujian berlangsung.

### Kapan perubahan berlaku
| Pengaturan | Berlaku |
|---|---|
| Durasi timer, Layar Touch Grass | sesi berikutnya |
| Situs diblokir | sekitar 1 detik, termasuk saat fokus berjalan |
| Aplikasi diblokir | menunggu modul app-blocker |
| Mode Ujian | ujian berikutnya |

## Dependensi
`python3-gi`, `gir1.2-gtk-3.0`, `pkexec`, dan modul `exam-mode` (untuk memeriksa kode pengawas).

## Contoh konfigurasi
Bagian yang diubah panel ini di `/etc/touchgrass/config.json` (lihat `docs/kontrak.md`):

```json
{
  "timer": {"focus_min": 25, "short_break_min": 5, "long_break_min": 15, "rounds": 4, "break_screen": true},
  "blocklist": {"apps": ["steam"], "sites": ["youtube.com"]},
  "exam": {"allow_apps": ["firefox"], "allow_sites": ["upi.edu"], "duration_min": 60}
}
```

## Langkah pengujian
```
cd settings && python3 -m unittest discover -s tests -t .
```

Di VM: ubah Lama fokus menjadi 1 menit, simpan, lalu mulai timer. Hitungan harus mulai dari 01:00.

## Status dan bug yang belum selesai
- Daftar aplikasi diblokir sudah tersimpan, tetapi belum berpengaruh sebelum modul app-blocker ada.
- Kode pengawas dan kode darurat belum bisa diganti dari panel ini.

## Pengembangan Settings Panel

**Developer:** Muhammad Azzuri Sulthan Aulia Wahab
**Role:** Settings & User Interface Developer
**Branch:** ajuy

### Deskripsi

Settings Panel merupakan antarmuka pengaturan TouchGrass OS
berbasis Python dan GTK3 yang mengelola konfigurasi bersama
untuk berbagai modul sistem operasi.

### Fitur

- Pengaturan durasi fokus dan istirahat Pomodoro.
- Pengaturan jumlah putaran Pomodoro.
- Pengelolaan daftar blokir aplikasi dan website.
- Pengelolaan daftar izin dan durasi Exam Mode.
- Pengaturan maksimal 5 aplikasi autostart.
- Pembuatan dan penggantian password Settings Panel.
- Validasi password saat menyimpan perubahan konfigurasi.
- Password hashing menggunakan PBKDF2-SHA256.
- Validasi input dan penyimpanan konfigurasi secara atomik.

### Struktur Pengembangan

| File | Fungsi |
|---|---|
| run_gui.py | Menjalankan Settings Panel |
| run_autostart.py | Menjalankan aplikasi autostart |
| tgsettings/gui.py | Antarmuka GTK3 |
| tgsettings/model.py | Model dan validasi konfigurasi |
| tgsettings/apps.py | Deteksi aplikasi terpasang |
| tgsettings/client.py | Komunikasi dengan helper penyimpanan |
| tgsettings/save.py | Penyimpanan dan validasi akses |
| tgsettings/passwords.py | Hashing dan verifikasi password |
| touchgrass-settings.desktop | Launcher Settings Panel |
| touchgrass-autostart.desktop | Launcher autostart XFCE |
| tests/ | Pengujian otomatis |

### Integrasi Antarmodul

Settings Panel menggunakan konfigurasi bersama:

- Config: `/etc/touchgrass/config.json`
- Timer state: `/run/touchgrass/state.json`
- Exam state: `/var/lib/touchgrass/exam.json`

Lokasi konfigurasi pengujian dapat diubah melalui
environment variable TOUCHGRASS_CONFIG dan TOUCHGRASS_EXAM.

Modul Pomodoro, Application Blocker, Website Blocker,
dan Exam Mode membaca konfigurasi sesuai kontrak antarmodul.

### Keamanan Password

Password Settings Panel disimpan sebagai hash menggunakan
PBKDF2-SHA256 dengan 600.000 iterasi dan salt acak.

Password asli tidak disimpan dalam file konfigurasi.

Ketentuan:

- Password baru minimal 8 karakter.
- Konfirmasi password harus sesuai.
- Setelah password dibuat, penyimpanan perubahan membutuhkan
  password yang benar.
- Penggantian password membutuhkan password sebelumnya.
- Penggantian password ditolak ketika Exam Mode aktif.
- Autentikasi dilakukan pada saat menyimpan perubahan.
- Password Settings Panel berbeda dari kode pengawas,
  kode darurat, dan password akun Linux.

Proteksi ini berlaku pada mekanisme penyimpanan Settings Panel,
bukan sebagai pembatas akses administrator/root.

### Autostart

Pengguna dapat memilih maksimal lima aplikasi terpasang
untuk dijalankan secara otomatis ketika login ke sesi XFCE.

Aplikasi dijalankan melalui desktop entry yang terdaftar
dan tidak dijalankan sebagai root.

Autostart dilewati apabila Exam Mode sedang aktif.

Integrasi launcher autostart dilakukan melalui iso/build.sh.

### Unit Testing

Windows PowerShell, dari root repository:

```powershell
cd settings
py -3 -m unittest discover -s tests -t . -v
```

Linux, dari root repository:

```bash
cd settings
python3 -m unittest discover -s tests -t . -v
```

Hasil pengujian pengembangan di Windows:

- Total: 35 entri pengujian.
- Passed: 34.
- Failed: 0.
- Skipped: 1.

Modul test_save dilewati pada Windows karena menggunakan
fcntl yang tersedia pada Linux, bukan Windows.

Pengujian GUI, penyimpanan konfigurasi Linux, autostart
saat login, dan integrasi ISO masih memerlukan verifikasi
langsung pada Xubuntu.

### Batasan dan Pengembangan Lanjutan

- Welcome Screen merupakan fitur tambahan yang belum dibuat.
- Efektivitas pemblokiran aplikasi dan website bergantung
  pada integrasi modul terkait.
- Pengujian blackbox dan pengujian ISO harus dilakukan
  sebelum menyatakan sistem siap digunakan.