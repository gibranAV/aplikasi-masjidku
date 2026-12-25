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
