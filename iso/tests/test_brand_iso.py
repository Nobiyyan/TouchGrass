import re
import shutil
import tempfile
import unittest
from pathlib import Path

from brand_iso import (GRUB_THEME, ISO_SPLASH, ISO_THEME_DIR, SPLASH_THEME, TITLE, TITLE_OTHERS, TITLE_PLAIN,
                       TITLE_SAFE, BrandError, brand, brand_config, read_from_iso, splash_archive, update_md5, xorriso)

# grub.cfg dari ISO 1.0 hasil Cubic
CONFIG = """set timeout=30

loadfont unicode

menuentry "Try or Install Xubuntu" {
    set gfxpayload=keep
    linux  /casper/vmlinuz  --- quiet splash
    initrd /casper/initrd.gz
}
menuentry "Xubuntu (safe graphics)" {
    set gfxpayload=keep
    linux  /casper/vmlinuz nomodeset  --- quiet splash
    initrd /casper/initrd.gz
}
grub_platform
if [ "$grub_platform" = "efi" ]; then
menuentry 'Boot from next volume' {
    exit 1
}
menuentry 'UEFI Firmware Settings' {
    fwsetup
}
fi
"""


def entries(text):
    """{judul: isi} dari semua menu."""
    return {title: body for title, body in re.findall(r"^menuentry [\"'](.*?)[\"'] \{\n(.*?)^\}", text, re.M | re.S)}


