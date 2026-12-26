#!/usr/bin/env bash
# Build TouchGrass OS di dalam chroot Cubic (terminal root@cubic).
#
# Cara pakai:
#   1. Di halaman terminal Cubic, copy folder repo ini ke /root/touchgrass
#      (drag & drop folder ke jendela terminal Cubic, atau tombol copy di kiri atas).
#   2. Jalankan:  bash /root/touchgrass/iso/build.sh
#   3. Klik Next sampai Generate. Kompresi: zstd.
#   4. Setelah Cubic selesai, di terminal biasa: python3 iso/brand_iso.py <ISO hasil Cubic> [folder tujuan]
#      Hasilnya ISO baru dengan menu GRUB dan logo booting TouchGrass. ISO dari Cubic tidak diubah.
#
# Semua perubahan ISO dicatat di sini supaya bisa diulang.
# Basis: xubuntu-26.04-desktop-amd64.iso. Jangan hapus snap firefox, snapd,
# dan ubuntu-desktop-bootstrap (installer) di halaman snap Cubic.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="1.2"

echo "[1/6] Sumber paket"
# Sumber 'cdrom' dari ISO tidak bisa dibaca di chroot dan bikin apt update error.
if [ -f /etc/apt/sources.list.d/cdrom.sources ]; then
    mv /etc/apt/sources.list.d/cdrom.sources /etc/apt/sources.list.d/cdrom.sources.disabled
fi
apt-get update

echo "[2/6] Paket yang dibutuhkan modul"
# python3-gi + gir1.2-gtk-3.0 : GUI GTK 3 (pomodoro, settings, exam-mode)
# python3-gi-cairo            : gambar rumput di Pomodoro (cairo untuk PyGObject)
# libnotify-bin               : notify-send
# gnome-session-canberra      : canberra-gtk-play (cadangan kalau pw-play tidak bisa memutar bunyi sesi)
# pkexec                      : minta kata sandi saat menyimpan dari Pengaturan
# python3-psutil              : app-blocker memantau dan menutup proses
apt-get install -y \
    python3-gi gir1.2-gtk-3.0 python3-gi-cairo \
    libnotify-bin gnome-session-canberra sound-theme-freedesktop \
    pkexec python3-psutil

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
# exam.json ditulis jendela Zen Mode yang jalan sebagai user biasa, dan harus bertahan
# setelah reboot. 1777 sama seperti /run/touchgrass. Penegak (root) hanya membaca.
chmod 1777 /var/lib/touchgrass
# blocklist.sites = daftar situs bawaan dari web-blocker/default_sites.json (Nawab).
cat > /etc/touchgrass/config.json <<'EOF'
{
  "timer": {"focus_min": 25, "short_break_min": 5, "long_break_min": 15, "rounds": 4, "break_screen": true},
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
    "duration_min": 60
  },
  "security": {"settings_password_hash": ""},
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

# Zen Mode: launcher di menu dan service penegak (root). Foldernya exam-mode karena nama awalnya Mode Ujian.
EXAM_DIR=/opt/touchgrass/exam-mode
if [ -d "$EXAM_DIR/tgexam" ]; then
    install -Dm644 "$EXAM_DIR/touchgrass-exam.desktop" /usr/share/applications/touchgrass-exam.desktop
    install -Dm644 "$EXAM_DIR/touchgrass-exam-enforcer.service" /etc/systemd/system/touchgrass-exam-enforcer.service
    mkdir -p /etc/systemd/system/multi-user.target.wants
    ln -sf /etc/systemd/system/touchgrass-exam-enforcer.service \
        /etc/systemd/system/multi-user.target.wants/touchgrass-exam-enforcer.service
    echo "  + zen mode (launcher, service penegak)"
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

# App Blocker: service root yang menutup aplikasi di blocklist.apps selama sesi fokus.
APP_DIR=/opt/touchgrass/app-blocker
if [ -f "$APP_DIR/focus_blocker.py" ]; then
    install -Dm644 "$APP_DIR/touchgrass-appblocker.service" /etc/systemd/system/touchgrass-appblocker.service
    mkdir -p /etc/systemd/system/multi-user.target.wants
    ln -sf /etc/systemd/system/touchgrass-appblocker.service \
        /etc/systemd/system/multi-user.target.wants/touchgrass-appblocker.service
    echo "  + app blocker (service pemblokir)"
fi

# Pengaturan: launcher di menu. Jendelanya jalan sebagai user biasa, sedangkan yang menulis
# /etc/touchgrass/config.json adalah penyimpan root lewat pkexec (diatur file .policy).
SETTINGS_DIR=/opt/touchgrass/settings
if [ -f "$SETTINGS_DIR/tgsettings/save.py" ]; then
    install -Dm755 "$SETTINGS_DIR/touchgrass-settings-save" /usr/local/sbin/touchgrass-settings-save
    install -Dm644 "$SETTINGS_DIR/id.touchgrass.settings.policy" \
        /usr/share/polkit-1/actions/id.touchgrass.settings.policy
    install -Dm644 "$SETTINGS_DIR/touchgrass-settings.desktop" /usr/share/applications/touchgrass-settings.desktop
    echo "  + pengaturan (launcher + penyimpan root)"
