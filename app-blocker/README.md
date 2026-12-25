# app-blocker

**Penanggung jawab:** Gio

Menutup aplikasi pilihan selama sesi fokus Pomodoro. Berjalan di belakang layar sebagai service root
`touchgrass-appblocker`, tanpa jendela sendiri. Daftarnya diatur di **Pengaturan TouchGrass > Aplikasi Diblokir**.

## Cara kerja

Tiap 2 detik service memeriksa:

1. `state.json` dari Pomodoro. Kalau tidak sedang fokus, atau statusnya lebih tua dari 15 detik, tidak ada yang ditutup.
2. `blocklist.apps` di `config.json`. Perubahan dari Pengaturan langsung berlaku.
3. Proses milik pengguna yang menjalankan timer. Yang cocok dengan daftar ditutup, lalu muncul pemberitahuan.

Proses milik root dan pengguna lain tidak disentuh. Bagian desktop (`DILINDUNGI`) tidak pernah ditutup walau tertulis di config.

## Cara instalasi

Terpasang otomatis oleh `iso/build.sh`: kode di `/opt/touchgrass/app-blocker`, service menyala saat boot.

## Dependensi

Python 3, `python3-psutil` (memantau dan menutup proses), dan `libnotify-bin` (pemberitahuan).

## Cara menjalankan untuk uji coba

```bash
python3 app-blocker/focus_blocker.py --sekali
```

Memakai config dan status sistem. Untuk file sendiri, isi `TOUCHGRASS_CONFIG` dan `TOUCHGRASS_STATE`.
Aplikasi di daftar benar-benar ditutup, jadi simpan dulu pekerjaan.

## Contoh konfigurasi

```json
{"blocklist": {"apps": ["steam", "mousepad"]}}
```

Isinya nama program dari baris `Exec=` di file `.desktop` (lihat `docs/kontrak.md`). Aplikasi yang nama prosesnya
berbeda didaftarkan di `ALIAS`, contoh `"libreoffice": {"soffice.bin"}`.

## Langkah pengujian

```bash
cd app-blocker && python3 -m unittest discover -s tests -t .
```

Di TouchGrass OS:

1. Pengaturan > Aplikasi Diblokir, centang Mousepad, lalu Simpan.
2. Buka Mousepad (kosong), lalu mulai sesi fokus di Pomodoro.
3. Mousepad tertutup dan muncul pemberitahuan, termasuk saat dibuka lagi.
4. Tekan Jeda atau tunggu istirahat: Mousepad bisa dibuka.

Log: `journalctl -u touchgrass-appblocker`

## Status dan bug yang belum selesai

- Aplikasi yang diblokir ditutup tanpa menyimpan pekerjaan.
- Aplikasi yang berjalan sebagai root (mis. Synaptic) tidak ditutup.
- Kalau Zen Mode dan sesi fokus berjalan bersamaan, aplikasi harus lolos keduanya.
