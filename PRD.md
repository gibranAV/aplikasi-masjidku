# PRD — Almasajid

**Product Requirements Document**
Versi: 1.1 (Draft)
Tanggal: 20 Desember 2026
Pemilik produk: Superadmin "Almasajid"
Referensi visual & modul: `example.html` (prototipe portal Masjid At-Taubah Anyar)

---

## 1. Ringkasan Produk

**Almasajid** adalah aplikasi manajemen masjid berbasis web yang dapat dipasang di perangkat mobile (PWA), digunakan oleh seluruh pengurus masjid untuk mengelola data masjid, keuangan, jadwal ibadah, dan kegiatan.

Platform dikelola oleh **superadmin** (pemilik produk) yang dapat mengatur semua masjid di dalam sistem. Setiap masjid memiliki tim pengurus sendiri dengan data yang terisolasi.

**Satu kalimat positioning:**
> "Satu aplikasi untuk semua pengurus masjid — kelola masjid, keuangan, dan jadwal ibadah dari ponsel."

---

## 2. Latar Belakang & Masalah

Pengurus masjid (DKM) umumnya mengelola administrasi secara manual: buku kas tulis tangan, jadwal petugas di papan tulis, khutbah di kertas, dan pengumuman lewat grup WhatsApp. Akibatnya:

1. Laporan keuangan sulit ditelusuri dan tidak transparan.
2. Data masjid, pengurus, dan aset tersebar dan rawan hilang.
3. Jadwal imam, muadzin, dan khotib sering bentrok atau kosong.
4. Naskah khutbah dan arsip kegiatan tidak terpusat.
5. Tidak ada standar seragam antar masjid.

Prototipe `example.html` menunjukkan arah pengalaman pengguna yang diinginkan: antarmuka mobile ala aplikasi Islami (NU Online), dengan identitas visual hijau zamrud + emas champagne.

---

## 3. Keputusan Desain yang Sudah Disepakati

| Topik | Keputusan |
|---|---|
| Model aplikasi | **Multi-masjid (SaaS)** — satu platform, banyak masjid, data terisolasi per masjid |
| Ruang lingkup MVP | **Admin/pengurus dulu**, portal jamaah masuk fase 2 |
| Pendekatan teknis | **Django + template mobile-first (HTMX/Alpine)**, dipasang sebagai **PWA** |
| Infrastruktur | **PostgreSQL di VPS/cloud** |
| Peran MVP | Admin masjid (DKM), Bendahara, **Sekretaris**, **Pengurus Ibadah**, Petugas Ibadah, plus **Superadmin platform** |
| Pembayaran | **Pencatatan manual dulu**; integrasi payment gateway di fase berikutnya |
| Login | **Email + kata sandi** |
| Modul MVP | **Profil & data masjid, Keuangan & laporan, Jadwal & kegiatan ibadah** |
| Pendaftaran masjid | Hanya dibuat oleh **superadmin** (tanpa self-register publik) |
| Akses superadmin ke keuangan | **Ringkasan saja** |
| Retensi data | Transaksi keuangan ≥ 10 tahun; audit log 24 bulan; backup harian 30 hari |
| Unit di MVP | Hanya unit **Badan Wakaf** per masjid |
| Prioritas fase 2 | **Arsip dokumen** lebih dulu |
| Domain | Diputuskan saat deployment |

---

## 4. Tujuan & Non-Tujuan

### Tujuan (MVP)
- G1: Pengurus dapat mengelola profil masjid secara digital dari ponsel.
- G2: Bendahara dapat mencatat transaksi keuangan dan menghasilkan laporan yang akurat.
- G3: **Sekretaris** dapat mengelola administrasi masjid: profil, pengumuman, dan arsip dokumen.
- G4: **Pengurus Ibadah** dapat mengatur jadwal sholat, petugas ibadah, naskah khutbah, dan penanganan berhalangan.
- G5: Superadmin dapat mengelola banyak masjid dalam satu dasbor.
- G6: Aplikasi nyaman dipakai di layar mobile (360px ke atas) dan dapat di-install sebagai PWA.

