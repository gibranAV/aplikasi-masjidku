# Aturan Alur Aksi Card Imam (Jadwal Imam) — Revisi

Dokumen ini menetapkan aturan **siapa boleh menekan tombol apa, kapan, dan dalam kondisi apa** pada card imam di submenu **Ibadah → Jadwal Imam → tab Hari Ini**.

Revisi ini mengubah makna **Tandai Hadir**: bukan konfirmasi kehadiran setelah azan, melainkan **komitmen petugas yang akan bertugas pada sholat berikutnya** bahwa ia siap hadir.

---

## 1. Konsep dasar

Satu **card = satu waktu sholat** (Subuh, Dzuhur, Ashar, Maghrib, Isya) pada satu **tanggal**.

Setiap card berdiri atas tiga hal:

1. **Status penugasan** (state) — `terjadwal`, `hadir`, `menunggu_badal`, `digantikan`, `darurat`.
2. **Jendela badal** — `normal` (≥ 60 menit sebelum azan), `darurat` (< 60 menit sebelum azan s.d. 20 menit setelah azan), `ditutup`.
3. **Jendela komitmen hadir** — dibuka setelah sholat sebelumnya selesai (+20 menit), ditutup H-15 menit sebelum azan sholat itu.

Tombol yang tampil = irisan dari **(peran) × (kepemilikan jadwal) × (state) × (jendela)**.

---

## 2. Peran dan hak dasar

| Peran | Sebutan | Hak pada card imam |
|---|---|---|
| `platform_admin` | Pengelola | Kelola penuh (semua masjid) |
| `admin_dkm` | Pengelola | Kelola penuh |
| `pengurus_ibadah` | Pengelola | Kelola penuh; memantau & menunjuk badal darurat |
| `petugas_ibadah` | Petugas | Hanya card **miliknya sendiri** (lewat `OfficerProfile.user`) |
| `sekretaris` | Pengamat | Lihat saja, tanpa tombol aksi |
| lainnya / bukan anggota | — | Tidak boleh membuka halaman |

**Pengelola** = `platform_admin`, `admin_dkm`, `pengurus_ibadah`.

---

## 3. Jendela waktu

### 3.1 Jendela badal (acuan: jam sholat)

| Jendela | Rentang | Aksi |
|---|---|---|
| **Badal normal** | `sekarang ≤ azan − 60m` | Petugas mengajukan badal; pengelola memantau |
| **Darurat** | `azan − 60m < sekarang < azan + 20m` | Pengelola dapat menunjuk badal darurat / pengambilalihan; petugas menghubungi pengurus via WhatsApp |
| **Ditutup** | `sekarang ≥ azan + 20m` | Tidak ada badal normal/darurat; hanya koreksi pengelola |

### 3.2 Jendela komitmen hadir (Tandai Hadir)

| Batas | Nilai |
|---|---|
| **Dibuka** | `jam sholat sebelumnya + 20 menit` |
| **Ditutup** | `azan sholat ini − 15 menit` |

Contoh: Isya 19:15 (selesai +20 = 19:35) → Subuh 04:40 (ditutup 04:25). Petugas Subuh dapat menekan **Tandai Hadir** antara 19:35 s.d. 04:25.

Jika `PrayerTime` hari itu belum ada: card tampil tanpa tombol aksi dengan keterangan "Jadwal sholat belum tersedia".

---

## 4. Status penugasan (state)

```
                 ┌──────────────┐
                 │  terjadwal   │◄──────────────┐
                 └──────┬───────┘               │
   Tandai Hadir         │      Ajukan Badal     │
   (jendela komitmen)   │      (sisa >= 60m)    │
          ┌─────────────┴──────────┐            │
          ▼                        ▼            │
   ┌───────────┐          ┌─────────────────┐   │
   │   hadir   │          │ menunggu_badal  │   │
   └─────┬─────┘          └───┬─────────┬───┘   │
         │                    │         │       │
  Ajukan Badal      Ambil Alih│         │Batal  │
  (sisa >= 60m)      (Pengelola)        └───────┘
         │                    ▼
         │           ┌─────────────────┐
         │           │   digantikan    │
         │           └───────┬─────────┘
         │                   │  batal / kembalikan
         ▼                   └──────────────────► terjadwal
   (menunggu_badal)
```

