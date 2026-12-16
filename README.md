# PAUL AI Cloud

[![CI](https://github.com/namilanamula-a11y/paul-ai-cloud/actions/workflows/ci.yml/badge.svg)](https://github.com/namilanamula-a11y/paul-ai-cloud/actions/workflows/ci.yml)
[![PAUL AI Cloud](https://github.com/namilanamula-a11y/paul-ai-cloud/actions/workflows/paul.yml/badge.svg)](https://github.com/namilanamula-a11y/paul-ai-cloud/actions/workflows/paul.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

AI agent otonom berbasis cloud yang bisa dikendalikan dari Android.
PAUL berjalan **gratis** di GitHub Actions (tanpa kartu kredit, tanpa server
sendiri): Anda mengirim perintah dari aplikasi GitHub di Android, PAUL
merencanakan pekerjaan, membuka browser dengan Playwright, membaca halaman
web, menyimpan riwayat ke memori, lalu menghasilkan laporan.

## Cara menjalankan dari Android (utama)

1. Instal aplikasi **GitHub** dari Play Store dan masuk ke akun Anda.
2. Buka repository **paul-ai-cloud**.
3. Ketuk tab **Actions** → **PAUL AI Cloud** → **Run workflow**.
4. Isi tiga kolom input dinamisnya:
   - **command** — instruksi bebas Anda, contoh:
     `Ringkas halaman ini dan sebutkan poin pentingnya`
   - **url** — situs yang ingin dibuka, contoh: `https://example.org`
     (boleh dikosongkan bila URL sudah ditulis di dalam instruksi)
   - **mode** — cara PAUL bekerja:
     - `auto` — PAUL menebak dari kata-kata instruksi Anda
     - `ringkas` — baca halaman lalu buat ringkasan
     - `tautan` — ambil daftar tautan di halaman
     - `screenshot` — tangkapan layar penuh + ringkasan
     - `lengkap` — tautan + screenshot + ringkasan sekaligus
5. Ketuk **Run workflow**, tunggu selesai, lalu buka run tersebut dan unduh
   artifact **paul-output-…** — isinya laporan hasil, status, dan kendala
   (`.md`/`.json`), screenshot, log, dan database memori.

Contoh kombinasi: command `Analisis halaman ini`, url
`https://id.wikipedia.org/wiki/Indonesia`, mode `lengkap`.

> Catatan: tombol "Run workflow" di aplikasi GitHub Android tersedia pada
> versi aplikasi terbaru. Jika tidak muncul, buka `github.com` di browser
> Android (mode desktop bila perlu) → tab **Actions** → langkah yang sama.

## Pekerjaan terjadwal

Workflow yang sama bangun **setiap jam** dan memeriksa `config/tasks.json`.
Ubah file itu (bisa langsung dari aplikasi GitHub: buka file → ikon pensil)
untuk menambah tugas. Format cron adalah UTC:

```json
{"tasks": [
  {"name": "cek-berita-pagi", "cron": "0 1 * * *",
   "command": "Ringkas halaman ini", "url": "https://example.org",
   "mode": "ringkas", "enabled": true}
]}
```

Field `url` dan `mode` pada tugas terjadwal sama seperti input manual.

`0 1 * * *` = setiap hari pukul 01.00 UTC (08.00 WIB).

## AI: gratis tanpa API key, atau pakai provider pilihan Anda

- **Tanpa key (default, gratis):** planner bawaan memahami perintah umum
  Bahasa Indonesia/Inggris (buka URL, ringkas, ambil tautan, screenshot,
  klik teks dalam tanda kutip).
- **Dengan AI:** tambahkan secret `AI_API_KEY` (lihat di bawah) untuk
  provider apa pun yang kompatibel dengan OpenAI. Opsional atur variable
  `AI_BASE_URL` dan `AI_MODEL`. Rencana dari AI selalu divalidasi terhadap
  daftar aksi yang diizinkan sebelum dijalankan; jika provider gagal, PAUL
  otomatis kembali ke planner bawaan.

## Secrets (jangan pernah menulis key di kode)

Di GitHub: repository → **Settings** → **Secrets and variables** →
**Actions** → **New repository secret** → nama `AI_API_KEY`, isi key Anda.
Di Android langkah ini paling mudah lewat browser. File `.env.example`
hanya contoh nama variabel, bukan tempat menyimpan key asli.

## Menjalankan lokal / Termux

```bash
pip install -r requirements.txt
python -m playwright install chromium
python -m paul run "Buka https://example.com dan ringkas isinya"
python -m paul plan "Cek https://example.com"   # lihat rencana saja
python -m paul history                          # riwayat dari memori
python -m paul schedule --once                  # tugas terjadwal yang jatuh tempo
python -m paul resume <job_id>                  # lanjutkan job yang terputus
```

## Arsitektur

| Bagian | File |
| --- | --- |
| Program utama / CLI | `paul/cli.py`, `paul/__main__.py` |
| Integrasi AI + planner bawaan | `paul/planner.py` |
| Browser automation (Playwright) | `paul/browser_agent.py` |
| Memori riwayat (SQLite) | `paul/memory.py` |
| Scheduler (cron) | `paul/scheduler.py`, `config/tasks.json` |
| Runner: log, retry, checkpoint, pemulihan | `paul/runner.py` |
| Laporan Markdown + JSON | `paul/reporting.py` |
| Keamanan URL & robots.txt | `paul/safety.py` |
| Cloud (GitHub Actions) | `.github/workflows/paul.yml`, `ci.yml` |
| Tes | `tests/test_paul.py` |

## Keandalan & pemulihan

- Setiap langkah dicatat ke log dan checkpoint (`data/checkpoints/`).
- Langkah yang gagal dicoba ulang dengan jeda bertingkat.
- Job yang terputus dilanjutkan dengan `python -m paul resume <job_id>`,
  bukan diulang dari awal.
- Setiap job menghasilkan laporan di `reports/` dan tersimpan di memori
  SQLite (`data/paul.db`); di cloud keduanya diunggah sebagai artifact
  (tersimpan 30 hari).

## Batasan yang jujur

- GitHub Actions bukan server 24/7: PAUL bangun saat Anda menjalankan
  workflow atau pada jadwal per jam, bekerja, lalu berhenti. Itu yang
  membuatnya gratis.
- Repository publik: Actions gratis tanpa batas menit wajar. Repository
  privat: kuota menit gratis bulanan dari GitHub berlaku.
- PAUL hanya membuka URL publik http/https, menghormati `robots.txt`,
  tidak membobol login/CAPTCHA, dan tidak mengirim data pribadi ke formulir.
  Gunakan hanya untuk situs yang mengizinkan akses otomatis.

## Tes

```bash
python -m unittest discover -s tests -v
```

CI menjalankan tes yang sama pada setiap push, termasuk tes browser
Playwright membuka halaman sungguhan.

## Lisensi

[MIT](LICENSE) — bebas digunakan, diubah, dan disebarluaskan dengan
menyertakan pemberitahuan hak cipta.
