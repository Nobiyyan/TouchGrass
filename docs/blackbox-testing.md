# Dokumen Pengujian Black-Box Testing — TouchGrass OS

**Koordinator:** Arkan (Anggota 6 — Exam Mode Developer & QA)
**Tujuan:** memvalidasi perilaku yang dapat diamati pengguna berdasarkan kebutuhan
DeepWork OS dan kontrak antarmodul, tanpa memeriksa algoritma internal.
**Status:** rencana pengujian; hasil aktual sengaja dikosongkan.

## 1. Identitas pelaksanaan

| Item | Isian |
|---|---|
| Versi ISO/build/commit | |
| Tanggal pengujian | |
| Penguji | |
| VM/perangkat | |
| Versi Xubuntu/XFCE | |
| Browser & versi | |
| Lingkungan dan konfigurasi uji | |
| Issue/PR terkait | |

## 2. Metode dan ketentuan

- **Equivalence partitioning:** input valid, invalid, kosong, serta target
  dalam/luar daftar sesuai aturan modul.
- **Boundary value analysis:** batas durasi, putaran, jumlah auto-start, dan
  transisi satu detik sebelum/saat/selepas tenggat.
- **State transition:** idle, focus, paused, break; Exam Mode aktif, selesai,
  override darurat, dan pemulihan setelah restart.
- **Decision table:** kombinasi ujian aktif / darurat / fokus dan keanggotaan
  daftar aplikasi/situs.
- Gunakan VM Xubuntu dengan snapshot; gunakan akun/data uji, bukan password
  atau situs pribadi. Uji pemblokiran/reboot pada VM yang dapat dipulihkan.
- Catat persis output/pesan/efek yang teramati; status diisi Pass, Fail,
  Blocked, atau N/A *setelah* eksekusi. Bukti berupa screenshot atau referensi
  log/issue bila diperlukan. Jangan mengisi berdasarkan dugaan.
- Pengujian UI mengacu pada fungsi yang dipersyaratkan, bukan teks tombol
  yang belum disepakati. CLI `tgexam` menjadi antarmuka uji controller saat
  GUI atau modul lintas bagian belum siap.
- Kasus bertanda **[Usulan]** mengacu pada
  [integrasi-exam-mode.md](integrasi-exam-mode.md) atau PR #1 fursan yang belum
  menjadi keputusan kontrak final; konfirmasi sebelum pelaksanaan formal.
- Implementasi pemblokir dan pengaturan masih menunggu integrasi; semua
  kolom hasil, status, dan bukti di bawah kosong.

## 3. Exam Mode — pengujian fungsional utama

Prasyarat dasar: lingkungan VM uji, config sesuai kontrak, dua kode uji
berbeda dibuat dengan `set-codes`; contoh app diizinkan `mousepad` dan
`firefox`, situs `example.org`; aplikasi/situs uji lain tidak diizinkan.
Untuk pengujian controller awal gunakan direktori dev di README exam-mode;
untuk uji efek nyata gunakan build terintegrasi.

