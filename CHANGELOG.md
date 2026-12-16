# Changelog

## 0.2.0 — 2026-12-16

Input perintah dinamis melalui GitHub Actions:

- Tiga kolom input saat **Run workflow** dari Android: `command`
  (instruksi bebas), `url` (situs target, opsional), dan `mode`
  (auto/ringkas/tautan/screenshot/lengkap).
- CLI mendukung `--url` dan `--mode`; tugas terjadwal di
  `config/tasks.json` juga mendukung field `url` dan `mode`.
- Input pengguna diteruskan ke shell lewat environment variable,
  bukan interpolasi langsung, untuk mencegah injeksi perintah.
- Laporan kini memuat baris **Kendala** (atau "Tidak ada kendala").
- Seluruh modul v0.1.0 dipertahankan; tes ditambah untuk input dinamis.

## 0.1.0 — 2026-12-16

Rilis pertama PAUL AI Cloud:

- Planner AI (provider kompatibel OpenAI, opsional lewat GitHub Secrets)
  dengan fallback planner bawaan gratis berbahasa Indonesia/Inggris.
- Browser automation Playwright: buka halaman, baca & ringkas isi, ambil
  tautan, screenshot, klik teks, verifikasi teks.
- Memori riwayat SQLite, scheduler cron, log, laporan Markdown/JSON,
  retry dengan backoff, checkpoint, dan `resume` untuk job terputus.
- GitHub Actions: jalankan manual dari Android (`workflow_dispatch`),
  tugas terjadwal per jam, dan CI pada setiap push.
- Keamanan: hanya URL publik http/https, blokir jaringan internal,
  hormati `robots.txt`, tanpa secret di kode.
