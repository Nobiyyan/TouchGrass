#!/usr/bin/env bash
# Build TouchGrass OS di dalam chroot Cubic (terminal root@cubic).
#
# Cara pakai:
#   1. Di halaman terminal Cubic, copy folder repo ini ke /root/touchgrass
#      (drag & drop folder ke jendela terminal Cubic, atau tombol copy di kiri atas).
#   2. Jalankan:  bash /root/touchgrass/iso/build.sh
#   3. Klik Next sampai Generate. Kompresi: zstd.
#
# Semua perubahan ISO dicatat di sini supaya bisa diulang.
# Basis: xubuntu-26.04-desktop-amd64.iso. Jangan hapus snap firefox, snapd,
# dan ubuntu-desktop-bootstrap (installer) di halaman snap Cubic.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="1.0"

echo "[1/6] Sumber paket"
# Sumber 'cdrom' dari ISO tidak bisa dibaca di chroot dan bikin apt update error.
if [ -f /etc/apt/sources.list.d/cdrom.sources ]; then
    mv /etc/apt/sources.list.d/cdrom.sources /etc/apt/sources.list.d/cdrom.sources.disabled
fi
apt-get update

echo "[2/6] Paket yang dibutuhkan modul"
# python3-gi + gir1.2-gtk-3.0 : GUI GTK 3 (pomodoro, settings, exam-mode)
# libnotify-bin               : notify-send
# gnome-session-canberra      : canberra-gtk-play (bunyi pergantian sesi)
apt-get install -y \
    python3-gi gir1.2-gtk-3.0 \
    libnotify-bin gnome-session-canberra sound-theme-freedesktop

echo "[3/6] Branding nama OS"
# ID=ubuntu sengaja tidak diubah supaya apt dan installer tetap jalan.
sed -i "s/^PRETTY_NAME=.*/PRETTY_NAME=\"TouchGrass OS ${VERSION}\"/; s/^NAME=.*/NAME=\"TouchGrass OS\"/" /usr/lib/os-release
sed -i "s/^DISTRIB_DESCRIPTION=.*/DISTRIB_DESCRIPTION=\"TouchGrass OS ${VERSION}\"/" /etc/lsb-release
echo "TouchGrass OS ${VERSION} \\n \\l" > /etc/issue

echo "[4/6] Folder dan config bersama (lihat docs/kontrak.md)"
# /run ada di RAM dan kosong tiap boot, jadi foldernya dibuat lewat tmpfiles.d.
# 1777: semua user boleh menulis state.json, hanya pemilik file yang boleh menghapus.
echo 'd /run/touchgrass 1777 root root -' > /usr/lib/tmpfiles.d/touchgrass.conf
mkdir -p /opt/touchgrass /etc/touchgrass /var/lib/touchgrass
# blocklist.sites = daftar situs bawaan dari web-blocker/default_sites.json (Nawab).
cat > /etc/touchgrass/config.json <<'EOF'
{
  "timer": {"focus_min": 25, "short_break_min": 5, "long_break_min": 15, "rounds": 4},
  "blocklist": {
    "apps": [],
    "sites": [
      "instagram.com", "tiktok.com", "facebook.com", "m.facebook.com",
      "x.com", "mobile.x.com", "twitter.com", "mobile.twitter.com",
      "threads.net", "reddit.com", "old.reddit.com",
      "youtube.com", "m.youtube.com", "youtu.be", "netflix.com",
      "twitch.tv", "disneyplus.com", "vidio.com"
    ]
  },
  "exam": {"allow_apps": [], "allow_sites": [], "duration_min": 60, "supervisor_hash": ""},
  "security": {"settings_password_hash": "", "emergency_hash": ""},
  "autostart": {"max_apps": 5, "apps": []}
}
EOF

echo "[5/6] Modul TouchGrass"
# Modul yang sudah ada di repo disalin ke /opt/touchgrass/<modul>.
# Launcher (.desktop) dan service systemd ditambahkan setelah GUI/daemon tiap modul jadi.
for mod in pomodoro app-blocker web-blocker settings exam-mode; do
    if find "$REPO/$mod" -name '*.py' -not -path '*/tests/*' -print -quit 2>/dev/null | grep -q .; then
        rm -rf "/opt/touchgrass/$mod"
        cp -r "$REPO/$mod" "/opt/touchgrass/$mod"
        rm -rf "/opt/touchgrass/$mod/tests"
        echo "  + $mod"
    else
        echo "  - $mod (belum ada kode, dilewati)"
    fi
done

# Pomodoro: muncul di menu aplikasi dan menyala otomatis saat login.
POMO_DESKTOP=/opt/touchgrass/pomodoro/touchgrass-pomodoro.desktop
if [ -f "$POMO_DESKTOP" ]; then
    install -Dm644 "$POMO_DESKTOP" /usr/share/applications/touchgrass-pomodoro.desktop
    install -Dm644 "$POMO_DESKTOP" /etc/xdg/autostart/touchgrass-pomodoro.desktop
    echo "  + launcher pomodoro (menu + autostart)"
fi

echo "[6/6] Aset tampilan"
# TODO: wallpaper dan config default ke /etc/skel (menunggu desain dari Azzuri).

apt-get clean
echo "Selesai. Cek: grep PRETTY_NAME /usr/lib/os-release"