| State | Arti | Tampilan |
|---|---|---|
| `terjadwal` | Belum ada kejadian | Nama imam + badge "Terjadwal" |
| `hadir` | Petugas sudah **menandai hadir** (komitmen) | Nama imam + badge "Hadir" |
| `menunggu_badal` | Petugas mengajukan badal | Nama imam + badge "Menunggu Badal" + alasan |
| `digantikan` | Ada pengganti yang ditunjuk pengelola | Nama pengganti + "(Badal)" |
| `darurat` | Pengelola mencatat badal darurat | Nama pengganti + "Darurat" + alasan |

Transisi yang sah:

- `terjadwal → hadir` (Tandai Hadir, dalam jendela komitmen, hanya oleh Petugas pemilik atau Pengelola)
- `terjadwal → menunggu_badal` (Ajukan Badal, sisa ≥ 60 menit)
- `terjadwal → digantikan` (Pengelola menunjuk badal darurat, sisa < 60 menit)
- `hadir → menunggu_badal` (petugas membatalkan komitmen lalu mengajukan badal, sisa ≥ 60 menit)
- `hadir → digantikan` (Pengelola menunjuk badal darurat saat sisa < 60 menit)
- `hadir → terjadwal` (Batalkan kehadiran, dengan konfirmasi)
- `menunggu_badal → digantikan` (Ambil Alih Tugas oleh Pengelola)
- `menunggu_badal → darurat` (Pengelola mencatat darurat)
- `menunggu_badal → terjadwal` (Batalkan pengajuan)
- `digantikan → terjadwal` (Kembalikan, dengan konfirmasi)
- `darurat → terjadwal` (Kembalikan, dengan konfirmasi)

---

## 5. Matriks tombol

Kolom = kondisi card. Sel = tombol yang tampil & aktif.

### 5.1 Pengelola (admin_dkm / pengurus_ibadah / platform_admin)

| State | Badal Normal (≥60m) | Darurat (<60m) | Ditutup (>+20m) |
|---|---|---|---|
| `terjadwal` | **Tandai Hadir** (bila jendela komitmen terbuka; selain itu nonaktif) · sekunder: **Ajukan Badal** | **Tandai Hadir** (bila jendela terbuka) · **Catat Badal Darurat** · nonaktif setelah H-15 | **Koreksi** (nonaktif) |
| `hadir` | sekunder: **Ajukan Badal** · **Batalkan kehadiran** | **Catat Badal Darurat** · **Batalkan kehadiran** | **Batalkan kehadiran** (koreksi) |
| `menunggu_badal` | **Ambil Alih Tugas** · **Batalkan pengajuan** | **Ambil Alih Tugas** · **Batalkan pengajuan** · **Catat Badal Darurat** | **Batalkan pengajuan** · **Catat Badal Darurat** |
| `digantikan` / `darurat` | sekunder: **Kembalikan ke terjadwal** | idem | idem |

### 5.2 Petugas (petugas_ibadah) — hanya card miliknya sendiri

| State | Badal Normal | Darurat | Ditutup |
|---|---|---|---|
| `terjadwal` | **Tandai Hadir** (bila jendela komitmen terbuka) · **Ajukan Badal** | **Ajukan Badal Darurat** (WA pengurus) · Tandai Hadir nonaktif setelah H-15 | — (read-only) |
| `hadir` | **Batalkan kehadiran** · **Ajukan Badal** | **Batalkan kehadiran** (petugas hubungi pengurus via WA) | **Batalkan kehadiran** (nonaktif bila ditutup) |
| `menunggu_badal` | **Batalkan pengajuan** | **Batalkan pengajuan** | — |
| `digantikan` / `darurat` | — (hanya lihat) | — | — |

Card **bukan miliknya**: tanpa tombol aksi sama sekali.

### 5.3 Sekretaris
Tidak ada tombol aksi di semua kondisi.

---

## 6. Aturan khusus

### 6.1 Hari Jumat
- Waktu **Dzuhur hari Jumat** memakai ringkasan **Shalat Jumat** (khotib/imam/muadzin) — alur badal harian tidak berlaku; Pengelola mendapat tombol **Isi jadwal Jumat** bila belum ada.
- Waktu lain mengikuti aturan normal.

