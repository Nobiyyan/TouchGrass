# Kontrak antar modul

## Lokasi (bisa di-override env var supaya bisa dites tanpa root)
- Config: `/etc/touchgrass/config.json` (env: TOUCHGRASS_CONFIG)
- Status timer: `/run/touchgrass/state.json` (env: TOUCHGRASS_STATE)
- Status ujian: `/var/lib/touchgrass/exam.json` (harus bertahan setelah reboot)

## Status timer (ditulis pomodoro, dibaca app-blocker dan web-blocker)
{"state": "focus", "remaining_sec": 1500, "round": 1, "updated_at": "2026-12-03T10:00:00"}

Nilai state: idle | focus | paused | break
Blokir aktif hanya kalau state == "focus".

## Config (satu file, tiap modul pegang section-nya)
{
  "timer":   {"focus_min": 25, "short_break_min": 5, "long_break_min": 15, "rounds": 4},
  "blocklist": {"apps": [], "sites": []},
  "exam":    {"allow_apps": [], "allow_sites": [], "duration_min": 60, "supervisor_hash": ""},
  "security": {"settings_password_hash": "", "emergency_hash": ""},
  "autostart": {"max_apps": 5, "apps": []}
}

## Pemilik section
| Section | Ditulis oleh | Dibaca oleh |
|---|---|---|
| timer | settings | pomodoro |
| blocklist.apps | settings | app-blocker |
| blocklist.sites | settings | web-blocker |
| exam | settings, exam-mode | exam-mode |
| security | settings, exam-mode | semua |
| autostart | settings | sistem |

Perubahan file ini harus lewat PR dan disetujui semua pemilik modul.
