# pomodoro

**Penanggung jawab: Fursan Nahr**

Pomodoro Timer: siklus fokus/istirahat, status untuk pemblokir, Catatan Belajar, dan tampilan GTK 3 (kotak kecil di pojok kanan atas).
Keputusan tim ada di `docs/kontrak.md`.

## Struktur

```
pomodoro/
├── tgpomodoro/
│   ├── engine.py      # mesin siklus (start/pause/resume/stop/tick) + event
│   ├── config.py      # baca section "timer" dari config.json
│   ├── state_file.py  # tulis state.json untuk app-blocker & web-blocker
│   ├── stats.py       # Catatan Belajar (hari ini / minggu ini)
│   ├── paths.py       # lokasi file + env var override
│   ├── view_model.py  # isi tampilan dari status timer (tanpa GTK)
│   ├── gui.py         # tampilan GTK 3
│   ├── notify.py      # notifikasi (notify-send) dan bunyi tanda sesi (pw-play)
│   ├── sounds/        # focus.wav, break.wav, long_break.wav
│   └── cli.py         # runner teks untuk uji tanpa GUI
├── run_gui.py                    # pintu masuk tampilan
├── make_sounds.py                # pembuat file di tgpomodoro/sounds (jalankan kalau mau ubah nada)
├── touchgrass-pomodoro.desktop   # peluncur menu + autostart
└── tests/                        # unit test (unittest)
```

## Cara instalasi

Bagian logika tidak butuh paket tambahan (Python 3.9+). Tampilan butuh paket GTK 3 yang sudah dipasang `iso/build.sh`.

Saat build ISO, `build.sh` menyalin folder ini ke `/opt/touchgrass/pomodoro`. Agar timer muncul di menu dan menyala otomatis saat laptop dinyalakan, tambahkan dua baris ini di `iso/build.sh` (langkah 5, setelah loop modul):

```bash
install -Dm644 /opt/touchgrass/pomodoro/touchgrass-pomodoro.desktop /usr/share/applications/touchgrass-pomodoro.desktop
install -Dm644 /opt/touchgrass/pomodoro/touchgrass-pomodoro.desktop /etc/xdg/autostart/touchgrass-pomodoro.desktop
```

## Cara menjalankan

Untuk dev (tanpa root), arahkan file ke folder yang bisa ditulis:

```bash
export TOUCHGRASS_STATE=/tmp/touchgrass/state.json
export TOUCHGRASS_STATS=/tmp/touchgrass/stats.json
# opsional: export TOUCHGRASS_CONFIG=/path/ke/config.json

cd pomodoro
python3 run_gui.py                 # tampilan (perlu GTK 3, mis. di Xubuntu)
python3 -m tgpomodoro              # mode teks, tanpa GTK
python3 -m tgpomodoro --speed 60   # mode teks, waktu 60x lebih cepat, untuk uji siklus/blokir
```

Tampilan: kotak kecil di pojok kanan atas, selalu di atas jendela lain, bisa digeser dengan menyeret bagian yang kosong. "Yakin berhenti?" muncul saat Berhenti ditekan di sesi fokus (juga saat jendela ditutup).

Perintah mode teks (ketik lalu Enter): `s` mulai, `p` jeda/lanjut, `x` berhenti, `q` keluar.

## Dependensi

- Python 3.9+ (hanya library standar).
- Tampilan: GTK 3 lewat PyGObject, paket `python3-gi` dan `gir1.2-gtk-3.0`.
- Notifikasi: `notify-send` (`libnotify-bin`). Bunyi: `pw-play` (`pipewire-bin`, bawaan Xubuntu), dengan cadangan `paplay`, `aplay`, lalu `canberra-gtk-play`. Kalau tidak ada, diam saja (tidak error).
- Bunyi fokus terdengar tiap sesi fokus mulai (termasuk saat tombol Mulai ditekan). Bunyi istirahat dan istirahat panjang berbeda, supaya bisa dibedakan tanpa melihat layar.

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

## Layar Touch Grass dan rumput yang tumbuh

- **Layar Touch Grass**: saat istirahat dimulai, layar penuh hijau muncul dengan hitung mundur istirahat, tips rehat, dan rumput hari ini. Tutup dengan tombol "Lewati" atau Esc (timer istirahat tetap berjalan); otomatis tertutup saat fokus dimulai lagi atau timer dihentikan. Matikan lewat config: `{"timer": {"break_screen": false}}`.
- **Rumput yang tumbuh**: di Catatan Belajar dan di Layar Touch Grass. Makin banyak sesi fokus selesai hari ini, makin tinggi dan rimbun; penuh saat jumlah sesi = `timer.rounds`. Logika di `grass_model.py` (tanpa GTK), gambar di `grass.py` (cairo, paket `python3-gi-cairo`).

## Status dan bug yang belum selesai

Selesai: siklus fokus/istirahat/istirahat panjang, jeda/lanjut/berhenti, penulisan `state.json`, baca config, Catatan Belajar (logika dan tampilan), tampilan GTK 3, notifikasi dan bunyi, file peluncur, unit test.

Diuji di layar virtual (Ubuntu + GTK 3). Belum diuji di Xubuntu/XFCE asli, jadi tampilan bisa sedikit beda (tema, huruf), dan bunyi/notifikasi belum pernah terdengar/terlihat langsung.

Belum:
- Integrasi dengan Panel Pengaturan (Azzuri) dan uji dengan pemblokir (Gio, Nawab).
- Pembaruan `docs/kontrak.md` (lokasi Catatan Belajar, aturan baca status, keputusan toolkit) menunggu PR disetujui semua pemilik modul.
- Rayyan: tambah dua baris `install` di atas ke `iso/build.sh`, lalu uji di VM Xubuntu (tampilan, bunyi, notifikasi, menyala otomatis).