### 6.2 Tanggal selain hari ini
- **Besok dan seterusnya**: hanya **Ajukan Badal** (Pengelola & Petugas pemilik). Batalkan pengajuan oleh pemilik/pengelola. Tandai Hadir, ambil alih, darurat tidak tersedia.
- **Kemarin dan sebelumnya**: read-only untuk Petugas. Pengelola dapat **koreksi**: `Catat Badal Darurat` (bila terjadwal), `Ambil Alih Tugas`/`Batalkan pengajuan` (bila menunggu_badal), `Kembalikan ke terjadwal` (bila sudah ada override).

### 6.3 Pengganti
- Pengganti **tidak boleh** sama dengan imam utama.
- Pengganti harus petugas **aktif** berkategori `harian`.

### 6.4 Prinsip tampilan
- Maksimal **satu tombol primer** per card. Aksi lain sekunder.
- Tombol yang belum diizinkan **ditampilkan nonaktif** dengan tooltip alasan (mis. "Dibuka pukul 19:35 setelah sholat Isya selesai", "Ditutup pukul 04:25 (H-15 menit sebelum azan)"), kecuali Petugas pada card orang lain / Sekretaris → tanpa tombol.

### 6.5 Aksi merusak wajib konfirmasi
Batalkan kehadiran, batalkan pengajuan, kembalikan ke terjadwal memakai dialog konfirmasi.

---

## 7. Penegakan di server

Urutan validasi setiap aksi:

1. Pengguna anggota aktif masjid (atau platform admin).
2. Bukan Dzuhur hari Jumat untuk alur harian.
3. Petugas hanya card miliknya (`OfficerProfile.user`).
4. Tanggal lampau hanya Pengelola; aksi `hadir`/`ambil`/`darurat`/`pengambilalihan` hanya untuk hari ini.
5. **Tandai hadir**: hanya dalam jendela komitmen (`jendela_hadir`), status `terjadwal`, hanya hari ini.
6. **Ajukan badal**: sisa ≥ 60 menit (atau tanggal mendatang), status `terjadwal`/`hadir`.
7. **Ambil alih / pengambilalihan / darurat**: hanya Pengelola; pengambilalihan & darurat (hari ini) hanya saat jendela `darurat` (sisa < 60 menit); status harus `menunggu_badal` (ambil) atau `terjadwal`/`hadir`/`menunggu_badal` (pengambilalihan).
8. Pengganti valid (aktif, kategori harian, ≠ imam utama).
9. Simpan perubahan + catat pelaku & waktu.

Gagal → tidak ada perubahan data; pengguna dikembalikan dengan pesan galat yang menyebut alasannya.

---

## 8. Notifikasi

| Kejadian | Penerima |
|---|---|
| Ajukan badal | Pengelola + petugas harian lain (selain imam utama) |
| Ambil alih / pengambilalihan / darurat | Pengelola + imam utama |
| Tandai hadir | (dicatat di log; tanpa broadcast) |
| Batalkan | dicatat di log |

---

## 9. Kriteria penerimaan

1. Tandai Hadir hanya aktif pada jendela `[sholat sebelumnya + 20m, azan − 15m]`; di luar itu nonaktif dengan tooltip jam buka/tutup.
2. Tandai Hadir hanya untuk card hari ini dan status `terjadwal`.
3. Petugas hanya dapat Tandai Hadir, Ajukan Badal, dan Batalkan pada card miliknya; card orang lain read-only.
4. Pengelola dapat Tandai Hadir pada semua card (cadangan) dan hanya dapat menunjuk badal saat sisa < 60 menit.
5. Sekretaris tidak memiliki tombol aksi.
6. Pengajuan badal normal ditolak bila sisa < 60 menit; petugas diarahkan ke jalur darurat (WA pengurus).
7. Alur `terjadwal → hadir → batalkan → menunggu_badal → digantikan` berjalan dan nama di card berubah menjadi pengganti "(Badal)".
8. Pengganti = imam utama ditolak.
9. Dzuhur hari Jumat menampilkan ringkasan Shalat Jumat.
10. Tanggal lampau hanya Pengelola yang dapat mengoreksi; tanggal mendatang hanya Ajukan Badal.
11. Setiap aksi tercatat di log dengan pengguna, waktu, dan perubahan state.
12. Di halaman beranda, sorot waktu sholat dan nama imam berlangsung tetap memakai jendela 20 menit setelah azan (terpisah dari jendela Tandai Hadir).