def read_cpio(data):
    """{nama: (mode, isi)} dari arsip newc."""
    found, at = {}, 0
    while True:
        assert data[at:at + 6] == b"070701", at
        field = [int(data[at + 6 + i * 8:at + 14 + i * 8], 16) for i in range(13)]
        mode, size, length = field[1], field[6], field[11]
        name = data[at + 110:at + 110 + length - 1].decode()
        start = -(-(at + 110 + length) // 4) * 4
        if name == "TRAILER!!!":
            return found
        found[name] = (mode, data[start:start + size])
        at = -(-(start + size) // 4) * 4


class Config(unittest.TestCase):
    def test_main_entry_gets_splash_and_plain_entry_stays_original(self):
        menu, original = entries(brand_config(CONFIG, theme=True)), entries(CONFIG)
        self.assertEqual(list(menu)[:3], [TITLE, TITLE_PLAIN, TITLE_SAFE])
        self.assertIn(f"initrd /casper/initrd.gz {ISO_SPLASH}\n", menu[TITLE])
        self.assertEqual(menu[TITLE_PLAIN], original["Try or Install Xubuntu"])
        self.assertEqual(menu[TITLE_SAFE], original["Xubuntu (safe graphics)"])

    def test_only_one_choice_outside_the_submenu(self):
        for theme in (True, False):
            main, others = brand_config(CONFIG, theme).split(f'submenu "{TITLE_OTHERS}" {{\n')
            self.assertEqual(list(entries(main)), [TITLE])
            self.assertEqual(list(entries(others)), [TITLE_PLAIN, TITLE_SAFE, "Boot dari media berikutnya",
                                                     "Pengaturan UEFI"])
            self.assertTrue(others.endswith("\nfi\n}\n"))  # pilihan UEFI tetap di dalam if efi ... fi
            self.assertNotRegex(others, r"(?m)^grub_platform")  # perintah yang tidak ada: layar tertahan
            self.assertIn('if [ "$grub_platform" = "efi" ]; then', others)
            self.assertEqual(others.count("{"), others.count("}") - 1)

    def test_other_entries_keep_their_commands(self):
        menu = entries(brand_config(CONFIG, theme=True))
        self.assertEqual([body.strip() for body in list(menu.values())[3:]], ["exit 1", "fwsetup"])

    def test_theme_is_loaded_before_the_menu_only_when_asked(self):
        themed, plain = brand_config(CONFIG, theme=True), brand_config(CONFIG, theme=False)
        self.assertLess(themed.index("set theme="), themed.index("menuentry"))
        self.assertIn("set timeout=30", themed)
        self.assertIn("export theme", themed)
        self.assertNotIn(ISO_THEME_DIR, plain)
        self.assertIn(ISO_SPLASH, plain)

    def test_original_initrd_name_does_not_matter(self):
        text = brand_config(CONFIG.replace("initrd.gz", "initrd"), theme=True)
        self.assertIn(f"initrd /casper/initrd {ISO_SPLASH}\n", text)

    def test_refuses_second_run_and_unknown_menu(self):
        for text in (brand_config(CONFIG, theme=True), brand_config(CONFIG, theme=False), "", "set timeout=1\n"):
            with self.assertRaises(BrandError):
                brand_config(text, theme=True)


class Splash(unittest.TestCase):
    def test_archive_holds_theme_and_default_link(self):
        data = splash_archive(SPLASH_THEME)
        self.assertEqual(len(data) % 4, 0)
        files, base = read_cpio(data), "usr/share/plymouth/themes"
        for path in SPLASH_THEME.iterdir():
            self.assertEqual(files[f"{base}/touchgrass/{path.name}"], (0o100644, path.read_bytes()))
        self.assertEqual(files[f"{base}/default.plymouth"],
                         (0o120777, f"/{base}/touchgrass/touchgrass.plymouth".encode()))


class Md5(unittest.TestCase):
    def test_replaces_changed_and_adds_new(self):
        text = update_md5("aaa  ./boot/grub/grub.cfg\nbbb  ./casper/vmlinuz\n", {"/boot/grub/grub.cfg": b"", "/baru": b""})
        empty = "d41d8cd98f00b204e9800998ecf8427e"
        self.assertEqual(text, f"{empty}  ./boot/grub/grub.cfg\nbbb  ./casper/vmlinuz\n{empty}  ./baru\n")


class ThemeFiles(unittest.TestCase):
    """Gambar yang lupa di-commit baru ketahuan saat ISO boot, jadi dicek di sini."""

    def test_grub_theme_is_complete(self):
        text = (GRUB_THEME / "theme.txt").read_text(encoding="utf-8")
        for pattern in re.findall(r'"([\w*]+\.png)"', text):
            self.assertTrue(list(GRUB_THEME.glob(pattern)), pattern)
        for name in ("item.pf2", "hint.pf2", "loading.png"):
            self.assertTrue((GRUB_THEME / name).is_file(), name)
        for style in ("item", "select"):
            self.assertEqual(len(list(GRUB_THEME.glob(f"{style}_*.png"))), 9)

    def test_theme_fonts_match_the_names_inside_the_files(self):
        names = {(GRUB_THEME / f).read_bytes().split(b"NAME", 1)[1][4:].split(b"\0", 1)[0].decode()
                 for f in ("item.pf2", "hint.pf2")}
        used = set(re.findall(r'font = "(.+?)"', (GRUB_THEME / "theme.txt").read_text(encoding="utf-8")))
        self.assertEqual(used, names)

    def test_splash_images_exist(self):
        script = (SPLASH_THEME / "touchgrass.script").read_text(encoding="utf-8")
        frames = int(re.search(r"frame_count = (\d+)", script)[1])
        for name in ("logo.png", "leaf.png", *(f"grass-{i}.png" for i in range(frames))):
            self.assertTrue((SPLASH_THEME / name).is_file(), name)

    def test_shared_images_are_identical(self):
        for name in ("logo.png", "leaf.png"):
            self.assertEqual((GRUB_THEME / name).read_bytes(), (SPLASH_THEME / name).read_bytes(), name)


@unittest.skipUnless(shutil.which("xorriso"), "butuh xorriso")
class WholeIso(unittest.TestCase):
    def test_new_iso_has_everything_and_source_is_untouched(self):
        with tempfile.TemporaryDirectory() as name:
            root, source, target = Path(name, "isi"), Path(name, "asal.iso"), Path(name, "hasil.iso")
            for path, text in (("boot/grub/grub.cfg", CONFIG), ("casper/initrd.gz", "asli"),
                               ("md5sum.txt", "aaa  ./casper/initrd.gz\n")):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(text, encoding="utf-8")
            xorriso("-outdev", source, "-map", root, "/", "-commit", "-end")
            before = source.read_bytes()
            brand(source, target)
            self.assertEqual(source.read_bytes(), before)
            files = read_from_iso(target, ("/boot/grub/grub.cfg", "/casper/initrd.gz", "/md5sum.txt", ISO_SPLASH,
                                           f"{ISO_THEME_DIR}/theme.txt"), Path(name))
            self.assertEqual(files["/casper/initrd.gz"], b"asli")
            self.assertEqual(files[ISO_SPLASH], splash_archive(SPLASH_THEME))
            self.assertIn(TITLE, files["/boot/grub/grub.cfg"].decode())
            self.assertIn(f"  .{ISO_SPLASH}", files["/md5sum.txt"].decode())
            self.assertEqual(sorted(p.name for p in Path(name).glob("*.iso*")), ["asal.iso", "hasil.iso"])
            with self.assertRaises(BrandError):
                brand(target, Path(name, "lagi.iso"))


if __name__ == "__main__":
    unittest.main()
