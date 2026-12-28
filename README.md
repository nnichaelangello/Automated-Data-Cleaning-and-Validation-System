# Automated Data Cleaning & Validation System

Backend Python untuk memeriksa dataset tabular lintas domain. Versi minggu 2 membaca CSV dan menghasilkan metadata per kolom. Laporan membantu membedakan angka, tanggal, kategori, teks, dan nilai campuran sebelum tahap cleaning.

## Menjalankan di Windows

Dari folder proyek, gunakan Python 3.11 atau lebih baru. Untuk instalasi baru di PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Jalankan contoh dan tes:

```powershell
.\.venv\Scripts\python.exe pipeline.py --input data/test_datasets/healthcare.csv --output outputs/healthcare
.\.venv\Scripts\python.exe -m pytest -q
```

Pada Linux/macOS, gunakan .venv/bin/python. Setiap proses sukses menulis metadata_report.json ke folder output. Pilih folder berbeda untuk menyimpan beberapa laporan. Opsi --delimiter ";" membaca CSV dengan pemisah titik koma. Opsi --config memilih file YAML lain.

## Struktur proyek

- data/test_datasets menyimpan CSV sintetis untuk finance, retail, dan healthcare.
- src/profiling berisi inferensi dan parser CSV. pipeline.py menyediakan CLI.
- configs menyimpan pengaturan inferensi. tests memeriksa perilaku melalui API dan CLI.
- src/cleaning, src/validation, src/orchestrator dan src/llm_interpreter disediakan untuk sprint berikutnya.

[Desain, eksplorasi dataset, dan backlog](docs/fondasi.md) · [Kontrak fungsi dan interpretasi laporan](docs/metadata.md)

## Docker dasar

```powershell
docker build -t data-quality-pipeline .
docker run --rm -v "${PWD}/outputs:/app/outputs" data-quality-pipeline --input data/test_datasets/finance.csv --output outputs/finance
```
