# Masjid ku — Aplikasi Masjid Digital

Platform manajemen masjid multi-tenant: jadwal sholat & ibadah, keuangan masjid &
wakaf, petugas & khutbah, astronomi (kalender Hijriah, arah kiblat, hisab hilal,
gerhana bulan), notifikasi waktu sholat, serta dashboard pengurus dan portal
jamaah — dalam satu aplikasi web (PWA).

## Fitur Utama

- **Multi-masjid (tenant)** — superadmin platform membuat masjid + akun admin pertama.
- **Ibadah** — jadwal sholat, jadwal imam, data petugas, lapor berhalangan, naskah khutbah/kajian, agenda kajian.
- **Keuangan** — transaksi masuk/keluar, laporan, anggaran, kategori dana, rekap, keuangan wakaf terpisah.
- **Astronomi** — kalender Masehi + Hijriah, arah kiblat, hisab hilal (kriteria Neo MABIMS), gerhana bulan, pengaturan.
- **Notifikasi** — Web Push waktu sholat & pengingat tugas imam (60 menit sebelum adzan), suara on/off.
- **Dashboard modern** — layout mobile (bottom-nav) + desktop (sidebar + bento grid).
- **Role-based access** — 17 peran pengurus (Ketua DKM, Wakil, Sekretaris, Bendahara, bidang, petugas, editor, jamaah).

## Teknologi

- Python 3.11+ · Django 5
- Tailwind CSS (build statis)
- Skyfield + ephemeris DE440s (hisab falak)
- pywebpush (notifikasi push)
- SQLite (dev) / PostgreSQL (prod)

## Prasyarat

- Python 3.11 atau lebih baru
- Node.js 18+ (untuk build CSS Tailwind)
- Git

## Instalasi

```bash
# 1. Clone
git clone https://github.com/gibranAV/aplikasi-masjidku.git
cd aplikasi-masjidku

# 2. Virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# 3. Dependensi Python
pip install -r requirements.txt

# 4. Dependensi frontend
npm install

# 5. Konfigurasi environment
cp .env.example .env
# Edit .env: isi DJANGO_SECRET_KEY, ALLOWED_HOSTS, dan opsional VAPID_*
```

## Konfigurasi Environment (`.env`)

```env
DEBUG=true
DJANGO_SECRET_KEY=dev-secret-change-me-in-production
ALLOWED_HOSTS=*
SITE_NAME=Masjid ku
SITE_URL=http://127.0.0.1:8000

# Astronomi / Ilmu Falak (skyfield-falak-api). Kosong = fallback hitungan lokal.
FALAK_API_BASE=http://127.0.0.1:5000
FALAK_API_TIMEOUT=20
FALAK_EPHEMERIS_PATH=

# Web Push (VAPID) — buat keypair sendiri (lihat bagian Notifikasi)
VAPID_PUBLIC_KEY=
VAPID_PRIVATE_KEY=
VAPID_ADMIN_EMAIL=admin@masjidku.id
```

## Basis Data

```bash
python manage.py migrate
python manage.py createsuperuser   # opsional, atau pakai seed_demo
```

### Seed data demo (opsional)

```bash
python manage.py seed_demo
# Membuat superadmin + masjid demo "Masjid At-Taubah Anyar" + data contoh
# Login: admin@masjidku.id / admin123
```

### Titik observasi hilal (referensi)

Tabel `ObservationSite` terisi otomatis lewat migrasi `astronomy.0002_seed_sites` (103 titik pesisir Indonesia).

## Build CSS Tailwind

`static/css/styles.css` adalah **hasil build statis**, bukan di-generate on-the-fly. Setiap menambah class Tailwind baru di template, jalankan:

```bash
npm run build:css
```

## Menjalankan Aplikasi

```bash
# Server Django (pengembangan)
python manage.py runserver 0.0.0.0:8000
```

Akses: http://127.0.0.1:8000/

### Service falak (untuk hisab falak presisi)

Hisab falak memerlukan service eksternal `skyfield-falak-api`. Jalankan lokal di port 5000:

```bash
git clone https://github.com/avivw/skyfield-falak-api
cd skyfield-falak-api
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m uvicorn main:app --host 127.0.0.1 --port 5000
```

Cek: http://127.0.0.1:5000/health → `"ephemeris_loaded": true`.

> Catatan: service falak butuh ephemeris DE440s (~32 MB) yang diunduh otomatis saat startup.

### Notifikasi (cron)

Kirim notifikasi waktu sholat & pengingat imam (jalankan tiap menit):

```bash
python manage.py kirim_notif_sholat
```

Contoh cron (Linux/macOS):
```
* * * * * cd /path/aplikasi-masjidku && .venv/bin/python manage.py kirim_notif_sholat
```

Web Push memerlukan HTTPS di produksi dan VAPID key. Buat keypair:

```bash
python -c "
import base64
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
pk = ec.generate_private_key(ec.SECP256R1())
priv = pk.private_numbers().private_value.to_bytes(32, 'big')
pub = pk.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
b = lambda x: base64.urlsafe_b64encode(x).rstrip(b'=').decode()
print('PRIV=' + b(priv))
print('PUB=' + b(pub))
"
```

Masukkan hasilnya ke `.env` (`VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY`).

## Kredensial Default (seed_demo)

| Akun | Email | Kata sandi |
|------|-------|------------|
| Superadmin Platform | `admin@masjidku.id` | `admin123` |
| Bendahara DKM | `bendahara.attau@masjidku.id` | `admin123` |
| Bendahara Wakaf | `bendahara.wakaf@masjidku.id` | `admin123` |

> Superadmin membuat akun pengurus/petugas per masjid lewat menu **Platform → Pengguna**.

## Menjalankan Test

```bash
python manage.py test
# atau per app:
python manage.py test accounts mosques finance worship astronomy notifications platforms
```

## Struktur Proyek (ringkas)

```
aplikasi-masjidku/
├── accounts/        # User, Role, permission, auth
├── mosques/         # Masjid (tenant), Membership, Pengurus
├── dashboard/       # Dashboard pengurus + widget
├── finance/         # Keuangan masjid & wakaf
├── worship/         # Ibadah, jadwal sholat, petugas, khutbah, kajian
├── astronomy/       # Kalender, kiblat, hisab hilal, gerhana, pengaturan
├── notifications/   # Notifikasi + Web Push
├── platforms/       # Superadmin: masjid, pengguna, matriks izin
├── portal/          # Portal jamaah (baca saja)
├── templates/       # Template Django
├── static/          # CSS (build), JS, ikon
├── config/          # Settings, urls
└── manage.py
```

## Deployment (Produksi)

1. Set `.env` dengan `DEBUG=false`, `DJANGO_SECRET_KEY` kuat, `ALLOWED_HOSTS`, `HTTPS=true`.
2. `python manage.py migrate`
3. `python manage.py collectstatic --noinput`
4. Jalankan dengan Gunicorn/uWSGI + Nginx (reverse proxy HTTPS).
5. Jalankan service falak (port 5000) dan cron notifikasi.

## Lisensi

Lihat file `LICENSE` (jika ada). Jika belum ada, pilih lisensi open-source (mis. MIT) sesuai kebutuhan.

## Kontribusi

1. Fork repo
2. Buat branch fitur: `git checkout -b fitur/nama-fitur`
3. Commit: `git commit -m "feat: deskripsi"`
4. Push & buat Pull Request

---

**Dibuat dengan ❤️ untuk memakmurkan masjid.**