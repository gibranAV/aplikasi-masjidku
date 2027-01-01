# Almasajid — Aplikasi Masjid Digital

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
SITE_NAME=Almasajid
SITE_URL=http://127.0.0.1:8000

# Astronomi / Ilmu Falak (skyfield-falak-api). Kosong = fallback hitungan lokal.
FALAK_API_BASE=http://127.0.0.1:5000
FALAK_API_TIMEOUT=20
FALAK_EPHEMERIS_PATH=

# Web Push (VAPID) — buat keypair sendiri (lihat bagian Notifikasi)
VAPID_PUBLIC_KEY=
VAPID_PRIVATE_KEY=
VAPID_ADMIN_EMAIL=admin@almasajid.my.id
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
# Login: admin@almasajid.my.id / admin123
```

### Titik observasi hilal (referensi)

Tabel `ObservationSite` terisi otomatis lewat migrasi `astronomy.0002_seed_sites` (103 titik pesisir Indonesia).

## Build CSS Tailwind

`static/css/styles.css` adalah **hasil build statis**, bukan di-generate on-the-fly. Setiap menambah class Tailwind baru di template, jalankan:

```bash
npm run build:css
```

## Menjalankan Aplikasi

Aplikasi terdiri dari **3 layanan** yang harus hidup agar SEMUA fitur berjalan:

| # | Layanan | Port | Fungsi | Mati akibat |
|---|---------|------|--------|------------|
| 1 | **Django** (aplikasi utama) | 8000 | Semua halaman & data | Terminal ditutup, laptop restart/tidur |
| 2 | **Falak (skyfield-falak-api)** | 5000 | Jadwal sholat, kalender Hijriah, hisab hilal, gerhana, diagram | Sama seperti di atas |
| 3 | **Tunnel HTTPS** (ngrok/cloudflare) | – | Mengubah aplikasi jadi `https://` agar Kompas sensor, Notifikasi Push, dan Install PWA aktif di HP | Terminal ditutup, koneksi internet putus, laptop restart |

> Django dan Falak saling terhubung otomatis lewat `FALAK_API_BASE` di `.env`.
> Jika Falak mati, aplikasi tetap jalan dengan **fallback** (hitungan lokal/tabular), namun kalender & hisab presisi tidak tersedia.

### Mode A — Akses LAN saja (`0.0.0.0:8000`, HTTP)

Cocok untuk uji cepat di rumah satu Wi‑Fi. **Tanpa install apa pun tambahan.**

```bash
# Terminal 1 — Django
.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000

# Terminal 2 — Falak
cd ..\skyfield-falak-api
.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 5000
```

1. Cari IP laptop: `ipconfig` → IPv4 (mis. `192.168.250.13`).
2. Di HP (satu Wi‑Fi): buka `http://192.168.250.13:8000`.

**Yang BERJALAN:** semua halaman, login, CRUD, dashboard mobile/desktop.
**Yang MATI (batasan HTTP non-localhost):** Kompas sensor HP, Notifikasi Web Push, Install PWA, Service Worker/offline.

### Mode B — Akses penuh via ngrok (HTTPS) — direkomendasikan untuk uji HP

Semua fitur hidup termasuk Kompas, Push, dan PWA.

```bash
# pastikan Django + Falak jalan (lihat Mode A), lalu:
ngrok http 8000
```

Salin URL `https://xxxx.ngrok-free.dev` dari output → buka di HP → klik **"Visit Site"** bila muncul halaman peringatan ngrok.

**Agar URL tidak berubah tiap restart** (gratis 1 domain):
1. https://dashboard.ngrok.com/domains → *Claim a free static domain*.
2. Jalankan: `ngrok http 8000 --url=<domain-statis>.ngrok-free.dev`

**Alternatif tanpa akun:** Cloudflare Tunnel (tanpa daftar):
```bash
winget install --id Cloudflare.cloudflared
cloudflared tunnel --url http://localhost:8000
```
Memunculkan URL `https://xxx.trycloudflare.com` (berubah tiap jalan).

### Menyalakan ulang saat ada yang MATI (checklist pemulihan)

Jalankan pengecekan ini di PowerShell:

```powershell
# 1) Django hidup?
Invoke-WebRequest http://127.0.0.1:8000/ -UseBasicParsing

# 2) Falak hidup + ephemeris siap?
Invoke-RestMethod http://127.0.0.1:5000/health | Select-Object ephemeris_loaded

# 3) Ngrok hidup? (cek URL publik)
Invoke-RestMethod http://127.0.0.1:4040/api/tunnels | Select-Object -Expand tunnels | Select-Object public_url
```

Nyalakan yang mati:

```powershell
# Django (terminal baru, dari folder proyek)
.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000

# Falak (terminal baru, dari folder skyfield-falak-api)
.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 5000

# Ngrok (terminal baru)
ngrok http 8000
```

**Tips anti-mati:**
- Matikan sleep: *Settings → System → Power → Sleep = Never* (layar boleh mati).
- Internet HP dan laptop harus aktif; laptop jadi "server".
- Untuk 24/7 sungguhan → deploy ke VPS/hosting (lihat bagian Deployment).

### Menjalankan manual via terminal VS Code (3 terminal)

