# TouchGrass OS 🌱

Distro Linux (remaster Xubuntu 26.04 LTS) untuk mahasiswa dan pelajar:
Pomodoro, pemblokir aplikasi dan situs, dan Mode Ujian.

> Based on Xubuntu. Proyek UAS Sistem Operasi.

## Tim dan modul
| Anggota | Peran | Folder |
|---|---|---|
| Rayyan | Project Leader & OS Engineer | `iso/`, `docs/` |
| Ukur | Pomodoro Timer Developer | `pomodoro/` |
| Gio | Application Blocker Developer | `app-blocker/` |
| 4 | Website Blocker Developer | `web-blocker/` |
| 5 | Settings & UI Developer | `settings/` |
| 6 | Exam Mode Developer & QA | `exam-mode/`, `tests/` |

## Aturan main
1. Satu issue, satu penanggung jawab
2. Branch: `feat/<modul>-<fitur>`, contoh `feat/pomodoro-timer`
3. Commit: `feat:`, `fix:`, `docs:`, `test:`
4. Merge hanya lewat Pull Request + 1 review
5. Dilarang push ke `main`, dilarang commit file ISO
6. Kontrak antar modul ada di `docs/kontrak.md`