### Non-Tujuan (MVP)
- Portal jamaah publik (infaq online, kiblat, tasbih, doa, qurban publik) → fase 2.
- Integrasi payment gateway QRIS → fase 3.
- Aplikasi native Android/iOS → tidak direncanakan; PWA mencukupi.
- Sertifikat wakaf digital, program qurban, arsip dokumen → fase 2.
- Multi-bahasa (fokus Bahasa Indonesia; teks Arab ditampilkan untuk konten khutbah/doa).

---

## 5. Pengguna & Peran

### 5.1 Persona

| Peran | Siapa | Kebutuhan utama |
|---|---|---|
| **Superadmin platform** | Pemilik produk (Anda) | Melihat semua masjid, membuat/menangguhkan masjid, mengelola admin, audit aktivitas |
| **Admin masjid (DKM)** | Ketua/pengurus utama masjid | Mengatur profil masjid, mengundang pengurus lain, akses penuh modul masjidnya |
| **Bendahara** | Bendahara DKM | Mencatat kas masuk/keluar, kategori dana, laporan, ekspor |
| **Sekretaris** | Sekretaris DKM | Administrasi masjid, data & profil, pengumuman, surat-menyurat, arsip dokumen |
| **Pengurus Ibadah** | Bidang ibadah / imam senior | Jadwal sholat & rawatib, data petugas, khutbah, kajian, penanganan berhalangan |
| **Petugas Ibadah** | Imam, muadzin, khotib, atau bilal | Melihat jadwal sendiri, melaporkan berhalangan, menerima info perubahan |

### 5.2 Matriks Hak Akses

| Fitur | Superadmin | Admin DKM | Bendahara | Sekretaris | Pengurus Ibadah | Petugas Ibadah |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Kelola semua masjid (platform) | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Buat masjid & admin pertama | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Edit profil masjid | ✅ | ✅ | ❌ | ✅ | ❌ | ❌ |
| Undang/kelola pengurus | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| Pengumuman internal | ✅ | ✅ | 👁️ | ✅ | 👁️ | 👁️ |
| Transaksi keuangan | ✅ (ringkasan) | ✅ | ✅ | ❌ | ❌ | ❌ |
| Laporan keuangan | ✅ (ringkasan) | ✅ | ✅ | 👁️ | ❌ | ❌ |
| Unit Badan Wakaf | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ |
| Data petugas ibadah | ✅ | ✅ | ❌ | ❌ | ✅ | ❌ |
| Jadwal sholat & rawatib | ✅ | ✅ | ❌ | 👁️ | ✅ | 👁️ jadwal sendiri |
| Lapor berhalangan | ❌ | ❌ | ❌ | ❌ | ✅ (atas nama) | ✅ |
| Naskah khutbah | ✅ | ✅ | ❌ | ❌ | ✅ | 👁️ |
| Agenda kajian | ✅ | ✅ | ❌ | 👁️ | ✅ | 👁️ |
| Arsip dokumen (fase 2) | ✅ | ✅ | 👁️ | ✅ | 👁️ | ❌ |

Keterangan: ✅ penuh, 👁️ hanya lihat, ❌ tidak punya akses.

**Pembagian tugas singkat**
- **Sekretaris** mengurus administrasi dan informasi masjid: profil & data, pengumuman, surat-menyurat, dan arsip dokumen. Tidak mengatur jadwal petugas ibadah.
- **Pengurus Ibadah** mengurus operasional ibadah: data imam/muadzin/khotib/bilal, jadwal sholat & rawatib, petugas Jumat, naskah khutbah, agenda kajian, serta menangani laporan berhalangan dan penunjukan pengganti.

> Catatan: akses Superadmin ke data keuangan masjid tenant dibatasi pada ringkasan, kecuali diminta lain oleh Anda.

---

## 6. Model Multi-Tenancy

