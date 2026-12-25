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
