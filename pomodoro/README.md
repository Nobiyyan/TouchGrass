# pomodoro

**Penanggung jawab: Fursan Nahr**

Logika Pomodoro Timer (tanpa GUI): siklus fokus/istirahat, status untuk pemblokir, dan Catatan Belajar.
GUI (GTK 3), bunyi, dan notifikasi menyusul. Keputusan tim ada di `docs/kontrak.md`.

## Struktur

```
pomodoro/
├── tgpomodoro/
│   ├── engine.py      # mesin siklus (start/pause/resume/stop/tick) + event
│   ├── config.py      # baca section "timer" dari config.json
│   ├── state_file.py  # tulis state.json untuk app-blocker & web-blocker
│   ├── stats.py       # Catatan Belajar (hari ini / minggu ini)
│   ├── paths.py       # lokasi file + env var override
│   └── cli.py         # runner teks untuk uji tanpa GUI
├── tests/             # unit test 
│   ├── __init__.py
│   ├── test_config.py
│   ├── test_stats.py
│   └── test_engine.py
```

## Cara instalasi

Tidak ada dependensi pihak ketiga untuk bagian logika, cukup Python 3.9+ (bawaan Xubuntu).

## Cara menjalankan

Untuk dev (tanpa root), arahkan file ke folder yang bisa ditulis:

```bash
export TOUCHGRASS_STATE=/tmp/touchgrass/state.json
export TOUCHGRASS_STATS=/tmp/touchgrass/stats.json
# opsional: export TOUCHGRASS_CONFIG=/path/ke/config.json

cd pomodoro
python3 -m tgpomodoro              # jalan normal
python3 -m tgpomodoro --speed 60   # waktu 60x lebih cepat, untuk uji siklus/blokir
```

Perintah (ketik lalu Enter): `s` mulai, `p` jeda/lanjut, `x` berhenti, `q` keluar.

## Dependensi

- Python 3.9+ (hanya library standar).
- GUI (menyusul): GTK 3 lewat PyGObject, paket `python3-gi` dan `gir1.2-gtk-3.0`.
- Notifikasi dan bunyi (menyusul): `notify-send` dan `canberra-gtk-play`.

## Contoh konfigurasi

Timer membaca section `timer` dari `config.json` (ditulis oleh settings). Nilai tidak valid atau file hilang → pakai bawaan 25/5/15/4. Config dibaca ulang tiap pergantian sesi.

```json
{"timer": {"focus_min": 25, "short_break_min": 5, "long_break_min": 15, "rounds": 4}}
```

Status yang ditulis timer (`state.json`, sesuai `docs/kontrak.md`):

```json
{"state": "focus", "remaining_sec": 1500, "round": 1, "updated_at": "2026-12-03T10:00:00"}
```

`state`: `idle | focus | paused | break`. Saat timer berjalan, file diperbarui tiap detik; saat dijeda/idle, tetap ditulis ulang tiap 5 detik (heartbeat).

## Langkah pengujian

```bash
cd pomodoro
python3 -m unittest -v
```

## Status dan bug yang belum selesai

Selesai: siklus fokus/istirahat/istirahat panjang, jeda/lanjut/berhenti, penulisan `state.json`, baca config, Catatan Belajar (logika), unit test.

Belum:
- GUI (kotak timer, tombol, dialog "Yakin berhenti?"), bunyi, notifikasi, dengan GTK 3.
- Integrasi dengan Panel Pengaturan (Azzuri) dan uji dengan pemblokir (Gio, Nawab).
- Pembaruan `docs/kontrak.md` (lokasi Catatan Belajar, aturan baca status, keputusan toolkit) menunggu PR disetujui semua pemilik modul.
- Rayyan perlu memasukkan `tmpfiles.d` (isi ada di kontrak) ke ISO agar `/run/touchgrass/` bisa ditulis user biasa.