- **Tenant = Masjid.** Setiap entitas data (transaksi, jadwal, khutbah, media) memiliki `masjid_id`.
- Semua query di aplikasi wajib ter-scope ke masjid milik pengguna yang login.
- Superadmin memakai konteks platform (bukan tenant).
- Satu pengguna dapat menjadi pengurus di **beberapa masjid** (mis. Anda sebagai superadmin sekaligus pengurus At-Taubah), dengan peran berbeda per masjid.
- Setiap masjid memiliki **slug unik** untuk URL (contoh: `masjid-attau-bah.almasajid.my.id` di fase 2, atau `almasajid.my.id/m/attau-bah` di MVP).
- Setiap masjid dapat memiliki **unit** opsional. Di MVP hanya unit **Badan Wakaf** yang didukung, dengan buku kas dan laporan terpisah dari kas utama masjid.

---

## 7. Ruang Lingkup MVP & Fitur

### 7.1 Autentikasi & Akun
- Login email + kata sandi (Django auth, password hasher bawaan).
- Lupa kata sandi via email (token sekali pakai).
- Logout, sesi aman, rate limit percobaan login.
- Halaman "Akun saya": ubah nama, email, dan kata sandi.
- Undangan pengurus dan petugas ibadah via email (link token, kedaluwarsa 7 hari).
- Masjid baru **hanya dibuat oleh superadmin** beserta akun admin pertamanya; tidak ada pendaftaran mandiri publik.
- Verifikasi email saat aktivasi akun undangan.
- Akun petugas ibadah (imam/muadzin/khotib) memiliki akses terbatas: melihat jadwal sendiri, melaporkan berhalangan, membaca pengumuman.

### 7.2 Modul: Profil & Data Masjid
- CRUD data masjid: nama, slug, alamat, kecamatan/kota/provinsi, koordinat (lat/lng), zona waktu (default WIB), deskripsi, kapasitas, fasilitas (checkbox/daftar), kontak (telepon, WhatsApp, email, rekening bank/QRIS statis berupa gambar).
- Upload logo dan galeri foto masjid (maks. ukuran & format dibatasi: JPG/PNG/WebP, ≤ 5 MB per file).
- Halaman publik profil masjid (read-only, tanpa login) sebagai fondasi portal jamaah fase 2.
- Daftar pengurus masjid (nama, jabatan, foto opsional, status aktif).
- Struktur unit masjid: MVP hanya unit **Badan Wakaf** (opsional), dikelola admin.

### 7.3 Modul: Keuangan & Laporan
- Buku kas per masjid dengan saldo berjalan, dipisah per unit (Kas Masjid Utama / Badan Wakaf).
- Transaksi **masuk** dan **keluar**: tanggal, nominal, kategori, metode (tunai/transfer/QRIS manual), keterangan, nomor referensi, lampiran bukti (foto/PDF).
- Kategori dana yang bisa dikustomisasi per masjid, dengan default: Infaq Jumat, Infaq Kotak, Zakat, Shodaqoh, Wakaf, Qurban, Donasi Umum, Operasional, Renovasi, Lain-lain.
- Ringkasan saldo per kategori dana dan total kas.
- Edit transaksi; transaksi **void** (batal) bukan dihapus permanen, tercatat di audit log.
- Retensi: transaksi tidak dihapus permanen; data keuangan disimpan minimal 10 tahun.
- Superadmin hanya melihat **ringkasan** keuangan (total tercatat per masjid), bukan rincian transaksi.
- Laporan per periode (harian/bulanan/tahunan) dan per kategori.
- Ekspor laporan ke **PDF** dan **Excel (XLSX)**.
- Grafik kecil (masuk vs keluar per bulan) di dasbor bendahara.

### 7.4 Modul: Jadwal & Kegiatan Ibadah
- **Jadwal sholat harian** (Imsak, Subuh, Terbit, Dhuha, Dzuhur, Ashar, Maghrib, Isya):
  - Sumber otomatis dari API jadwal sholat (Kemenag/format publik) berdasarkan koordinat masjid, di-cache harian.
  - Pengurus ibadah dapat **menimpa (override)** manual bila diperlukan.
