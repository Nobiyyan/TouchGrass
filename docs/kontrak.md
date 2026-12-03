# Kontrak antar modul

## Lokasi
- Config: `/etc/touchgrass/config.json`
- Socket: `/run/touchgrass/touchgrass.sock`

## Format pesan (JSON per baris)
Request:
```json
{"cmd": "start"}
{"cmd": "pause"}
{"cmd": "resume"}
{"cmd": "stop"}
{"cmd": "status"}
```
Response:
```json
{"ok": true, "state": "focus", "remaining_sec": 1500, "round": 1}
```

## Struktur config
```json
{
  "timer": {"focus_min": 25, "short_break_min": 5, "long_break_min": 15, "rounds": 4},
  "blocklist": {"apps": [], "sites": []},
  "allowlist_exam": {"apps": [], "sites": []},
  "password_hash": ""
}
```

## Pemilik modul
| Modul | Penanggung jawab |
|---|---|
| daemon | |
| blocker | |
| ui | |
| iso | |
| security / ujian | |
