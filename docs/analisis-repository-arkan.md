# Analisis Repository TouchGrass OS — Anggota 6

**Tanggal analisis:** 21 Desember 2026 (WIB)
**Sumber:** [Nobiyyan/TouchGrass](https://github.com/Nobiyyan/TouchGrass),
Dokumentasi DeepWork OS.docx, dan XUBUNTU_EXAM_MODE.md dari paket PTAJUM.

## Snapshot repository yang diperiksa

| Branch | Commit/status | Temuan |
|---|---|---|
| main | 6eff37ced6485fab8da1a88a0fa10abd3b8b9cb8 | Semua file diunduh dan dibaca. Modul exam-mode, app-blocker, web-blocker, settings dan pomodoro hanya template README; tests hanya .gitkeep. Script ISO berisi implementasi. |
| fursan | fca67c71426e8946ef850516276e332a4d9443ae | Semua perubahan unik diperiksa. Logic Pomodoro + CLI, unit test, state writer, stats, config; kontrak tambahan masih di PR #1. |
| ukur | 0 commit di depan main, 8 di belakang | Tidak ada perubahan unik menurut halaman Branches. Tidak diunduh ulang. |

Analisis berdasarkan snapshot publik; perubahan lokal / belum dipush anggota
lain tidak diketahui. Pekerjaan baru dibangun dari main, tidak menggabungkan
branch anggota lain dan tidak mengubah repo remote.

## Arsitektur yang ditemukan

- Basis Xubuntu 26.04 LTS, remaster dengan Cubic, bahasa Python.
- Root README menugaskan Arkan ke `exam-mode/` dan `tests/`; aturan merge
  melalui PR + 1 review, branch `feat/<modul>-<fitur>`, dilarang push main.
- `iso/build.sh` menambah GTK3/PyGObject, notifikasi, branding, direktori
  runtime, config default. Modul yang memiliki .py disalin ke /opt/touchgrass.
  Launcher / service masih belum dibuat.
- Struktur `common/` belum berisi code, sehingga tidak ada shared library
  yang harus diimpor sebelum membuat modul.
- `docs/kontrak.md` main menentukan lokasi config, timer, exam status dan
  pemilik section; tidak menentukan skema status ujian atau format hash.
- `docs/keputusan.md`: allowlist/blacklist dan privilege daemon perlu
  persetujuan; toolkit belum diputuskan pada main.
- PR #1 (branch fursan): GTK3, heartbeat state timer 5 detik, stale 15 detik,
  catatan belajar lokal. Aturan tersebut belum masuk kontrak main.
- Pomodoro `tgpomodoro` di fursan memakai Engine terpisah dari UI,
  TimerConfig, Path override, JSON atomik, runner teks, tests. GUI menyusul.
  Exam Mode mengikuti pola package + engine + CLI yang serupa tanpa
  mengambil alih file timer atau kode anggota 2.

## Pemetaan pekerjaan Arkan

| Kebutuhan | Implementasi/dokumen | Sisa |
|---|---|---|
| Durasi dan allowlist | `tgexam/config.py`, CLI configure, snapshot sesi | Panel Settings dan pemblokir nyata |
| Kode pengawas dan darurat | `security.py`, `engine.py`, CLI dan GUI | Format hash/otorisasi tim |
| Sisa waktu dan expiry | Engine deadline, status, watcher, GTK | Uji desktop/VM |
| Persisten setelah reboot | State di /var/lib/touchgrass/exam.json, deadline absolut | Autostart boot, permission, uji reboot aktual |
| Jalan keluar darurat | State emergency_override dan policy | Pemblokir harus melepas seluruh blokir |
| QA | `docs/blackbox-testing.md` | Semua hasil aktual, status, bukti belum diisi |
| Panduan satu halaman | `docs/panduan-pemakaian.md` | Isi lintas modul dikonfirmasi tiap anggota |

## Risiko integrasi dan batas pengerjaan

Tidak ada kode Gio/Nawab/Azzuri di branch publik yang dianalisis.
Controller dapat menentukan keputusan allowlist, tetapi tidak menegakkan
pembatasan OS/browser dengan sendirinya. Tidak boleh mengklaim bahwa
pemblokiran, bypass prevention, keamanan, atau startup otomatis sudah
berhasil. Detail teknis tambahan dicatat dalam
[integrasi-exam-mode.md](integrasi-exam-mode.md) sebagai usulan, bukan keputusan
tim yang sudah final. Kontrak asli tetap tidak diubah.
