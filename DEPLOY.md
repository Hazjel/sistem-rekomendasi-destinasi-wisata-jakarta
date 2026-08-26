# Panduan Deploy

Sistem = 2 repo terpisah (frontend React, backend FastAPI). Backend harus
online lebih dulu, karena frontend memanggilnya.

## Jalur yang dipakai — semua di Vercel (gratis, tanpa kartu)

2 project Vercel terpisah (repo tetap terpisah):
- **Frontend** → Vercel (situs statis React). Foto venue sudah di-bundle
  sebagai aset statis (`public/photos/`), jadi tak butuh backend untuk gambar.
- **Backend** → Vercel (FastAPI, entrypoint root `app.py`).
  `maxDuration` diset 60 s agar rute GWO-TS multi-hari tak timeout (aktualnya
  ~1–2 s/run, jauh di bawah batas). Dependensi dirampingkan di
  `requirements.txt`.

> **Catatan risiko:** ukuran paket backend (pandas+sklearn+scipy) besar dan
> mendekati batas Vercel. Bila deploy backend gagal karena ukuran, opsi
> alternatif ada di bagian arsip (Render free — gratis, tanpa kartu, hanya
> "tidur" saat idle).

Urutan: (1) deploy backend Vercel, (2) deploy frontend Vercel dengan
`VITE_API_URL` = URL backend, (3) set `FRONTEND_ORIGINS` di backend = URL
frontend.

### Langkah backend (repo ini) → Vercel

1. [vercel.com](https://vercel.com) → daftar via GitHub (gratis, tanpa kartu).
2. **Add New → Project** → import repo ini. Vercel mendeteksi `app.py`
   sebagai aplikasi FastAPI dan memasang dependensi dari `requirements.txt`.
3. **Environment Variables**: `FRONTEND_ORIGINS` (isi setelah frontend deploy),
   `GOOGLE_PLACES_KEY` (opsional — foto sudah statis, biasanya tak perlu).
4. **Deploy** → catat URL, uji `https://<backend>/health`.

### Langkah frontend (repo web-wisata-jakarta) → Vercel

1. **Add New → Project** → import repo `web-wisata-jakarta` (preset Vite).
2. **Environment Variables**: `VITE_API_URL` = URL backend (tanpa `/` akhir).
3. **Deploy** → catat URL frontend.

### Sambungkan (CORS)

Balik ke project backend → Settings → Environment → `FRONTEND_ORIGINS` = URL
frontend → Redeploy backend.

---

## Foto venue (sudah beres)

161 foto sudah diunduh ke `web-wisata-jakarta/public/photos/{venue_id}.jpg`
via `python src/preprocessing/bundle_photos.py` (butuh `GOOGLE_PLACES_KEY`).
Frontend memuatnya sebagai aset statis Vercel — **tak perlu Google key saat
runtime**. Untuk memperbarui foto, jalankan ulang skrip itu lalu commit.

---

## (Arsip) Jalur serverless Vercel & Render

Bagian di bawah dipertahankan sebagai alternatif bila diperlukan.

---

## Jalur A — Semua di Vercel

### A1. Backend (repo ini) → Vercel project

1. Push repo ini ke GitHub (5 CSV serving sudah dikeluarkan dari LFS jadi file
   biasa, jadi Vercel bisa membacanya — tak perlu `git lfs pull`).
2. [vercel.com](https://vercel.com) → **Add New** → **Project** → import repo ini.
3. Vercel mendeteksi FastAPI dari entrypoint root `app.py`; `vercel.json`
   mengatur durasi function dan menyertakan dataset serving.
4. **Environment Variables**:
   - `FRONTEND_ORIGINS` = URL frontend Vercel (isi setelah A2).
   - `GOOGLE_PLACES_KEY` = (opsional) foto venue.
5. Deploy. Catat URL backend, mis. `https://wisata-api.vercel.app`.
   Uji: `https://<backend>/health` → `{"status":"ok", ...}`.

Bila deploy gagal karena ukuran/timeout: gunakan Jalur B (Render).

### A2. Frontend (repo web-wisata-jakarta) → Vercel project

Sama seperti Jalur B bagian frontend (lihat bawah), set `VITE_API_URL` ke URL
backend dari A1.

---

## Jalur B — Vercel (frontend) + Render (backend)

Backend FastAPI (repo ini) → **Render** (server Python persisten).
Frontend React/Vite → **Vercel** (situs statis).

> **Catatan cold-start (Render free):** service tidur setelah ~15 menit idle.
> Request pertama sesudah tidur perlu ~30 detik untuk bangun. Sebelum demo/
> sidang, buka URL backend `…/health` sekali untuk "memanaskan" service.

---

## Bagian 1 — Backend ke Render

1. Push repo ini ke GitHub (sudah, kalau belum: `git push`).
2. Buka [render.com](https://render.com) → daftar (bisa via GitHub, gratis, tanpa kartu).
3. **New** → **Blueprint** → pilih repo ini. Render membaca `render.yaml` otomatis.
4. Setelah service dibuat, masuk **Environment**, isi:
   - `FRONTEND_ORIGINS` = URL Vercel kamu (isi setelah Bagian 2, mis.
     `https://web-wisata-jakarta.vercel.app`). Boleh beberapa, pisah koma.
   - `GOOGLE_PLACES_KEY` = (opsional) key Google Places untuk foto venue.
     Kosongkan kalau tak punya — sistem tetap jalan tanpa foto.
5. Tunggu build selesai. Catat URL backend, mis. `https://wisata-jakarta-api.onrender.com`.
6. Uji: buka `https://<backend>/health` → harus muncul `{"status":"ok", ...}`.

Kalau build gagal di `git lfs pull`: pastikan dataset CSV memang ada di repo
GitHub via LFS. Alternatif: commit 5 CSV serving (clustered venues, allpairs,
inzone, motor, hotels) sebagai file biasa di branch deploy.

---

## Bagian 2 — Frontend ke Vercel

1. Push repo `web-wisata-jakarta` ke GitHub.
2. Buka [vercel.com](https://vercel.com) → daftar via GitHub (gratis).
3. **Add New** → **Project** → import repo `web-wisata-jakarta`.
   Framework preset: **Vite** (otomatis terdeteksi).
4. **Environment Variables**, tambahkan:
   - `VITE_API_URL` = URL backend Render dari Bagian 1
     (mis. `https://wisata-jakarta-api.onrender.com`) — **tanpa** garis miring akhir.
5. **Deploy**. Catat URL frontend, mis. `https://web-wisata-jakarta.vercel.app`.

---

## Bagian 3 — Sambungkan (CORS)

1. Kembali ke Render → **Environment** → set `FRONTEND_ORIGINS` = URL Vercel
   (Bagian 2). Simpan → Render redeploy otomatis.
2. Buka URL Vercel. Rencanakan itinerary — kalau muncul rekomendasi, sambungan
   frontend↔backend berhasil.

Kalau muncul error CORS di console browser: pastikan `FRONTEND_ORIGINS` persis
sama dengan domain Vercel (termasuk `https://`, tanpa garis miring akhir).

---

## Ringkas alur data

```
Browser → Vercel (frontend statis) → fetch VITE_API_URL → Render (FastAPI)
                                                             ↓ load CSV sekali
                                                             ↓ CBF + GWO-TS
                                                          itinerary JSON
```

Peta & rute jalan (OSRM) diambil frontend langsung dari server publik OSRM —
tak lewat backend, tak butuh konfigurasi tambahan.
