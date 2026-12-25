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
# exam.json ditulis jendela Mode Ujian yang jalan sebagai user biasa, dan harus bertahan
# setelah reboot. 1777 sama seperti /run/touchgrass. Penegak (root) hanya membaca.
chmod 1777 /var/lib/touchgrass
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
  "exam": {
    "allow_apps": ["firefox", "mousepad", "libreoffice", "atril"],
    "allow_sites": ["upi.edu", "wikipedia.org"],
    "duration_min": 60,
    "supervisor_hash": ""
  },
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

# Mode Ujian: kode demo, launcher di menu, dan service penegak (root).
EXAM_DIR=/opt/touchgrass/exam-mode
if [ -d "$EXAM_DIR/tgexam" ]; then
    # Kode demo untuk video dan pengujian. Ganti lewat env saat build kalau perlu:
    #   EXAM_SUPERVISOR_CODE=... EXAM_EMERGENCY_CODE=... bash build.sh
    EXAM_SUPERVISOR_CODE="${EXAM_SUPERVISOR_CODE:-pengawas123}" \
    EXAM_EMERGENCY_CODE="${EXAM_EMERGENCY_CODE:-darurat123}" \
    python3 - "$EXAM_DIR" <<'PY'
import json, os, sys
sys.path.insert(0, sys.argv[1])
from tgexam.security import make_hash

path = "/etc/touchgrass/config.json"
with open(path, encoding="utf-8") as f:
    cfg = json.load(f)
cfg["exam"]["supervisor_hash"] = make_hash(os.environ["EXAM_SUPERVISOR_CODE"])
cfg["security"]["emergency_hash"] = make_hash(os.environ["EXAM_EMERGENCY_CODE"])
with open(path, "w", encoding="utf-8") as f:
    json.dump(cfg, f, indent=2)
    f.write("\n")
PY
    install -Dm644 "$EXAM_DIR/touchgrass-exam.desktop" /usr/share/applications/touchgrass-exam.desktop
    install -Dm644 "$EXAM_DIR/touchgrass-exam-enforcer.service" /etc/systemd/system/touchgrass-exam-enforcer.service
    mkdir -p /etc/systemd/system/multi-user.target.wants
    ln -sf /etc/systemd/system/touchgrass-exam-enforcer.service \
        /etc/systemd/system/multi-user.target.wants/touchgrass-exam-enforcer.service
    echo "  + mode ujian (kode demo, launcher, service penegak)"
fi

# Web Blocker: service root yang memantau state.json, plus halaman blokir lokal.
WEB_DIR=/opt/touchgrass/web-blocker
if [ -f "$WEB_DIR/blocker.py" ]; then
    mkdir -p /etc/systemd/system/multi-user.target.wants
    for unit in touchgrass-webblocker.service touchgrass-blockpage.service; do
        install -Dm644 "$WEB_DIR/$unit" "/etc/systemd/system/$unit"
        ln -sf "/etc/systemd/system/$unit" "/etc/systemd/system/multi-user.target.wants/$unit"
    done
    echo "  + web blocker (service pemblokir + halaman blokir)"
fi

echo "[6/6] Aset tampilan"
WALL_SRC="$REPO/iso/assets/touchgrass-wallpaper.png"
WALL=/usr/share/backgrounds/touchgrass/touchgrass-wallpaper.png
if [ -f "$WALL_SRC" ]; then
    install -Dm644 "$WALL_SRC" "$WALL"

    # a) Config default XFCE untuk user baru (lokasi persisnya beda tiap rilis, jadi dicari).
    for xml in $(grep -rlE 'name="(last-image|image-path)"' /etc/xdg --include=xfce4-desktop.xml 2>/dev/null); do
        sed -i -E "s#(name=\"(last-image|image-path)\" type=\"string\" value=\")[^\"]*#\1${WALL}#g" "$xml"
        echo "  + wallpaper default di $xml"
    done

    # b) File wallpaper bawaan Xubuntu diarahkan ke wallpaper TouchGrass.
    XUBUNTU_WALL=/usr/share/xfce4/backdrops/xubuntu-wallpaper.png
    if [ -e "$XUBUNTU_WALL" ] || [ -L "$XUBUNTU_WALL" ]; then
        ln -sf "$WALL" "$XUBUNTU_WALL"
        echo "  + $XUBUNTU_WALL -> $WALL"
    fi

    # c) Latar layar login (lightdm-gtk-greeter); file belakangan menimpa yang sebelumnya.
    install -d /usr/share/lightdm/lightdm-gtk-greeter.conf.d
    printf '[greeter]\nbackground=%s\n' "$WALL" > /usr/share/lightdm/lightdm-gtk-greeter.conf.d/99_touchgrass.conf

    # d) Cadangan: saat login pertama, pasang wallpaper di semua monitor yang sudah dibuat
    #    xfdesktop (nama monitor beda tiap laptop/VM). Hanya sekali, supaya pilihan
    #    wallpaper pengguna sendiri tidak ditimpa.
    cat > /usr/local/bin/touchgrass-set-wallpaper <<EOF
#!/bin/sh
MARK="\$HOME/.config/touchgrass/wallpaper-set"
[ -f "\$MARK" ] && exit 0
sleep 5
n=0
for p in \$(xfconf-query -c xfce4-desktop -l 2>/dev/null | grep -E '/(last-image|image-path)\$'); do
    xfconf-query -c xfce4-desktop -p "\$p" -s "$WALL" && n=\$((n + 1))
done
if [ "\$n" -gt 0 ]; then
    mkdir -p "\$(dirname "\$MARK")" && touch "\$MARK"
fi
EOF
    chmod 755 /usr/local/bin/touchgrass-set-wallpaper
    cat > /etc/xdg/autostart/touchgrass-wallpaper.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=TouchGrass Wallpaper
Exec=/usr/local/bin/touchgrass-set-wallpaper
NoDisplay=true
OnlyShowIn=XFCE;
EOF
    echo "  + wallpaper TouchGrass ($WALL)"
else
    echo "  - wallpaper belum ada di iso/assets, dilewati"
fi

apt-get clean
echo "Selesai. Cek: grep PRETTY_NAME /usr/lib/os-release"
