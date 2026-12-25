#!/usr/bin/env python3
"""Pemblokir aplikasi: menutup aplikasi pilihan selama sesi fokus."""
import configparser
import glob
import os
import shlex
import tkinter as tk
from tkinter import messagebox

import psutil

FOLDER_APLIKASI = [
    "/usr/share/applications",
    "/var/lib/snapd/desktop/applications",
    os.path.expanduser("~/.local/share/applications"),
]
# Proses penting yang tidak boleh ditutup
DILINDUNGI = {"python3", "bash", "sh", "env", "snap", "flatpak", "sudo", "pkexec",
              "xfce4-session", "xfce4-panel", "xfwm4", "xfdesktop", "Xorg"}
# Aplikasi yang nama prosesnya berbeda dengan nama perintahnya
ALIAS = {"libreoffice": {"soffice.bin"}}


def daftar_aplikasi():
    """Baca menu aplikasi, hasilnya {nama tampilan: nama proses}."""
    hasil = {}
    for folder in FOLDER_APLIKASI:
        for berkas in glob.glob(os.path.join(folder, "*.desktop")):
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                cp.read(berkas, encoding="utf-8")
                entri = cp["Desktop Entry"]
                if entri.get("NoDisplay", "false").lower() == "true":
                    continue
                bagian = shlex.split(entri["Exec"])
                # lewati "env" dan pengaturan seperti VAR=nilai
                while bagian and (os.path.basename(bagian[0]) == "env" or "=" in bagian[0]):
                    bagian.pop(0)
                perintah = os.path.basename(bagian[0])
                if perintah not in DILINDUNGI:
                    hasil[entri["Name"]] = perintah
            except (configparser.Error, KeyError, ValueError, IndexError, UnicodeError):
                continue
    return dict(sorted(hasil.items(), key=lambda x: x[0].lower()))


def tutup_aplikasi(target):
    """Tutup semua proses milik pengguna yang termasuk daftar target."""
    for p in psutil.process_iter(["pid", "name", "cmdline", "uids"]):
        try:
            if p.info["pid"] == os.getpid() or p.info["uids"].real != os.getuid():
                continue
            cmd = p.info["cmdline"] or []
            nama = {p.info["name"]} | {os.path.basename(c) for c in cmd[:2]}
            if nama & target:
                p.terminate()
        except (psutil.Error, AttributeError):
            continue


class Aplikasi:
    def __init__(self, jendela):
        self.jendela = jendela
        self.apps = daftar_aplikasi()
        self.target = set()
        self.jadwal = None

        jendela.title("Focus Blocker")
        jendela.geometry("360x460")
        tk.Label(jendela, text="Klik aplikasi yang mau diblokir").pack(pady=8)
        self.daftar = tk.Listbox(jendela, selectmode=tk.MULTIPLE)
        for nama in self.apps:
            self.daftar.insert(tk.END, nama)
        self.daftar.pack(fill=tk.BOTH, expand=True, padx=10)
        self.tombol = tk.Button(jendela, text="Mulai Fokus", command=self.ubah)
        self.tombol.pack(pady=8)
        self.status = tk.Label(jendela, text="Tidak sedang fokus")
        self.status.pack(pady=(0, 8))

    def ubah(self):
        if self.jadwal:
            self.selesai()
        else:
            self.mulai()

    def mulai(self):
        """Dipanggil saat pomodoro dinyalakan."""
        pilihan = [self.daftar.get(i) for i in self.daftar.curselection()]
        if not pilihan:
            messagebox.showinfo("Focus Blocker", "Pilih minimal satu aplikasi.")
            return
        if not messagebox.askyesno("Focus Blocker",
                                   "Aplikasi pilihan akan ditutup. Sudah disimpan?"):
            return
        self.target = set()
        for nama in pilihan:
            perintah = self.apps[nama]
            self.target |= {perintah} | ALIAS.get(perintah, set())
        self.daftar.config(state=tk.DISABLED)
        self.tombol.config(text="Selesai")
        self.status.config(text="Sedang fokus")
        self.pantau()

    def pantau(self):
        tutup_aplikasi(self.target)
        self.jadwal = self.jendela.after(2000, self.pantau)

    def selesai(self):
        """Dipanggil saat pomodoro berhenti."""
        self.jendela.after_cancel(self.jadwal)
        self.jadwal = None
        self.daftar.config(state=tk.NORMAL)
        self.tombol.config(text="Mulai Fokus")
        self.status.config(text="Tidak sedang fokus")


if __name__ == "__main__":
    root = tk.Tk()
    Aplikasi(root)
    root.mainloop()