- **Kalender Hijriah**: tanggal Hijriah diambil dari **API MABIMS** (`mabims.dev`, endpoint konversi kalender) dengan cadangan perhitungan tabular bila API tidak tersedia. Waktu sholat tetap memakai API Aladhan karena MABIMS API tidak menyediakan waktu sholat.
- **Data petugas ibadah**: CRUD imam, muadzin, khotib, dan bilal (nama, kontak, foto opsional, jenis tugas, status aktif), dikelola pengurus ibadah.
- **Jadwal rawatib & petugas**: penugasan per tanggal dan waktu sholat (imam, muadzin, khotib, bilal), termasuk petugas Jumat; tampilan kalender harian/mingguan.
- **Interaksi dengan petugas**: petugas dengan akun dapat menandai dirinya **berhalangan** pada jadwal tertentu (tanggal, waktu, alasan). Notifikasi in-app dikirim ke pengurus ibadah/admin; pengurus ibadah dapat menunjuk **pengganti**, dan petugas lama maupun pengganti menerima pemberitahuan perubahan jadwal.
- **Naskah khutbah**: judul, penyusun, tanggal, isi (teks Arab kanan-ke-kiri + Indonesia), lampiran file, status draft/terbit, mode baca dengan kontrol ukuran font.
- **Agenda kajian & kegiatan**: judul, ustadz/pemateri, tanggal-waktu, lokasi/aula, deskripsi, pengulangan rutin (mingguan/bulanan opsional).
- Tampilan "hari ini" sebagai beranda pengurus: jadwal berikutnya, petugas hari ini, agenda terdekat.

### 7.5 Dasbor Superadmin (Platform)
- Daftar semua masjid: status (aktif/suspend), jumlah pengurus, aktivitas terakhir.
- Membuat masjid baru beserta akun admin pertama; aktifkan atau suspend masjid.
- Kelola admin masjid (tunjuk, lepas).
- Ringkasan statistik platform: jumlah masjid aktif, pengguna, transaksi tercatat.
- Audit log aktivitas penting (login, perubahan transaksi, perubahan peran).
- Pengaturan platform dasar (nama aplikasi, kontak dukungan).

### 7.6 PWA & Pengalaman Mobile
- Layout mobile-first dengan navigasi bawah (maks. 5 item) mengikuti gaya `example.html`.
- Manifest + service worker: installable, shell aplikasi ter-cache, halaman terakhir yang dibaca dapat dibuka offline (read-only), indikator "offline".
- Form transaksi mendukung simpan sebagai draft lokal saat offline (opsional, prioritas rendah).
- Ikon aplikasi, splash screen, theme color.
- Pusat notifikasi in-app (lonceng) tersedia di MVP; push notification ke perangkat: **fase 2**.

---

## 8. User Stories MVP (ringkas)

**Pengurus / Admin**
- Sebagai admin masjid, saya ingin mengundang bendahara, sekretaris, pengurus ibadah, dan petugas ibadah agar mereka dapat mengelola bagian masing-masing.
- Sebagai admin masjid, saya ingin memperbarui profil dan foto masjid dari ponsel.

**Bendahara**
- Sebagai bendahara, saya ingin mencatat infaq Jumat beserta foto bukti setoran agar laporan dapat dipertanggungjawabkan.
- Sebagai bendahara, saya ingin melihat saldo kas per kategori dana agar tahu dana qurban tidak tercampur dana operasional.
- Sebagai bendahara, saya ingin mengekspor laporan bulanan PDF/Excel untuk rapat DKM.
- Sebagai bendahara, saya ingin membatalkan (void) transaksi salah input tanpa menghapus jejaknya.

**Sekretaris**
- Sebagai sekretaris, saya ingin memperbarui profil masjid dan mempublikasikan pengumuman agar informasi selalu akurat.

