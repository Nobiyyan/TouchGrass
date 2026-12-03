# TouchGrass OS 🌱

Distro Linux untuk mahasiswa dan pelajar yang mau fokus belajar: Pomodoro timer,
pemblokir aplikasi dan situs pengganggu, dan Mode Ujian.

> Based on Xubuntu 26.04 LTS. Proyek UAS Sistem Operasi.

## Fitur
- Pomodoro Timer
- Mode Fokus (blokir aplikasi dan situs)
- Mode Ujian
- Panel Pengaturan
- Catatan Belajar
- Paket Aplikasi Belajar

## Struktur repo
| Folder | Isi |
|---|---|
| `docs/` | Dokumentasi, arsitektur, kontrak antar modul |
| `packages/touchgrass/` | Kode fitur (daemon, ui, config) dan metadata paket .deb |
| `iso/` | Skrip build ISO dan aset (wallpaper, logo) |
| `tests/` | Pengujian |

## Cara build ISO
Lihat `iso/build.sh` dan `docs/arsitektur.md`.

## Cara kontribusi
1. Ambil issue di tab Issues / Projects
2. Bikin branch: `feat/nama-fitur`
3. Commit: `feat: ...`, `fix: ...`, `docs: ...`
4. Buka Pull Request, minta 1 review
5. Jangan push langsung ke `main`, dan jangan commit file ISO

## Tim
| Nama | Peran |
|---|---|
| | Integrator / ISO |
| | Core daemon |
| | Blocker |
| | UI |
| | Keamanan / Ujian / Dokumentasi |
