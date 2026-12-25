# app-blocker

**Penanggung jawab:GIO** 

## Cara instalasi

Pada remaster Xubuntu 26.04.1 dengan Cubic, jalankan di terminal Cubic:

```bash
apt update
apt install -y python3-tk python3-psutil
mkdir -p /opt/focus-blocker
```

Lalu salin:
- `focus_blocker.py` ke `/opt/focus-blocker/`
- `focus-blocker.desktop` ke `/usr/share/applications/`

Terakhir, Generate ISO.

## Cara menjalankan

Buka menu, cari **Focus Blocker**. Bisa juga lewat terminal:

```bash
python3 /opt/focus-blocker/focus_blocker.py
```

1. Pilih aplikasi yang mau diblokir.
2. Klik **Mulai Fokus**, lalu konfirmasi.
3. Klik **Selesai** untuk membuka blokir.

## Dependensi

- Python 3
- `python3-tk` (tampilan)
- `python3-psutil` (memantau dan menutup proses)

## Contoh konfigurasi

Di `focus_blocker.py`:

- `DILINDUNGI`: proses penting yang tidak boleh ditutup.
- `ALIAS`: aplikasi yang nama prosesnya berbeda, contoh `"libreoffice": {"soffice.bin"}`.

## Langkah pengujian

1. Buka Mousepad (kosong).
2. Pilih Mousepad di Focus Blocker, klik **Mulai Fokus**.
3. Mousepad harus tertutup, termasuk saat dibuka lagi.
4. Klik **Selesai**, Mousepad harus bisa dibuka.

## Status dan bug yang belum selesai

Sudah diuji di VirtualBox dengan Mousepad.

- Belum tersambung ke pomodoro.
- Menutup jendela aplikasi akan menghentikan pemblokiran.
- Aplikasi yang diblokir ditutup tanpa menyimpan pekerjaan.
- Pilihan aplikasi belum tersimpan.
- Belum diuji ke semua aplikasi.