**Pengurus Ibadah**
- Sebagai pengurus ibadah, saya ingin melihat jadwal sholat hari ini dan petugas yang bertugas agar tidak ada kekosongan imam.
- Sebagai pengurus ibadah, saya ingin menyimpan naskah khutbah agar dapat dibaca imam dengan ukuran font nyaman di ponsel.

**Superadmin**
- Sebagai superadmin, saya ingin membuat masjid baru dan menunjuk admin pertamanya agar masjid dapat langsung memakai aplikasi.
- Sebagai superadmin, saya ingin melihat ringkasan keuangan tiap masjid tanpa membuka rincian transaksi.
- Sebagai superadmin, saya ingin menonaktifkan akun admin yang bermasalah.

**Petugas Ibadah**
- Sebagai imam, saya ingin melihat jadwal rawatib saya agar tahu kapan saya bertugas.
- Sebagai imam, saya ingin memberi tahu pengurus saat berhalangan agar segera dicarikan pengganti.
- Sebagai muadzin, saya ingin menerima notifikasi ketika jadwal saya berubah.

---

## 9. Alur Pengguna Utama

### 9.1 Onboarding Masjid
```mermaid
flowchart LR
    A[Superadmin membuat masjid] --> B[Undang akun admin pertama]
    B --> C[Admin aktivasi akun & atur sandi]
    C --> D[Admin undang bendahara, sekretaris, pengurus & petugas ibadah]
    D --> E[Mereka login ke dasbor masjid]
```

### 9.2 Pencatatan Keuangan
```mermaid
flowchart LR
    A[Bendahara login] --> B[Pilih masjid & modul Keuangan]
    B --> C[Tambah transaksi: masuk/keluar]
    C --> D[Isi nominal, kategori, bukti]
    D --> E[Simpan]
    E --> F[Saldo & buku kas diperbarui]
    F --> G[Generate laporan PDF/XLSX]
```

### 9.3 Pelaporan Imam Berhalangan
```mermaid
flowchart LR
    A[Imam buka jadwal rawatib] --> B[Ketuk 'Berhalangan']
    B --> C[Isi tanggal, waktu, alasan]
    C --> D[Notifikasi ke pengurus ibadah/admin]
    D --> E{Ada pengganti?}
    E -- Ya --> F[Pengurus menunjuk pengganti]
    E -- Tidak --> G[Pengurus mencari imam lain]
    F --> H[Petugas lama & baru menerima info jadwal baru]
    G --> H
```

---

## 10. Arsitektur Teknis

### 10.1 Stack