fi

echo "[6/6] Tampilan (wallpaper, tema hijau gelap, panel, layar booting)"
# Palet TouchGrass: latar #0F2E22, aksen #8BD450 (sama dengan wallpaper dan aplikasi).

# Tema GTK hijau gelap dari repo Ubuntu. Tidak fatal kalau gagal: dipakai tema yang ada.
apt-get install -y yaru-theme-gtk || echo "  ! yaru-theme-gtk gagal dipasang, pakai tema yang tersedia"

# pick_dir <folder induk> <subfolder wajib> <kandidat...>: kandidat pertama yang terpasang.
pick_dir() {
    base=$1; need=$2; shift 2
    for t in "$@"; do
        if [ -d "$base/$t/$need" ]; then echo "$t"; return 0; fi
    done
    return 0
}
GTK_THEME=$(pick_dir /usr/share/themes gtk-3.0 Yaru-olive-dark Yaru-viridian-dark Yaru-sage-dark Yaru-dark Greybird-dark)
WM_THEME=$(pick_dir /usr/share/themes xfwm4 Greybird-dark Greybird)
ICON_THEME=$(pick_dir /usr/share/icons . elementary-xfce-dark elementary-xfce)
echo "  tema GTK: ${GTK_THEME:-(bawaan)}, jendela: ${WM_THEME:-(bawaan)}, ikon: ${ICON_THEME:-(bawaan)}"

WALL_SRC="$REPO/iso/assets/touchgrass-wallpaper.png"
WALL=""
if [ -f "$WALL_SRC" ]; then
    WALL=/usr/share/backgrounds/touchgrass/touchgrass-wallpaper.png
    install -Dm644 "$WALL_SRC" "$WALL"
    # File wallpaper bawaan Xubuntu diarahkan ke wallpaper TouchGrass.
    XUBUNTU_WALL=/usr/share/xfce4/backdrops/xubuntu-wallpaper.png
    if [ -e "$XUBUNTU_WALL" ] || [ -L "$XUBUNTU_WALL" ]; then
        ln -sf "$WALL" "$XUBUNTU_WALL"
        echo "  + $XUBUNTU_WALL -> $WALL"
    fi
else
    echo "  - wallpaper belum ada di iso/assets, dilewati"
fi

# a) Config default XFCE untuk user baru. Lokasi persisnya beda tiap rilis, jadi dicari.
#    set_xfconf_default <nama file xml> <nama property> <nilai>
set_xfconf_default() {
    [ -n "$3" ] || return 0
    for xml in $(grep -rlE "name=\"$2\"" /etc/xdg --include="$1" 2>/dev/null); do
        sed -i -E "s#(name=\"$2\" type=\"string\" value=\")[^\"]*#\1$3#g" "$xml"
        echo "  + $2=$3 di $xml"
    done
    return 0
}
set_xfconf_default xfce4-desktop.xml last-image "$WALL"
set_xfconf_default xfce4-desktop.xml image-path "$WALL"
set_xfconf_default xsettings.xml ThemeName "$GTK_THEME"
set_xfconf_default xsettings.xml IconThemeName "$ICON_THEME"
set_xfconf_default xfwm4.xml theme "$WM_THEME"

# b) Layar login (lightdm-gtk-greeter); file belakangan menimpa yang sebelumnya.
install -d /usr/share/lightdm/lightdm-gtk-greeter.conf.d
{
    echo "[greeter]"
    [ -z "$WALL" ] || echo "background=$WALL"
    [ -z "$GTK_THEME" ] || echo "theme-name=$GTK_THEME"
    [ -z "$ICON_THEME" ] || echo "icon-theme-name=$ICON_THEME"
} > /usr/share/lightdm/lightdm-gtk-greeter.conf.d/99_touchgrass.conf

# c) Login pertama: pasang wallpaper di semua monitor (nama monitor beda tiap laptop/VM),
#    tema, panel hijau gelap, dan ikon aplikasi di desktop. Hanya sekali, supaya pilihan pengguna
#    tidak ditimpa.
cat > /etc/touchgrass/look.conf <<EOF
WALL="$WALL"
GTK_THEME="$GTK_THEME"
WM_THEME="$WM_THEME"
ICON_THEME="$ICON_THEME"
PANEL_RGBA="0.059 0.180 0.133 0.92"
EOF
rm -f /usr/local/bin/touchgrass-set-wallpaper /etc/xdg/autostart/touchgrass-wallpaper.desktop
cat > /usr/local/bin/touchgrass-first-login <<'EOF'
#!/bin/sh
# TouchGrass OS: tampilan default saat login pertama (lihat iso/build.sh langkah 6).
. /etc/touchgrass/look.conf
MARK="$HOME/.config/touchgrass/look-applied"
[ -f "$MARK" ] && exit 0
q() { LC_ALL=C xfconf-query "$@" 2>/dev/null; }
sleep 5
# Laptop atau VM lambat: tunggu sampai panel ada (paling lama 30 detik lagi).
for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
    q -c xfce4-panel -l | grep -q '^/panels/panel-' && break
    sleep 2
done

[ -z "$GTK_THEME" ]  || q -c xsettings -p /Net/ThemeName -n -t string -s "$GTK_THEME"
[ -z "$ICON_THEME" ] || q -c xsettings -p /Net/IconThemeName -n -t string -s "$ICON_THEME"
[ -z "$WM_THEME" ]   || q -c xfwm4 -p /general/theme -n -t string -s "$WM_THEME"

# Panel: latar warna solid hijau gelap semi-transparan.
set -- $PANEL_RGBA
for panel in $(q -c xfce4-panel -l | grep -oE '^/panels/panel-[0-9]+' | sort -u); do
    q -c xfce4-panel -p "$panel/background-style" -n -t uint -s 1
    q -c xfce4-panel -p "$panel/background-rgba" -n \
        -t double -t double -t double -t double -s "$1" -s "$2" -s "$3" -s "$4"
done

# Ikon aplikasi di desktop. Checksum ini menandai launcher sebagai tepercaya; tanpa itu XFCE
# bertanya dulu saat dibuka.
desk="$(xdg-user-dir DESKTOP)"
mkdir -p "$desk"
for app in touchgrass-pomodoro touchgrass-exam touchgrass-settings; do
    icon="$desk/$app.desktop"
    cp "/usr/share/applications/$app.desktop" "$icon" && chmod 755 "$icon" &&
        gio set -t string "$icon" metadata::xfce-exe-checksum "$(sha256sum "$icon" | cut -d' ' -f1)"
done

if [ -n "$WALL" ]; then
    for p in $(q -c xfce4-desktop -l | grep -E '/(last-image|image-path)$'); do
        q -c xfce4-desktop -p "$p" -s "$WALL"
    done
fi
mkdir -p "$(dirname "$MARK")" && touch "$MARK"
EOF
chmod 755 /usr/local/bin/touchgrass-first-login
cat > /etc/xdg/autostart/touchgrass-first-login.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=TouchGrass Tampilan
Exec=/usr/local/bin/touchgrass-first-login
NoDisplay=true
OnlyShowIn=XFCE;
EOF
echo "  + tampilan TouchGrass (wallpaper, tema, panel, ikon desktop)"

# d) Layar booting (Plymouth): logo dan rumput yang tumbuh. Tema bawaan Xubuntu memakai modul
#    yang sama (script.so). initrd sengaja TIDAK dibuat ulang di sini: initrd ISO live berisi
#    casper, dan kalau rusak ISO tidak bisa boot. Dari sini logo muncul saat ISO live dimatikan dan
#    di sistem yang sudah terinstal (initrd-nya dibuat ulang oleh installer). Logo saat ISO live
#    dinyalakan dipasang iso/brand_iso.py sebagai file terpisah.
PLY_SRC="$REPO/iso/plymouth/touchgrass"
PLY_DIR=/usr/share/plymouth/themes/touchgrass
if [ -f "$PLY_SRC/touchgrass.plymouth" ] && ls /usr/lib/*/plymouth/script.so >/dev/null 2>&1; then
    rm -rf "$PLY_DIR"
    install -Dm644 -t "$PLY_DIR" "$PLY_SRC"/*
    update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth \
        "$PLY_DIR/touchgrass.plymouth" 200
    update-alternatives --set default.plymouth "$PLY_DIR/touchgrass.plymouth"
    echo "  + layar booting TouchGrass"
else
    echo "  ! Plymouth atau modul script.so tidak ada, layar booting bawaan dipakai"
fi

# e) Kursor di VirtualBox (VMSVGA dan VBoxSVGA) digambar di dalam layar VM. Bawaannya digambar oleh
#    VirtualBox, dan hilang kalau mouse sedang ditangkap VM (tombol "Capture"). Hanya berlaku untuk
#    kartu grafis VM. Baris Driver wajib ada: tanpa itu Xorg gagal jalan dan desktop tidak muncul.
install -d /etc/X11/xorg.conf.d
cat > /etc/X11/xorg.conf.d/30-touchgrass-cursor.conf <<'EOF'
Section "OutputClass"
    Identifier "TouchGrass kursor VM"
    MatchDriver "vmwgfx|vboxvideo"
    Driver "modesetting"
    Option "SWcursor" "on"
EndSection
EOF
echo "  + kursor digambar di dalam layar VM"

apt-get clean
echo "Selesai. Cek: grep PRETTY_NAME /usr/lib/os-release"
