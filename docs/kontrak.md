# Kontrak antar modul

## Lokasi (bisa di-override env var supaya bisa dites tanpa root)
- Config: `/etc/touchgrass/config.json` (env: TOUCHGRASS_CONFIG)
- Status timer: `/run/touchgrass/state.json` (env: TOUCHGRASS_STATE)
- Status Zen Mode: `/var/lib/touchgrass/exam.json` (env: TOUCHGRASS_EXAM; harus bertahan setelah reboot)
- Catatan Belajar: `~/.local/share/touchgrass/stats.json` (env: TOUCHGRASS_STATS), per pengguna, lokal

## Status timer (ditulis pomodoro, dibaca app-blocker dan web-blocker)
{"state": "focus", "remaining_sec": 1500, "round": 1, "updated_at": "2026-12-03T10:00:00"}

Nilai state: idle | focus | paused | break
Blokir aktif hanya kalau state == "focus".

## Config (satu file, tiap modul pegang section-nya)
{
  "timer":   {"focus_min": 25, "short_break_min": 5, "long_break_min": 15, "rounds": 4, "break_screen": true},
  "blocklist": {"apps": [], "sites": []},
  "exam":    {"allow_apps": [], "allow_sites": [], "duration_min": 60},
  "security": {"settings_password_hash": ""},
  "autostart": {"max_apps": 5, "apps": []}
}

`timer.break_screen`: tampilkan Layar Touch Grass (layar penuh) saat istirahat. Bawaan `true`; hanya `false` yang mematikan.

`exam`: pengaturan Zen Mode. Nama kunci, file status, dan folder modulnya tetap `exam` karena awalnya bernama Mode Ujian. Zen Mode tidak memakai kode, dan bagian ini tidak bisa diubah selama Zen Mode berjalan.

`blocklist.apps` dan `exam.allow_apps`: nama program dari baris `Exec=` di file `.desktop`, tanpa folder dan argumen. Contoh: `Exec=/usr/bin/firefox %u` ditulis `firefox`. Panel Pengaturan mengisi keduanya dengan aturan ini.

Config ditulis Panel Pengaturan secara atomik dan boleh berubah kapan saja, jadi modul lain perlu membacanya ulang secara berkala.

## Pemilik section
| Section | Ditulis oleh | Dibaca oleh |
|---|---|---|
| timer | settings | pomodoro |
| blocklist.apps | settings | app-blocker |
| blocklist.sites | settings | web-blocker |
| exam | settings, exam-mode | exam-mode |
| security | settings | semua |
| autostart | settings | sistem |

## Catatan Belajar (ditulis pomodoro)
{"days": {"2026-12-09": {"sessions": 3, "minutes": 75}}}

- Hanya sesi fokus yang waktunya habis penuh yang dihitung. Dihentikan di tengah = tidak dihitung.
- Satu file per pengguna, tersimpan lokal di laptop, tidak dikirim ke mana pun.
- Minggu dihitung Senin sampai Minggu.
- Hanya pomodoro yang menulis. Modul lain yang ingin menampilkan statistik cukup membaca.

## Aturan membaca status timer (app-blocker dan web-blocker)
- File tidak ada, tidak bisa dibaca, atau bukan JSON valid: anggap tidak sedang fokus (jangan blokir).
- Timer menulis ulang file minimal tiap 5 detik, termasuk saat paused/idle. Kalau `updated_at` lebih tua dari 15 detik, anggap timer mati dan jangan blokir. Ini mencegah blokir menyangkut kalau timer crash saat state "focus".
- Hanya pomodoro yang menulis file ini.
- Aturan ini hanya untuk Mode Fokus. Zen Mode memakai `exam.json`, bukan file ini.

## Keputusan tim (2026-12-20)
Dijawab Rayyan (PM) ke Fursan: ketiga hal ini bebas diatur modul pomodoro. Tetap perlu persetujuan pemilik modul lain lewat PR.

| Hal | Keputusan | Catatan |
|---|---|---|
| Toolkit GUI | GTK 3 lewat PyGObject (Python) | Xubuntu/XFCE berbasis GTK 3. Modul yang punya jendela (pomodoro, settings, exam-mode) memakai toolkit yang sama supaya tampilan seragam dan paket di ISO tidak dobel. Paket: `python3-gi`, `gir1.2-gtk-3.0`. |
| Notifikasi dan bunyi | `notify-send` untuk teks, `canberra-gtk-play` untuk bunyi pendek | Rayyan: cek ketersediaan keduanya di VM Xubuntu. |
| Lokasi Catatan Belajar | `~/.local/share/touchgrass/stats.json` | Format di atas. |
| Folder status timer | `/run/touchgrass/` dibuat saat boot lewat `tmpfiles.d`, bisa ditulis user biasa | Lihat di bawah. |

Folder `/run` berada di memori (tmpfs) dan kosong lagi setiap boot, jadi folder harus dibuat saat boot. Rayyan memasukkan file ini ke ISO:

```
# /usr/lib/tmpfiles.d/touchgrass.conf
d /run/touchgrass 1777 root root -
```

Mode 1777: semua pengguna boleh menulis, tetapi hanya pemilik file yang boleh menghapusnya (laptop ini dipakai satu orang).

Perubahan file ini harus lewat PR dan disetujui semua pemilik modul.