Buka panel terminal VS Code, klik ikon **+** (atau `Ctrl+Shift+`` `) untuk membuat terminal baru — **satu layanan per terminal** agar log-nya terpisah dan tiap layanan bisa dihentikan sendiri-sendiri dengan `Ctrl+C`.

**Terminal 1 — Django (aplikasi utama, port 8000):**
```powershell
cd "F:\DKM MASJID ATTAUBAH\project-app\project-1"
.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

**Terminal 2 — Falak (hisab astronomi, port 5000):**
```powershell
cd "C:\Users\lenov\AppData\Local\Temp\kilo\falak-proto\skyfield-falak-api"
.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 5000
```
Tunggu sampai muncul `Application startup complete`. Uji: buka `http://127.0.0.1:5000/health` → harus `"ephemeris_loaded": true`.
> Sesuaikan path bila skyfield-falak-api Anda berada di lokasi lain.

**Terminal 3 — Ngrok (HTTPS untuk uji HP, opsional):**
```powershell
ngrok http 8000
```
Salin URL `https://xxxx.ngrok-free.dev` dari output → buka di browser HP → klik **"Visit Site"** jika muncul halaman peringatan ngrok.

**Akses:**
| Tujuan | Alamat |
|---|---|
| Laptop sendiri | `http://127.0.0.1:8000` |
| HP satu Wi‑Fi (fitur dasar) | `http://<IP-laptop>:8000` (cek `ipconfig`) |
| HP semua fitur (kompas/push/PWA) | URL ngrok `https://…` |

**Menghentikan:** fokuskan ke terminal layanan → `Ctrl+C`. Untuk menghentikan semua sekaligus, ulangi `Ctrl+C` di tiap terminal.

**Verifikasi setelah start (optional):**
```powershell
Invoke-WebRequest http://127.0.0.1:8000/ -UseBasicParsing | Select-Object StatusCode
Invoke-RestMethod http://127.0.0.1:5000/health | Select-Object ephemeris_loaded
Invoke-RestMethod http://127.0.0.1:4040/api/tunnels | Select-Object -Expand tunnels | Select-Object public_url
```

### Menyalakan cepat dengan satu klik (opsional)

Proyek ini menyertakan `start-all.ps1` yang menjalankan Django + Falak + Ngrok sekaligus di terminal terpisah:

```powershell
powershell -ExecutionPolicy Bypass -File .\start-all.ps1
```

Bila letak skyfield-falak-api tidak standar, tentukan lokasinya:

```powershell
powershell -ExecutionPolicy Bypass -File .\start-all.ps1 -FalakDir "D:\tools\skyfield-falak-api"
# dan domain statis (opsional):
powershell -ExecutionPolicy Bypass -File .\start-all.ps1 -NgrokUrl "abc-123.ngrok-free.dev"
```

> **Penting:** jangan menaruh skyfield-falak-api di folder `Temp` — folder itu dapat terhapus. Clone ke lokasi permanen (mis. di samping proyek).

### Cron notifikasi waktu sholat (Windows Task Scheduler)

Notifikasi otomatis (adzan & pengingat imam) butuh perintah ini jalan **tiap menit**:

```powershell
#sekali saja, jalankan di PowerShell (boleh non-admin):
schtasks /create /f /sc minute /mo 1 /tn "NotifSholat" /tr "cmd /c cd /d ""%PROJECT_PATH%"" && .venv\Scripts\python.exe manage.py kirim_notif_sholat"
```
Ganti `%PROJECT_PATH%` dengan folder proyek Anda. Hapus dengan: `schtasks /delete /tn NotifSholat /f`.

Linux/cPanel: `* * * * * cd /path && .venv/bin/python manage.py kirim_notif_sholat`

### Sinkron harga emas (nisab zakat)

Harga emas diperbarui harian — tambahkan cron Task Scheduler harian:

```bash
python manage.py sync_harga_emas --history
```

## Instalasi Service Falak (sekali saja)

```bash
git clone https://github.com/avivw/skyfield-falak-api
cd skyfield-falak-api
python -m venv .venv
# Windows:
.venv\Scripts\pip install -r requirements.txt
# Linux/macOS:
.venv/bin/pip install -r requirements.txt
```

Jalankan (port 5000):
```bash
# Windows:
.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 5000
# Linux/macOS:
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 5000
```

Cek: http://127.0.0.1:5000/health → `"ephemeris_loaded": true`
(ephemeris DE440s ~32 MB diunduh otomatis saat pertama kali start — butuh internet).

## Notifikasi Web Push (VAPID)

Web Push memerlukan **HTTPS** (pakai Mode B) dan keypair VAPID:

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

Isi `VAPID_PRIVATE_KEY` / `VAPID_PUBLIC_KEY` di `.env`. Lalu di HP:
**Notifikasi → Pengaturan Notifikasi → Aktifkan** → izinkan notifikasi.

## Kredensial Default (seed_demo)

| Akun | Email | Kata sandi |
|------|-------|------------|
| Superadmin Platform | `admin@almasajid.my.id` | `admin123` |
| Bendahara DKM | `bendahara.attau@almasajid.my.id` | `admin123` |
| Bendahara Wakaf | `bendahara.wakaf@almasajid.my.id` | `admin123` |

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