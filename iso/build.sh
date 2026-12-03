#!/usr/bin/env bash
# Jalankan di dalam chroot Cubic. Semua perubahan ISO dicatat di sini
# supaya bisa diulang.
set -euo pipefail

echo "[1/4] Hapus aplikasi yang tidak perlu"
# apt purge -y ...

echo "[2/4] Pasang aplikasi belajar"
# apt install -y firefox libreoffice evince ...

echo "[3/4] Pasang paket touchgrass"
# dpkg -i /tmp/touchgrass_*.deb

echo "[4/4] Aset tampilan"
# cp wallpaper dan config default ke /etc/skel
echo "Selesai."