| Lapisan | Pilihan |
|---|---|
| Bahasa | Python 3.12+ |
| Framework | Django 5.x (monolith server-rendered) |
| Interaksi UI | HTMX + Alpine.js |
| Styling | Tailwind CSS (build mandiri via CLI) |
| Database | PostgreSQL 16 |
| Penyimpanan file | VPS lokal (MVP), siap migrasi ke S3-compatible |
| PDF | WeasyPrint |
| Excel | openpyxl |
| Cache/antrian | Redis + Celery (email, generate laporan, cache jadwal sholat) |
| Server | Gunicorn + Nginx, HTTPS (Let's Encrypt) |
| Deploy | Docker Compose di VPS/cloud (mis. VPS Indonesia) |
| PWA | Web app manifest + service worker custom (Workbox opsional) |

### 10.2 Diagram Komponen
```mermaid
flowchart TB
    U[Pengurus di ponsel / PWA] -->|HTTPS| N[Nginx]
    N --> G[Gunicorn / Django]
    G --> P[(PostgreSQL)]
    G --> R[(Redis)]
    R --> C[Celery Worker]
    G --> F[(Media: upload bukti, foto)]
    C -->|Email undangan/reset| M[SMTP]
    G -->|Jadwal sholat| K[API Jadwal Sholat]
```

### 10.3 Struktur Modul Django
```
almasajid/
├── config/            # settings, urls, wsgi/asgi
├── accounts/          # User kustom, auth, invitation, profil akun
├── platforms/         # Superadmin: kelola masjid, statistik, audit
├── mosques/           # Tenant Masjid, profil, fasilitas, media, pengurus
├── finance/           # Kas, kategori, transaksi, laporan, ekspor
├── worship/           # Jadwal sholat, petugas, rawatib, khutbah, kajian
├── notifications/     # Notifikasi in-app, laporan berhalangan
├── pwa/               # manifest, service worker, offline page
├── templates/         # base, komponen UI, halaman per modul
├── static/            # Tailwind output, ikon, logo
└── media/             # upload pengguna
```

### 10.4 Model Data Awal (entitas inti)

| Entitas | Atribut penting |
|---|---|
| `User` | id, email (unik, login), nama, is_platform_admin, is_active |
| `Masjid` | id, nama, slug, alamat, kota, provinsi, lat, lng, timezone, deskripsi, kapasitas, kontak, logo, status (aktif/suspend) |
| `Membership` | user_id, masjid_id, peran (admin_dkm/bendahara/sekretaris/pengurus_ibadah/petugas_ibadah), status |
| `Invitation` | masjid_id, email, peran, token, kedaluwarsa, status |
| `FundCategory` | masjid_id, nama, jenis (donasi/operasional), is_active |
| `Transaction` | masjid_id, unit_id, jenis (masuk/keluar), nominal, kategori_id, tanggal, metode, keterangan, referensi, bukti, created_by, is_void, void_reason |
| `PrayerTime` | masjid_id, tanggal, imsak..isya, sumber (api/manual) |
| `MasjidUnit` | masjid_id, nama (Badan Wakaf), jenis, is_active |
| `OfficerProfile` | masjid_id, nama, peran (imam/muadzin/khotib/bilal), kontak, user_id (opsional), is_active |
| `RawatibSchedule` | masjid_id, tanggal, sholat, officer_id, peran, status (terjadwal/pengganti/berhalangan), catatan |
| `AvailabilityReport` | masjid_id, officer_id, jadwal_id, alasan, status (menunggu/diterima), pengganti_id, ditangani_oleh |
| `Notification` | user_id, masjid_id, judul, isi, tipe, is_read, dibuat_pada |
| `Khutbah` | masjid_id, judul, penyusun, tanggal, isi, lampiran, status |
| `KajianEvent` | masjid_id, judul, pemateri, mulai, selesai, lokasi, deskripsi, status |
| `AuditLog` | user_id, masjid_id, aksi, objek, sebelum/sesudah (ringkas), waktu, IP |

### 10.5 Rute Aplikasi (ringkas)
```
/                          → landing + login
/auth/login|logout|reset   → autentikasi
/app/                      → dasbor pengurus (masjid aktif)
/app/masjid/profil         → profil & media masjid
/app/masjid/pengurus       → kelola pengurus & undangan
/app/keuangan/             → buku kas, transaksi
/app/keuangan/laporan      → laporan & ekspor
/app/ibadah/jadwal-sholat  → jadwal harian
/app/ibadah/petugas        → data & jadwal rawatib imam/muadzin/khotib
/app/ibadah/berhalangan    → laporan berhalangan & penunjukan pengganti
/app/ibadah/khutbah        → naskah khutbah
/app/ibadah/kajian         → agenda kajian
/app/notifikasi            → pusat notifikasi
/platform/                 → dasbor superadmin
/platform/masjid           → buat & daftar masjid
/platform/masjid/<id>/admin → kelola admin masjid
/m/<slug>                  → profil masjid publik
```

---

## 11. Desain UI/UX

Mengikuti identitas dari `example.html`:

**Token warna**
| Token | Nilai | Penggunaan |
|---|---|---|
| Emerald 950 | `#042F24` | Latar header hero, teks utama gelap |
| Emerald 850 | `#064E3B` | Gradien tombol & kartu |
| Champagne 400 | `#D4AF37` | Aksen emas, border, badge |
| Champagne 500 | `#C5A059` | Gradien emas sekunder |
| Ivory | `#F8FAF9` | Latar halaman |

**Tipografi**
- UI: **Plus Jakarta Sans**
- Teks Arab: **Amiri** (naskh), selalu `dir="rtl"`
- Ikon: Font Awesome 6 (atau ikon SVG lokal agar tidak bergantung CDN di produksi)

**Prinsip UX**
- Mobile-first, satu tangan: navigasi bawah, tombol aksi besar.
- Kartu dengan sudut membulat (`rounded-2xl`), border emas tipis, bayangan lembut.
- Pola arabesque hanya di header, tidak mengganggu keterbacaan.
- Status kosong, loading, dan error harus jelas dan ramah.
- Aksesibilitas: kontras AA, target sentuh ≥ 44px, label form eksplisit.

---

## 12. Kebutuhan Non-Fungsional

| Aspek | Target |
|---|---|
| Performa | Halaman utama P95 < 2 detik di jaringan 3G; bahasa responsif 360–428px |
| Keamanan | HTTPS wajib, CSRF protection, isolasi tenant di setiap queryset, rate limit login, password hashing Django, permission check server-side, file upload divalidasi tipe & ukuran |
| Privasi | Data keuangan hanya untuk pengurus masjid terkait; audit log perubahan sensitif |
| Reliabilitas | Backup database harian (retensi 30 hari), uptime target 99,5% |
| Aksesibilitas | WCAG 2.1 AA dasar; ukuran font konten khutbah dapat diperbesar |
| Kualitas | Unit test untuk logika saldo & perizinan, integration test alur transaksi & tenant isolation |
| Lokalisasi | Bahasa Indonesia; format Rupiah `Rp 1.234.567`; zona waktu WIB (configurable) |
| PWA | Dapat di-install di Android & iOS (Safari "Add to Home Screen"), offline shell |

---

## 13. Roadmap & Milestone

```mermaid
flowchart LR
    P0[Fase 0: Fondasi] --> P1[Fase 1: MVP]
    P1 --> P2[Fase 2: Portal Jamaah]
    P2 --> P3[Fase 3: Pembayaran Digital]
```

| Fase | Isi | Estimasi |
|---|---|---|
| **Fase 0** | Setup repo, Django, PostgreSQL, design system dari `example.html`, skema tenant, CI dasar | 1–2 minggu |
| **Fase 1 (MVP)** | Auth & undangan, superadmin platform, profil masjid, keuangan & laporan, jadwal ibadah & khutbah, PWA | 8–12 minggu |
| **Fase 2** | **Arsip dokumen** lebih dulu, lalu portal jamaah publik (jadwal sholat, kiblat, tasbih, doa, khutbah, wakaf, qurban), push notification, sertifikat digital | 6–10 minggu |
| **Fase 3** | Integrasi payment gateway QRIS, donasi online, rekonsiliasi otomatis, analitik | 4–8 minggu |

Urutan pengembangan MVP (milestone internal):
1. Fondasi proyek + auth + tenant.
2. Profil masjid + pengurus.
3. Keuangan + laporan + ekspor.
4. Jadwal sholat + petugas + rawatib & berhalangan + khutbah + kajian.
5. Superadmin platform + audit.
6. PWA polish + pengujian + deploy produksi.

---

## 14. Kriteria Sukses (Acceptance)

**Fungsional MVP dianggap selesai bila:**
- Superadmin dapat membuat masjid dan akun admin pertama; admin kemudian mengundang bendahara, sekretaris, pengurus ibadah, dan petugas ibadah sampai berhasil login.
- Bendahara dapat mencatat minimal 50 transaksi, melihat saldo benar per kategori, dan mengunduh laporan PDF/XLSX yang cocok dengan buku kas.
- Pengguna dari Masjid A **tidak mungkin** melihat data Masjid B (diuji otomatis).
- Jadwal sholat otomatis tampil dari koordinat masjid dan dapat di-override.
- Pengurus ibadah dapat menambah imam, menjadwalkannya rawatib hari ini, dan menerbitkan satu naskah khutbah.
- Imam dapat melaporkan berhalangan; pengurus ibadah menerima notifikasi, menunjuk pengganti, dan jadwal diperbarui.
- Aplikasi dapat di-install sebagai PWA di Android dan iOS dan dipakai nyaman di lebar 360px.

**Metrik produk (setelah rilis):**
- ≥ 80% masjid terdaftar menyelesaikan onboarding dalam 24 jam.
- ≥ 70% bendahara mencatat transaksi minimal sekali per pekan.
- Waktu muat halaman rata-rata < 2,5 detik di perangkat mid-range.

---

## 15. Risiko & Asumsi

| Risiko / Asumsi | Dampak | Mitigasi |
|---|---|---|
| Sumber API jadwal sholat berubah/limit | Jadwal macet | Cache harian + fallback input manual override |
| Kualitas jaringan pengurus di masjid rendah | Formulir gagal | PWA shell offline, simpan draft lokal, retry |
| Data keuangan sensitif | Kepercayaan & keamanan | Isolasi tenant, audit log, backup terenkripsi |
| Pengurus non-teknisi | Adopsi rendah | UI sederhana, label jelas, panduan singkat 1 halaman |
| Biaya email transaksional | Undangan/reset gagal | SMTP murah (mis. layanan email transaksional) + antrean Celery |
| Hosting di Indonesia dipilih | Latensi & kepatuhan lebih baik | VPS Indonesia, domain sendiri |
| Payment gateway hanya fase 3 | Donasi online tertunda | QRIS statis unggahan bendahara di MVP |
| Petugas ibadah (imam) jarang membuka aplikasi | Laporan berhalangan tidak sampai | Notifikasi in-app + pengingat WhatsApp (fase 2); pengurus ibadah dapat mencatat berhalangan atas nama petugas |

---

## 16. Keputusan Lanjutan (sudah dijawab)

| # | Pertanyaan | Keputusan |
|---|---|---|
| 1 | Nama domain | Ditunda sampai aplikasi siap deploy |
| 2 | Pendaftaran masjid | Hanya dibuat oleh superadmin (tanpa self-register) |
| 3 | Akses keuangan superadmin | Ringkasan saja |
| 4 | Retensi data | Transaksi keuangan ≥ 10 tahun; audit log 24 bulan; backup harian 30 hari (rekomendasi) |
| 5 | Unit/cabang | Hanya unit **Badan Wakaf** untuk sementara |
| 6 | Prioritas fase 2 | **Arsip dokumen** lebih dulu |

Tambahan dari pemilik produk: modul **jadwal rawatib & interaksi petugas ibadah** (imam, muadzin, khotib) masuk MVP, termasuk pelaporan berhalangan oleh petugas.

---

## 17. Lampiran

### 17.1 Pemetaan Modul `example.html` ke Fase
| Modul di prototipe | Fase MVP | Fase 2 |
|---|---|---|
| Jadwal sholat 8 waktu + jadwal mingguan | ✅ (admin) | ✅ (publik) |
| Portal Imam / jadwal petugas | ✅ | ✅ |
| Informasi masjid | ✅ (profil) | ✅ (publik) |
| Badan Wakaf | — | ✅ |
| Kotak Infaq / QRIS | ✅ (pencatatan manual) | ✅ (QRIS dinamis) |
| Zakat & Shodaqoh + kalkulator | ✅ (pencatatan) | ✅ (kalkulator publik) |
| Doa, Dzikir & Wirid / Tasbih | — | ✅ |
| Naskah Khutbah | ✅ | ✅ |
| Qurban | ✅ (kategori dana) | ✅ (pendaftaran publik) |
| Kompas Kiblat | — | ✅ |
| Profil jamaah / notifikasi | — | ✅ |

### 17.2 Istilah
- **Tenant**: satu masjid beserta seluruh datanya.
- **DKM**: Dewan Kemakmuran Masjid, yaitu kepengurusan masjid.
- **UPZ**: Unit Pengumpul Zakat.
- **PWA**: Progressive Web App, situs yang dapat di-install seperti aplikasi.
- **Void**: pembatalan transaksi dengan jejak audit, bukan penghapusan permanen.
