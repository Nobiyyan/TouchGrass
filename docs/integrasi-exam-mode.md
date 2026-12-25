# Usulan Integrasi Exam Mode — Arkan

> **Arsip.** Sejak 26 Desember 2026 Mode Ujian menjadi Zen Mode tanpa kode pengawas dan
> kode darurat. Yang berlaku: [kontrak.md](kontrak.md) dan [README exam-mode](../exam-mode/README.md).

**Status: kandidat implementasi; perlu disepakati pemilik modul.**
Acuan resmi: [kontrak.md](kontrak.md) pada main commit `6eff37c`.
Usulan kompatibel dengan aturan tambahan branch `fursan` (PR #1) bahwa
Mode Ujian terpisah dari status timer. Dokumen ini tidak mengubah kontrak asli.

## 1. Data dan pemilik

| Data | Lokasi resmi | Pemilik / catatan |
|---|---|---|
| Konfigurasi bersama | `/etc/touchgrass/config.json` | Bagian exam: Settings/Exam Mode; security: Settings/Exam Mode |
| Timer Pomodoro | `/run/touchgrass/state.json` | Hanya Pomodoro yang menulis. Exam Mode tidak mengubahnya. |
| Status ujian | `/var/lib/touchgrass/exam.json` | Ditulis Exam Mode; usulan pembacaan bagi blocker |
| Override dev | `TOUCHGRASS_CONFIG`, `TOUCHGRASS_EXAM` | Yang kedua tambahan lokal, bukan bagian kontrak yang disetujui |

Bagian `exam` dan `security.emergency_hash` menggunakan key kontrak.
Perubahan melalui controller berupa read-modify-write JSON atomik dan lock
`<file>.lock`; Settings perlu mengikuti lock yang sama jika menulis konfigurasi.
Hash atau kode tidak boleh masuk file status.

## 2. Skema status yang diusulkan

Contoh (timestamp hanya ilustrasi, UTC epoch detik):

```json
{
  "version": 1,
  "active": true,
  "started_at": 1797854400,
  "ends_at": 1797858000,
  "duration_min": 60,
  "allow_apps": ["mousepad", "firefox"],
  "allow_sites": ["example.org"],
  "emergency_override": false,
  "end_reason": null,
  "updated_at": 1797854400
}
```

- `active` = sesi masih dijalankan, dengan tenggat `ends_at`.
- Saat mulai, durasi dan allowlist disalin dari config agar perubahan
  eksternal tidak mengubah durasi/daftar sesi aktif.
- `status` menambahkan `remaining_sec` berdasarkan jam saat dibaca; kolom
  ini tidak dipersistenkan agar tidak basi setelah restart.
- `ends_at` tetap saat reboot; waktu mati tetap dihitung. Saat deadline
  tercapai, kondisi efektif expired sekalipun belum ada watcher; watcher
  memperbarui `active=false, end_reason="expired"`.
- `end_reason`: null, expired, supervisor, emergency.
- `emergency_override`: tetap aktif setelah kode darurat berhasil, sampai
  kode pengawas digunakan untuk reset atau mulai ujian baru.
- File hilang pada penggunaan pertama: idle. JSON yang rusak: error,
  bukan otomatis idle. Kebutuhan perilaku fail-open/fail-closed pada
  blocker dan pemulihan file rusak harus disepakati sebelum deployment.

## 3. Integrasi Gio (Application Blocker) dan Nawab (Website Blocker)

Urutan prioritas **usulan** setiap kali pemblokir menilai suatu target:

1. `emergency-off`: lepas seluruh pemblokiran TouchGrass, termasuk Mode
   Fokus; jangan mengubah state Pomodoro.
2. `exam-allowlist`: abaikan aturan blacklist Pomodoro dan terapkan hanya
   allowlist sesi Exam Mode pada aplikasi/situs pengguna.
3. `focus-managed`: jalankan kebijakan Mode Fokus sesuai kontrak, termasuk
   membaca `state.json` milik Pomodoro.

Pada VM dev (dari folder exam-mode):

```bash
python3 -m tgexam policy
python3 -m tgexam policy --app mousepad
python3 -m tgexam policy --site https://example.org
```

CLI mengeluarkan JSON, bukan aksi blokir:

```json
{"mode": "exam-allowlist", "decision": "allow"}
```

`decision` = allow, deny, atau defer (serahkan ke Mode Fokus).
Dalam mode darurat selalu allow, sementara saat tidak ada ujian/override
selalu defer. Pembacaan gagal menghasilkan exit code 1 dan pesan ke stderr;
jangan menafsirkan error sebagai keputusan allow atau deny tanpa aturan tim.
Pemblokir harus mengamati perubahan state/override secara berkala dan melepas
aturan yang sudah diterapkan saat mode berubah. Contoh CLI bisa digunakan untuk
uji integrasi; modul boleh mengimpor fungsi `ExamEngine.current()`,
`policy.policy()` dan `policy.decision()` bila path dan packaging disepakati.

Identifier aplikasi dibandingkan sebagai string tepat; Gio harus menentukan
sumber identifier (process name / desktop ID) dan pengecualian komponen sistem.
Hostname dibandingkan tepat (case-insensitive dan IDNA, tanpa wildcard);
Nawab harus menyepakati normalisasi dan strategi nyata (contoh browser yang
didukung, DNS/akses IP, pelepasan rule). `example.org` tidak otomatis
mencakup `sub.example.org`. UI, desktop, bantuan aksesibilitas, dan komponen
pemulihan harus tetap tersedia. Jangan mematikan proses atau mengubah
jaringan sistem dari Exam Mode sebelum kebijakan, izin dan pengujian disetujui.

## 4. Integrasi Azzuri (Settings)

- Gunakan key exam dan security sesuai kontrak.
- Durasi kandidat: bilangan bulat 1–1440 menit; list harus berisi string;
  aplikasi exact ID, situs exact hostname.
- Hash kandidat: `pbkdf2_sha256$600000$<32 hex salt>$<64 hex digest>`.
  Salt 16 byte acak; digest PBKDF2-HMAC-SHA256 32 byte; kode 6–256 karakter.
  Gunakan `tgexam.security.make_hash(code)` dan `verify(code, hash)` jika
  disepakati. Jangan tampilkan/menyimpan kode plaintext. Format
  `settings_password_hash` bukan tanggung jawab Exam Mode; tidak berubah.
- Awal instalasi kedua kode kosong; pengawas/supervisor mengatur kode berbeda
  sebelum mulai. Kandidat: start, end dan reset membutuhkan kode pengawas;
  emergency menggunakan kode darurat. Ubah kode/config via Exam Mode hanya
  ketika idle; setelah inisialisasi, memerlukan kode pengawas yang ada.
- Settings perlu menonaktifkan edit exam/kode saat ujian aktif dan memakai lock
  yang sama untuk mencegah lost update. Kendali UI boleh memakai controller
  atau antarmuka terpercaya yang akhirnya disepakati.

## 5. Integrasi Rayyan (OS Engineer)

- `iso/build.sh` mendeteksi file Python dan menyalin modul ke
  `/opt/touchgrass/exam-mode`. Dependensi GTK3 sudah dicantumkan di script.
- Kandidat entry point: dari folder modul, `python3 -m tgexam gui`, atau
  `python3 -m tgexam watch` untuk sinkronisasi deadline; belum ada autostart
  terpasang. Service/launcher harus direview dan diintegrasikan Rayyan.
- Status persisten perlu owner/permission yang terlindungi; jika GUI pengguna
  biasa tidak memiliki hak menulis, tentukan IPC/daemon resmi. Jangan
  mempermudah dengan chmod world-writable pada state/config. Root daemon
  dan pengguna tanpa sudo masih berstatus perlu persetujuan menurut
  `docs/keputusan.md`.
- Tentukan jalur pemulihan pengawas/admin dan hindari lockout, kehilangan data,
  atau pematian proses sistem. Uji di VM dengan snapshot sebelum membangun ISO.

## 6. Hal yang perlu review

| Keputusan | Status |
|---|---|
| Allowlist Exam Mode dan prioritas emergency / exam / focus | Usulan, belum final |
| Format `exam.json`, override env, dan deadline absolut | Usulan |
| Format hash dan validasi config | Usulan |
| Auth start/reset/rotasi; durasi 1–1440 menit; override darurat persisten | Usulan |
| GTK 3 | Dipakai sebagai kandidat mengikuti PR #1 dan paket build saat ini; belum merged di kontrak |
| Pemblokiran level OS/browser, pengecualian, error policy, identitas aplikasi | Perlu koordinasi |
| Boot, akun/permission, IPC/daemon, proteksi perubahan jam | Perlu koordinasi |

Setelah persetujuan, gabungkan perubahan kontrak hanya melalui PR dengan
review semua pemilik modul sesuai aturan repository.