| ID | Skenario dan langkah/input | Hasil yang diharapkan | Hasil aktual | Status | Bukti/catatan |
|---|---|---|---|---|---|
| EX-01 | Saat idle, buka Mode Ujian. | Status tidak aktif, durasi dan allowlist sesuai pengaturan. | | | |
| EX-02 | Atur durasi 1 menit, daftar aplikasi mousepad dan situs example.org; simpan. | Pengaturan tersimpan dan muncul kembali saat aplikasi dibuka ulang. | | | |
| EX-03 | [Usulan] Input durasi 0; lalu -1, 1,5 dan nilai bukan angka. | Input tidak valid ditolak tanpa mengubah pengaturan terakhir yang valid. | | | |
| EX-04 | [Usulan] Input batas durasi 1 dan 1440; lalu 1441 menit. | 1 dan 1440 diterima; 1441 ditolak. | | | |
| EX-05 | [Usulan] Isi allowlist dengan domain wildcard atau string kosong sebagai item. | Input tidak valid ditolak, pengaturan sebelumnya tetap. | | | |
| EX-06 | Gunakan konfigurasi awal dengan hash kosong; coba mulai ujian. | Ujian belum aktif; pengguna diminta menyiapkan kode. | | | |
| EX-07 | [Usulan] Saat mengatur kode, masukkan kode pengawas/darurat yang sama atau konfirmasi yang berbeda dari kode awal. | Pengaturan kode ditolak tanpa menggantikan kode valid lama. | | | |
| EX-08 | [Usulan] Mulai ujian dengan kode pengawas yang benar. | Ujian aktif; countdown mulai sesuai durasi dan daftar izin sesi. | | | |
| EX-09 | [Usulan] Coba mulai dengan kode pengawas salah. | Perintah ditolak, ujian tetap tidak aktif. | | | |
| EX-10 | Saat sedang ujian, coba mulai lagi. | Tidak membuat sesi kedua atau mereset tenggat. | | | |
| EX-11 | Amati countdown beberapa detik. | Sisa waktu berkurang dan tidak negatif. | | | |
| EX-12 | Tunggu sampai countdown mencapai nol (amati sebelum, tepat, dan sesudah tenggat). | Mode berakhir otomatis; countdown nol; kebijakan normal kembali. | | | |
| EX-13 | Saat ujian aktif, masukkan kode pengawas salah saat akan mengakhiri. | Ujian tetap aktif; sisa waktu berjalan; tidak ada pelepasan sesi. | | | |
| EX-14 | Saat ujian aktif, gunakan kode pengawas benar. | Ujian selesai; countdown nol; pembatasan Mode Ujian dilepas. | | | |
| EX-15 | Batalkan dialog kode pengawas tanpa memasukkan kode. | Dialog tertutup tanpa mengakhiri ujian. | | | |
| EX-16 | Tutup jendela Mode Ujian, lalu buka kembali sebelum tenggat. | Sesi tetap aktif dan sisa waktu sesuai waktu berjalan, tidak kembali ke durasi awal. | | | |
| EX-17 | Restart VM sebelum tenggat. Buka kembali Mode Ujian. | Status aktif dipulihkan dengan deadline semula; pembatasan kembali berlaku setelah boot jika integrasi service tersedia. | | | |
| EX-18 | Matikan VM hingga melewati tenggat, lalu nyalakan. | [Usulan deadline absolut] Ujian telah selesai dan tidak mengunci sesi baru. | | | |
| EX-19 | [Usulan] Saat ujian, coba ubah durasi/allowlist/kode melalui pengaturan. | Perubahan ditolak; sesi yang berjalan dan kode valid tidak berubah. | | | |
| EX-20 | Saat ujian aktif, gunakan kode darurat salah. | Ujian tetap aktif dan pembatasan tetap berlaku. | | | |
| EX-21 | Saat ujian aktif, gunakan kode darurat benar. | Ujian selesai; seluruh blokir TouchGrass dilepas, termasuk blokir Fokus jika aktif, setelah integrasi. | | | |
| EX-22 | [Usulan] Setelah kode darurat benar, tutup/buka modul atau reboot, kemudian masukkan kode pengawas valid untuk reset. | Override tetap aktif hingga reset; setelah reset kebijakan Fokus normal kembali. | | | |
| EX-23 | [Usulan] Setelah override aktif, coba reset dengan kode pengawas salah. | Override tetap aktif. | | | |
| EX-24 | [Usulan] Di direktori dev terisolasi, jalankan modul dengan file config yang bukan JSON valid. | Pesan kesalahan jelas, tidak membuat sesi atau menimpa file rusak. | | | |
| EX-25 | [Usulan] Jalankan dengan status ujian rusak pada VM snapshot. | Status error terlihat; tidak diam-diam menyatakan ujian selesai. Pemulihan dilakukan pengelola sesuai SOP tim. | | | |
| EX-26 | Pada GUI kode, ketik kode uji. Batalkan lalu buka lagi. | Isi kode disamarkan dan tidak tampil dalam pesan atau status publik. | | | |

## 4. Allowlist dan integrasi pemblokir

**Prasyarat** untuk efek nyata: aplikasi/situs telah terintegrasi dengan
Exam Mode (Gio/Nawab); daftar izin dan aturan prioritas disetujui; VM aman.
Controller CLI `policy` hanya menguji keputusan JSON, bukan penegakan nyata.
Kasus berikut mengasumsikan usulan blacklist untuk Fokus, allowlist untuk Ujian.

