# AGENTS.md

## Aturan proyek

### Port untuk prototipe / preview
Saat membuat prototipe atau preview sementara, jalankan dev server di port yang **angka depannya berbeda** dari server pengembangan utama.

- Server utama aplikasi: `8000`
- Prototipe/preview: gunakan port dengan digit pertama berbeda, misalnya `3000`, `5000`, atau `9010`
- Jangan pakai `8001`, `8002`, dst. (digit pertama sama dengan server utama)

### Build CSS Tailwind
`static/css/styles.css` adalah hasil build statis, bukan di-generate on-the-fly.
Setiap menambah class Tailwind baru di template, jalankan ulang:

```
npm run build:css
```

Jika tidak di-rebuild, class baru (mis. `bg-blue-950`) tidak akan muncul di UI.

### Deploy ke VPS (wajib berurutan)
VPS memakai `config.settings.prod` dengan **manifest static storage**. Dua kesalahan yang pernah terjadi dan tidak boleh terulang:

1. `collectstatic` dijalankan tanpa `DJANGO_SETTINGS_MODULE=config.settings.prod` → memakai settings dev, `staticfiles.json` tidak dibuat, seluruh halaman 500 (`Missing staticfiles manifest entry`).
2. `collectstatic` dijalankan tetapi service tidak di-restart → manifest lama masih di memori, CSS baru tidak terpakai.

Urutan perintah yang benar setiap deploy:

```bash
su - almasajid
cd /srv/almasajid/app
git pull
DJANGO_SETTINGS_MODULE=config.settings.prod /srv/almasajid/venv/bin/python manage.py migrate
DJANGO_SETTINGS_MODULE=config.settings.prod /srv/almasajid/venv/bin/python manage.py collectstatic --noinput
exit
systemctl restart almasajid
```

- Jalankan `migrate` hanya bila ada migrasi baru; `pip install -r requirements.txt` hanya bila dependency berubah.
- `collectstatic` **wajib** memakai settings prod dan **wajib** diikuti `systemctl restart almasajid`.
- Setelah deploy aset, minta pengguna hard reload; service worker `almasajid-v5` akan membersihkan cache lama.
- Cek cepat: `ls -l staticfiles/staticfiles.json` dan
  `curl -s https://almasajid.my.id/auth/login/ | grep -o 'styles\.[a-f0-9]*\.css'`.

### Setelah mengubah `.env` atau memasang dependency
Gunicorn membaca `.env` dan memuat kode hanya saat proses mulai. Tanpa restart, worker lama tetap memakai konfigurasi lama (pernah terjadi: fase gerhana hilang karena `FALAK_EPHEMERIS_PATH` belum terbaca).

- Restart **sebagai root**, bukan user `almasajid`:
  ```bash
  systemctl restart almasajid
  ```
- Pastikan waktu start service lebih baru daripada `.env`:
  ```bash
  ENV_TS=$(stat -c %Y /srv/almasajid/app/.env)
  START_TS=$(date -d "$(systemctl show almasajid -p ExecMainStartTimestamp --value)" +%s)
  [ "$START_TS" -ge "$ENV_TS" ] && echo "OK" || echo "PERLU RESTART"
  ```
- Untuk fitur falak lokal (fase gerhana, ekliptika) diperlukan `skyfield` di venv Django **dan** `FALAK_EPHEMERIS_PATH` yang menunjuk file `de440s.bsp` yang benar-benar ada.


