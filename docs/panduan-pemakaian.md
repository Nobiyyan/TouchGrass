# Panduan Singkat TouchGrass OS (Draf 1 halaman)

**Proyek:** remaster Xubuntu untuk belajar dan ujian.
**Koordinator:** Arkan. Draf berdasarkan fungsi yang direncanakan; bagian
yang membutuhkan integrasi harus diverifikasi oleh pemilik modul sebelum
panduan dinyatakan final.

## 1. Persiapan (Rayyan dan Azzuri)

- Boot/instal TouchGrass OS sesuai arahan OS Engineer.
- Buka Panel Pengaturan; atur durasi, daftar blokir, daftar izin ujian,
  dan password pengaturan. Label/menu final perlu dikonfirmasi Azzuri.

## 2. Belajar dengan Pomodoro (Fursan, Gio, Nawab)

- Atur durasi fokus (default 25 menit), istirahat pendek (5 menit), jumlah
  putaran (4) dan istirahat panjang (15 menit).
- Mulai timer; jeda/lanjut atau berhenti jika diperlukan.
- Mode Fokus dirancang membatasi aplikasi dan situs sesuai daftar blokir.
  Aturan blacklist menunggu persetujuan tim. Saat jeda/istirahat, blokir
  Fokus dilepas. Fitur Catatan Belajar jika tersedia mencatat sesi selesai.

## 3. Mode Ujian (Arkan)

- Pengawas menyiapkan durasi, daftar aplikasi/situs yang diizinkan dan dua
  kode berbeda. Pengaturan awal dilakukan melalui controller di versi
  pengembangan; Panel Pengaturan terintegrasi menyusul.
- Buka Mode Ujian, pilih Mulai ujian dan masukkan kode pengawas (usulan).
- Countdown menunjukkan waktu tersisa; sesi berakhir ketika waktu habis.
  Tutup/buka kembali jendela tidak mengakhiri sesi. Penyimpanan status
  persisten tersedia; aktivasi otomatis setelah boot perlu integrasi Rayyan.
- Pengawas dapat memilih Akhiri ujian dan memasukkan kode pengawas.
- Gunakan Kode darurat hanya saat diperlukan; override dirancang melepas
  seluruh pemblokiran TouchGrass. Setelah keadaan aman, pengawas dapat
  melakukan reset override. Pelepasan blokir nyata menunggu integrasi
  pemblokir aplikasi dan situs.

## 4. Bantuan

Jika ada kegagalan, jangan menghapus konfigurasi/state atau mematikan
komponen sistem secara paksa. Laporkan ke pengawas/koordinator dan
gunakan jalur pemulihan tim. Untuk menguji modul inti Exam Mode secara
terisolasi, lihat README exam-mode; jangan menjalankan lockout pada
perangkat fisik sebelum QA selesai.

**Validasi sebelum final:** Rayyan (ISO), Fursan (Pomodoro), Gio (aplikasi),
Nawab (situs), Azzuri (Settings), Arkan (Ujian & QA).