| ID | Skenario dan langkah/input | Hasil yang diharapkan | Hasil aktual | Status | Bukti/catatan |
|---|---|---|---|---|---|
| IN-01 | Ujian aktif; buka mousepad yang ada dalam allowlist. | Aplikasi dapat digunakan. | | | |
| IN-02 | Ujian aktif; buka aplikasi uji lain yang tidak diizinkan. | Akses aplikasi ditolak atau aplikasi ditutup sesuai mekanisme, dengan pemberitahuan. | | | |
| IN-03 | Ujian aktif; buka example.org dari browser target. | Situs yang diizinkan dapat diakses. | | | |
| IN-04 | Ujian aktif; buka situs uji yang tidak diizinkan. | Situs diblokir. | | | |
| IN-05 | [Usulan] Query situs dengan kapitalisasi berbeda; query domain/subdomain yang bukan anggota daftar. | Hostname sama diizinkan; hostname lain ditolak sesuai exact match. | | | |
| IN-06 | [Usulan] Pomodoro dalam focus; mulai ujian; aplikasi di allowlist ujian tetapi di blacklist fokus. | Prioritas ujian: aplikasi diizinkan. | | | |
| IN-07 | [Usulan] Pomodoro idle/paused/break saat ujian; coba akses target yang tidak diizinkan. | Ujian tetap membatasi target, tidak bergantung pada state timer. | | | |
| IN-08 | [Usulan] Saat focus dan exam ada, masukkan kode darurat yang benar. | Semua pemblokiran dilepas; status timer tetap dikelola Pomodoro. | | | |
| IN-09 | [Usulan] Sesi ujian berakhir melalui timer/kode pengawas ketika Pomodoro masih focus. | Mode Ujian berhenti, blacklist Fokus kembali berlaku. | | | |
| IN-10 | Uji cara keluar yang tersedia dari antarmuka ujian, tutup jendela, restart, dan peralihan sesi dalam VM. | Pembatasan tidak terlepas tanpa akhir sesi/kode sah; celah yang ditemukan dicatat. | | | |
| IN-11 | Gunakan antarmuka pemulihan/aksesibilitas yang disetujui selama pembatasan. | Komponen sistem penting tersedia dan tidak terjadi lockout/kehilangan data. | | | |
| IN-12 | Saat tidak ada exam atau darurat, mulai, pause, resume, lalu stop Pomodoro. | Pemblokir mengikuti status Fokus saja. | | | |

## 5. Pengujian lintas modul

Hasil yang diharapkan mengikuti spesifikasi pembagian tugas; fitur tambahan
yang belum tersedia tetap dapat diberi status Blocked/N/A ketika pengujian
resmi dilaksanakan. Penguji modul terkait melakukan eksekusi, Arkan
mengonsolidasikan hasil.

