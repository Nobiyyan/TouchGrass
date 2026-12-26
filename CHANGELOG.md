# Changelog TouchGrass OS

Catatan perubahan tiap versi ISO, terbaru di atas. Perubahan yang sudah masuk `main` tetapi belum ada di
ISO ditulis di versi berikutnya dengan tanda "belum dirilis".

## 1.2 (belum dirilis)

### Baru
- **App Blocker** (Gio): aplikasi yang dicentang di Pengaturan ditutup selama sesi fokus, disertai pemberitahuan.
- **Bunyi tanda sesi** di Pomodoro: mulai fokus, istirahat, dan istirahat panjang punya nada sendiri, jadi
  bisa dibedakan tanpa melihat layar.
- **Ikon di desktop** untuk TouchGrass Timer, Zen Mode, dan Pengaturan TouchGrass.

### Berubah
- **Mode Ujian menjadi Zen Mode**, untuk dipakai sendiri. Mulai cukup pilih durasi, tanpa kode pengawas
  dan kode darurat. Berhenti sebelum waktunya: tunggu 30 detik, lalu ketik "saya menyerah".
- Pengaturan Zen Mode bisa diubah tanpa kode, kecuali selama Zen Mode berjalan.
- Menu GRUB cukup satu pilihan, "Coba atau Instal TouchGrass OS". Pilihan cadangan pindah ke "Opsi lain".

### Diperbaiki
- Kursor tidak lagi hilang di VirtualBox saat mouse ditangkap VM (tombol "Capture"), baik dengan Graphics
  Controller VMSVGA maupun VBoxSVGA.
- Tema dan warna panel yang diganti pengguna tidak lagi kembali ke bawaan setiap login.

## 1.1 (26 Desember 2026)

Versi pertama yang berisi aplikasi TouchGrass. Dibuat dari commit `1908f84`.

### Baru
- **Pomodoro Timer** (Fursan): sesi fokus, istirahat pendek dan panjang, notifikasi, dan Catatan Belajar.
  Menyala otomatis saat login.
- **Layar Touch Grass** saat istirahat, dan rumput yang tumbuh tiap sesi fokus selesai.
- **Web Blocker** (Nawab): situs di daftar blokir tidak bisa dibuka selama sesi fokus. Ada 18 alamat situs bawaan.
- **Mode Ujian** (Arkan): hanya aplikasi dan situs yang diizinkan yang bisa dibuka sampai waktunya habis.
- **Pengaturan TouchGrass**: atur durasi timer, situs, aplikasi, dan Mode Ujian tanpa mengedit file.
- **Tampilan TouchGrass**: wallpaper, tema hijau gelap, panel, menu GRUB, dan logo booting.

### Masalah yang diketahui
- Kursor tidak terlihat di VirtualBox selama mouse ditangkap VM (tombol "Capture"). Diperbaiki di versi 1.2.
- Bunyi pergantian sesi Pomodoro tidak terdengar. Diperbaiki di versi 1.2.
- Daftar aplikasi diblokir sudah bisa disimpan, tetapi belum berpengaruh karena App Blocker belum ada.
- Setelah Mode Ujian selesai, Firefox perlu dibuka ulang supaya semua situs bisa dibuka lagi.
- Baru diuji dalam mode live di VirtualBox. Instalasi ke disk belum diuji.

## 1.0 (21 Desember 2026)

ISO percobaan pertama, untuk memastikan remaster lewat Cubic berhasil.

### Baru
- Remaster Xubuntu 26.04 LTS dengan nama TouchGrass OS.
- Paket pendukung aplikasi (GTK 3, notifikasi, bunyi), serta folder dan config bersama antarmodul.

Belum berisi aplikasi TouchGrass.
