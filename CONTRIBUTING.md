# Berkontribusi

Terima kasih sudah membantu mengembangkan PAUL AI Cloud.

## Menyiapkan lingkungan

```bash
pip install -r requirements.txt
python -m playwright install chromium
python -m unittest discover -s tests -v
```

## Aturan main

- Semua tes harus lulus sebelum pull request digabung (CI memeriksanya).
- Jangan commit secret apa pun; gunakan GitHub Secrets / environment.
- Aksi browser baru harus masuk daftar `ALLOWED_ACTIONS` di
  `paul/planner.py` dan lolos validasi `Step.validate()`.
- Hormati `robots.txt` dan ketentuan layanan situs yang diakses.
- Tulis commit yang jelas, contoh: `feat: tambah aksi screenshot penuh`.
