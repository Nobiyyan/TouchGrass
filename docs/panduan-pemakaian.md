# Panduan Singkat TouchGrass OS (Draf 1 halaman)

**Proyek:** remaster Xubuntu untuk belajar tanpa gangguan.
**Koordinator:** Arkan. Draf berdasarkan fungsi yang direncanakan; bagian
yang membutuhkan integrasi harus diverifikasi oleh pemilik modul sebelum
panduan dinyatakan final.

## 1. Persiapan (Rayyan dan Azzuri)

- Boot/instal TouchGrass OS sesuai arahan OS Engineer.
- Buka Pengaturan TouchGrass; atur durasi, daftar blokir, dan daftar izin
  Zen Mode.

## 2. Belajar dengan Pomodoro (Fursan, Gio, Nawab)

- Atur durasi fokus (default 25 menit), istirahat pendek (5 menit), jumlah
  putaran (4) dan istirahat panjang (15 menit).
- Mulai timer; jeda/lanjut atau berhenti jika diperlukan.
- Mode Fokus dirancang membatasi aplikasi dan situs sesuai daftar blokir.
  Aturan blacklist menunggu persetujuan tim. Saat jeda/istirahat, blokir
  Fokus dilepas. Fitur Catatan Belajar jika tersedia mencatat sesi selesai.

## 3. Zen Mode (Arkan)

- Zen Mode membuat laptop hanya bisa membuka aplikasi dan situs yang diizinkan
  sampai waktunya habis. Daftarnya diatur di Pengaturan TouchGrass > Zen Mode.
- Simpan dulu pekerjaan di aplikasi lain, karena aplikasi yang tidak diizinkan
  ditutup saat Zen Mode mulai.
- Buka TouchGrass Zen Mode dari menu, pilih lamanya, lalu tekan Mulai.
- Hitungan mundur menunjukkan sisa waktu. Menutup jendela atau me-restart laptop
  tidak menghentikannya.
- Waktunya habis: Zen Mode selesai sendiri. Buka ulang Firefox supaya semua situs
  bisa dibuka lagi.
- Mau berhenti sebelum waktunya: tekan Berhenti, tunggu 30 detik, lalu ketik
  "saya menyerah".

## 4. Bantuan

Jika ada kegagalan, jangan menghapus konfigurasi/state atau mematikan
komponen sistem secara paksa. Laporkan ke koordinator dan
gunakan jalur pemulihan tim. Untuk menguji modul inti Zen Mode secara
terisolasi, lihat README exam-mode; jangan menjalankan lockout pada
perangkat fisik sebelum QA selesai.

**Validasi sebelum final:** Rayyan (ISO), Fursan (Pomodoro), Gio (aplikasi),
Nawab (situs), Azzuri (Settings), Arkan (Zen Mode & QA).
