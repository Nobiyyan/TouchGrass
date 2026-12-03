# Arsitektur

## Komponen
- **touchgrass-daemon**: service systemd (root). Timer, pemblokir, Mode Ujian.
- **touchgrass-ui**: widget timer dan Panel Pengaturan. Bicara ke daemon lewat unix socket.
- **Blokir aplikasi**: scan proses, cocokkan dengan daftar, kill, kirim notifikasi.
- **Blokir situs**: policy browser + /etc/hosts.
- **Config**: JSON di /etc/touchgrass/, password disimpan sebagai hash.

## Keputusan
- User biasa tidak punya sudo (kalau punya, blokir mudah dimatikan).
- Fitur dikemas sebagai paket .deb `touchgrass`, ISO tinggal menginstalnya.
- Mode Fokus pakai blocklist, Mode Ujian pakai allowlist.

## Batasan
- Bukan anti-curang 100%.