| ID | Modul | Skenario dan langkah/input | Hasil yang diharapkan | Hasil aktual | Status | Bukti/catatan |
|---|---|---|---|---|---|---|
| PM-01 | Pomodoro | Mulai timer dengan konfigurasi default. | Sesi fokus 25 menit dimulai. | | | |
| PM-02 | Pomodoro | Tekan Jeda dan Lanjut. | Waktu berhenti saat dijeda dan kembali berjalan saat dilanjutkan. | | | |
| PM-03 | Pomodoro | Selesaikan siklus dengan pengaturan uji singkat. | Fokus → istirahat pendek; setelah jumlah putaran tercapai, istirahat panjang. | | | |
| PM-04 | Pomodoro | Tekan Berhenti, batalkan konfirmasi, lalu ulangi dan setujui. | Batal mempertahankan sesi; setuju mengakhiri sesi. | | | |
| PM-05 | Pomodoro | Tunggu pergantian sesi. | Notifikasi dan bunyi singkat muncul. | | | |
| PM-06 | Pomodoro | Selesaikan satu sesi fokus; hentikan sesi berikutnya sebelum habis (jika Catatan Belajar tersedia). | Hanya sesi fokus selesai tercatat; statistik total sesuai durasi. | | | |
| AP-01 | Application Blocker | Tambahkan aplikasi uji ke blacklist, mulai focus, buka aplikasi itu. | Aplikasi diblokir, informasi pembatasan ditampilkan. | | | |
| AP-02 | Application Blocker | Buka aplikasi di luar blacklist ketika focus, lalu pause atau break. | Aplikasi di luar blacklist dapat dibuka; blokir Fokus berhenti saat pause/break. | | | |
| AP-03 | Application Blocker | Hapus satu aplikasi dari blacklist, simpan dan mulai focus. | Aplikasi yang dihapus tidak diblokir oleh Fokus. | | | |
| WB-01 | Website Blocker | Tambahkan domain uji, lalu buka saat focus. | Domain diblokir pada browser target. | | | |
| WB-02 | Website Blocker | Buka domain di luar blacklist saat focus; lalu masuk break. | Domain luar blacklist dapat dibuka; seluruh blokir Fokus berhenti pada break. | | | |
| WB-03 | Website Blocker | Hapus domain dari blacklist dan mulai sesi berikutnya. | Domain tersebut tidak lagi diblokir oleh Fokus. | | | |
| ST-01 | Settings | Ubah durasi fokus, pendek, panjang dan putaran; buka timer. | Timer menggunakan nilai yang disimpan sesuai mekanisme pembacaan konfigurasi. | | | |
| ST-02 | Settings | Tambah/hapus daftar blokir aplikasi dan situs; tutup/buka pengaturan. | Data tetap tersimpan, pemblokir menggunakan daftar terbaru sesuai spesifikasi. | | | |
| ST-03 | Settings | Set password pengaturan, coba password salah lalu benar. | Password salah ditolak; benar membuka pengaturan yang dilindungi. | | | |
| ST-04 | Settings | Ganti password; coba password lama dan baru. | Password lama ditolak dan password baru diterima. | | | |
| ST-05 | Settings | Atur allowlist, durasi ujian, dan simpan. | Exam Mode menggunakan konfigurasi yang disimpan. | | | |
| ST-06 | Settings | Pilih 5 aplikasi auto-start lalu coba menambah aplikasi keenam. | Maksimal lima; tambahan keenam ditolak; aplikasi terpilih mulai saat login jika fitur tersedia. | | | |
| ST-07 | Settings | Jalankan sesi pertama pada akun baru (jika layar sambutan tersedia). | Layar sambutan/pengaturan awal dapat diikuti. | | | |
| OS-01 | ISO | Boot ISO pada VM; amati tampilan dan nama OS. | Boot berhasil dan branding TouchGrass OS terlihat. | | | |
| OS-02 | ISO | Instal melalui VM sesuai arahan OS Engineer. | Instalasi selesai; sistem hasil instalasi dapat boot. | | | |
| OS-03 | ISO | Jalankan modul-modul dari launcher yang disiapkan integrator. | Modul dapat dibuka tanpa kesalahan dependensi. | | | |
| OS-04 | ISO | Simpan konfigurasi uji, reboot VM, buka fitur yang relevan. | Konfigurasi persisten tetap tersedia. | | | |
| OS-05 | ISO | Uji boot USB jika diizinkan pengelola dan aman untuk perangkat. | ISO dapat masuk sesi live/instalasi sesuai kriteria. | | | |

## 6. Tabel keputusan lintas mode (usulan)

Tabel ini merupakan oracle/hasil yang diharapkan, bukan hasil aktual.

| Exam aktif | Override darurat | Pomodoro focus | Target | Hasil yang diharapkan | Hasil aktual | Status |
|---|---|---|---|---|---|---|
| Tidak | Tidak | Tidak | Apa pun | Tidak ada pemblokiran TouchGrass | | |
| Tidak | Tidak | Ya | Ada di blacklist | Blokir | | |
| Tidak | Tidak | Ya | Di luar blacklist | Izinkan | | |
| Ya | Tidak | Apa pun | Ada di allowlist | Izinkan | | |
| Ya | Tidak | Apa pun | Di luar allowlist | Blokir | | |
| Tidak | Ya | Apa pun | Apa pun | Lepaskan semua blokir TouchGrass | | |

## 7. Rekap hasil

| Metrik | Jumlah |
|---|---|
| Total kasus yang dipilih | |
| Sudah dijalankan | |
| Pass | |
| Fail | |
| Blocked | |
| N/A | |
| Belum dijalankan | |
| Persentase lulus | |

## 8. Daftar bug dan pengujian ulang

| ID bug | ID kasus | Ringkasan / langkah reproduksi | Severity | PIC | Referensi issue/fix | Hasil uji ulang | Status |
|---|---|---|---|---|---|---|---|
| | | | | | | | |
| | | | | | | | |

## 9. Kesimpulan dan persetujuan

- Kesimpulan hasil pengujian:
- Kendala yang ditemukan:
- Rekomendasi perbaikan:
- Kesiapan demo/ISO:
- Nama dan tanggal review:
