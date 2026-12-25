#!/usr/bin/env python3
"""Pasang menu GRUB dan logo booting TouchGrass ke ISO hasil Cubic.

    python3 iso/brand_iso.py touchgrass-os-1.1-amd64.iso [folder tujuan atau nama ISO hasil]

Dijalankan di terminal biasa (bukan terminal Cubic) setelah Cubic selesai. ISO asal tidak
diubah; hasilnya ISO baru dengan akhiran -branded. Butuh xorriso (ikut terpasang bersama Cubic).

Yang ditambahkan ke ISO:
  /boot/grub/themes/touchgrass/   tema menu GRUB
  /casper/touchgrass-splash.img   tema Plymouth, dimuat GRUB setelah initrd asli
Kernel, initrd asli, dan isi sistem (squashfs) tidak disentuh. Menu "tanpa logo booting" memakai
initrd asli saja, jadi ISO tetap bisa dipakai kalau logonya bermasalah.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ISO_DIR = Path(__file__).resolve().parent
GRUB_THEME = ISO_DIR / "grub" / "touchgrass"
SPLASH_THEME = ISO_DIR / "plymouth" / "touchgrass"

ISO_THEME_DIR = "/boot/grub/themes/touchgrass"
ISO_SPLASH = "/casper/touchgrass-splash.img"
CONFIGS = ("/boot/grub/grub.cfg", "/boot/grub/loopback.cfg")
MARK = "# --- TouchGrass"

TITLE = "Coba atau Instal TouchGrass OS"
TITLE_PLAIN = "TouchGrass OS (tanpa logo booting)"
TITLE_SAFE = "TouchGrass OS (grafis aman)"
OTHER_TITLES = {"Boot from next volume": "Boot dari media berikutnya", "UEFI Firmware Settings": "Pengaturan UEFI"}

# Kalau salah satu baris gagal, GRUB tetap menampilkan menu teks biasa.
THEME_BLOCK = f"""{MARK}: tema menu
set tgtheme={ISO_THEME_DIR}
loadfont $tgtheme/item.pf2
loadfont $tgtheme/hint.pf2
set gfxterm_font="GNU Unifont Regular 16"
if [ "$grub_platform" = "pc" ]; then
    set gfxmode=1280x720,1024x768,auto
else
    set gfxmode=auto
fi
insmod all_video
insmod gfxterm
insmod gfxmenu
insmod png
if terminal_output gfxterm; then
    background_color "#013126"
    set theme=$tgtheme/theme.txt
fi
# --- akhir tema

"""
# Selama kernel dimuat, logo tetap tampil di tempatnya. Tanpa clear, GRUB tidak menggambar ulang layar.
LOADING = f"""    if [ -n "$theme" ]; then
        background_image -m normal {ISO_THEME_DIR}/loading.png
        clear
    fi
"""

ENTRY = re.compile(r"""^menuentry\s+(["'])(?P<title>.*?)\1(?P<opts>[^{\n]*)\{\n(?P<body>.*?)^\}[ \t]*\n?""", re.M | re.S)
INITRD = re.compile(r"^(\s*initrd\s+\S+)[ \t]*$", re.M)


class BrandError(Exception):
    """Kesalahan yang pesannya boleh langsung ditampilkan."""


# ---------- isi yang dipasang ----------
def brand_config(text: str, theme: bool) -> str:
    """Ganti nama menu, tambahkan logo booting ke menu utama, dan sisipkan menu cadangan."""
    if MARK in text or ISO_SPLASH in text:
        raise BrandError("ISO ini sudah pernah dipasangi tema. Pakai ISO asli dari Cubic.")
    done = []

    def entry(match) -> str:
        body, opts = match["body"], match["opts"]
        if "/casper/" not in body or not INITRD.search(body):
            title = OTHER_TITLES.get(match["title"], match["title"])  # bukan menu sistem, isinya tetap
            return f'menuentry "{title}"{opts}{{\n{body}}}\n'
        if "nomodeset" in body:
            return f'menuentry "{TITLE_SAFE}"{opts}{{\n{body}}}\n'
        if done:
            return match[0]
        done.append(True)
        with_splash = (LOADING if theme else "") + INITRD.sub(rf"\1 {ISO_SPLASH}", body, count=1)
        return (f'menuentry "{TITLE}"{opts}{{\n{with_splash}}}\n'
                f'menuentry "{TITLE_PLAIN}"{opts}{{\n{body}}}\n')

    result = ENTRY.sub(entry, text)
    if not done:
        raise BrandError("Menu boot ISO tidak dikenali, jadi tidak ada yang diubah.")
    if theme:
        result = re.sub(r"^menuentry", lambda m: THEME_BLOCK + m[0], result, count=1, flags=re.M)
    return result


def cpio_newc(entries) -> bytes:
    """Arsip initramfs dari [(nama, mode, isi)]. Pemilik semua file root."""
    out = bytearray()
    for ino, (name, mode, data) in enumerate([*entries, ("TRAILER!!!", 0, b"")], 1):
        raw = name.encode() + b"\0"
        links = 2 if mode >> 12 == 0o04 else 1
        fields = (ino, mode, 0, 0, links, 0, len(data), 0, 0, 0, 0, len(raw), 0)
        out += b"070701" + "".join(f"{v:08X}" for v in fields).encode() + raw
        out += b"\0" * (-len(out) % 4) + data
        out += b"\0" * (-len(out) % 4)
    return bytes(out)


def splash_archive(theme: Path) -> bytes:
    """Tema Plymouth + tautan default.plymouth. Diurai kernel di atas isi initrd asli."""
    base = "usr/share/plymouth/themes"
    entries = [(f"{base}/touchgrass", 0o040755, b"")]
    entries += [(f"{base}/touchgrass/{f.name}", 0o100644, f.read_bytes()) for f in sorted(theme.iterdir())]
    entries.append((f"{base}/default.plymouth", 0o120777, f"/{base}/touchgrass/touchgrass.plymouth".encode()))
    return cpio_newc(entries)


def update_md5(text: str, files: dict[str, bytes]) -> str:
    """md5sum.txt dipakai ISO untuk memeriksa dirinya sendiri saat booting."""
    sums = {f".{path}": hashlib.md5(data).hexdigest() for path, data in files.items()}
    lines = []
    for line in text.splitlines():
        name = line.split(None, 1)[1].strip() if len(line.split(None, 1)) == 2 else ""
        lines.append(f"{sums.pop(name)}  {name}" if name in sums else line)
    return "\n".join([*lines, *(f"{md5}  {name}" for name, md5 in sorted(sums.items()))]) + "\n"


# ---------- xorriso ----------
def xorriso(*args) -> str:
    done = subprocess.run(["xorriso", "-abort_on", "FAILURE", *map(str, args)], capture_output=True, text=True,
                          errors="replace")
    if done.returncode != 0:
        raise BrandError("xorriso gagal:\n" + "\n".join((done.stdout + done.stderr).strip().splitlines()[-12:]))
    return done.stdout + done.stderr


def read_from_iso(iso: Path, paths, folder: Path) -> dict[str, bytes]:
    """Isi file di ISO. File yang tidak ada dilewati."""
    found = {}
    for number, path in enumerate(paths):
        target = folder / f"baca-{number}"
        try:
            xorriso("-osirrox", "on", "-indev", iso, "-extract", path, target)
        except BrandError:
            continue
        found[path] = target.read_bytes()
    return found


def boot_images(iso: Path) -> list[str]:
    """Jenis boot di ISO, mis. ['BIOS', 'UEFI']."""
    report = xorriso("-indev", iso, "-report_el_torito", "plain")
    return re.findall(r"^El Torito boot img :\s+\d+\s+(\S+)", report, re.M)


def brand(source: Path, target: Path) -> None:
    for folder in (GRUB_THEME, SPLASH_THEME):
        if not folder.is_dir():
            raise BrandError(f"Folder tema tidak ada: {folder}")
    free, needed = shutil.disk_usage(target.parent).free, source.stat().st_size + 200_000_000
    if free < needed:
        raise BrandError(f"Ruang di {target.parent} kurang: butuh {needed / 1e9:.1f} GB, tersisa {free / 1e9:.1f} GB.")

    with tempfile.TemporaryDirectory(prefix="touchgrass-") as name:
        work = Path(name)
        old = read_from_iso(source, (*CONFIGS, "/md5sum.txt"), work)
        if CONFIGS[0] not in old:
            raise BrandError("ISO ini tidak berisi /boot/grub/grub.cfg.")
        new = {path: brand_config(old[path].decode("utf-8"), theme=path == CONFIGS[0]).encode()
               for path in CONFIGS if path in old}
        new[ISO_SPLASH] = splash_archive(SPLASH_THEME)
        new.update({f"{ISO_THEME_DIR}/{f.name}": f.read_bytes() for f in sorted(GRUB_THEME.iterdir())})
        if "/md5sum.txt" in old:
            new["/md5sum.txt"] = update_md5(old["/md5sum.txt"].decode("utf-8"), new).encode()

        maps = []
        for number, (path, data) in enumerate(new.items()):
            local = work / f"tulis-{number}"
            local.write_bytes(data)
            local.chmod(0o444)
            maps += ["-map", local, path]

        print(f"Menulis {target}. Butuh beberapa menit, jangan ditutup...", flush=True)
        part = target.with_name(target.name + ".part")
        part.unlink(missing_ok=True)
        try:
            xorriso("-indev", source, "-outdev", part, "-boot_image", "any", "replay", "-uid", 0, "-gid", 0,
                    "-overwrite", "on", *maps, "-commit", "-end")
            # Baca ulang dari hasilnya: isi file dan jenis boot harus sesuai sebelum dianggap jadi.
            if read_from_iso(part, new, work) != new:
                raise BrandError("Isi ISO hasil tidak sesuai yang ditulis.")
            before, after = boot_images(source), boot_images(part)
            if before != after:
                raise BrandError(f"Cara boot berubah: {before} menjadi {after}.")
            part.replace(target)
        finally:
            part.unlink(missing_ok=True)
    print(f"Selesai: {target}\nBisa boot lewat: {', '.join(after) or 'tidak ada'}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Pasang menu GRUB dan logo booting TouchGrass ke ISO hasil Cubic.")
    parser.add_argument("iso", type=Path, help="ISO hasil Cubic")
    parser.add_argument("tujuan", type=Path, nargs="?", help="folder atau nama ISO hasil (bawaan: di samping ISO asal)")
    args = parser.parse_args()
    source, target = args.iso, args.tujuan or args.iso.parent
    if target.is_dir():
        target = target / f"{source.stem}-branded.iso"
    try:
        if not shutil.which("xorriso"):
            raise BrandError("xorriso belum terpasang. Jalankan: sudo apt install xorriso")
        if not source.is_file():
            raise BrandError(f"ISO tidak ditemukan: {source}")
        if not target.parent.is_dir():
            raise BrandError(f"Folder tujuan tidak ada: {target.parent}")
        if target.exists():
            raise BrandError(f"Sudah ada: {target}. Hapus dulu atau pilih nama lain.")
        brand(source, target)
    except (BrandError, OSError) as exc:
        print(f"Gagal: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
