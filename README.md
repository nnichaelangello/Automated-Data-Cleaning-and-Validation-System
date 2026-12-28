# Automated Data Cleaning & Validation System

Backend Python untuk memeriksa dataset tabular lintas domain. Versi minggu 2 membaca CSV dan menghasilkan metadata per kolom. Laporan membantu membedakan angka, tanggal, kategori, teks, dan nilai campuran sebelum tahap cleaning.

## Status Sprint 2

Profiling sudah mencakup ekstraksi metadata. Cleaning, validation, dan orkestrasi lengkap dijadwalkan pada sprint berikutnya.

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

## 📌 Tentang Proyek

Proyek ini membangun sebuah **data gatekeeper** otomatis: sistem yang menganalisis struktur dan kualitas dataset mentah, membersihkannya dari nilai hilang, duplikasi, dan format tidak konsisten, lalu memvalidasinya menggunakan kombinasi rule-based logic dan model machine learning. Seluruh proses terintegrasi dalam satu pipeline end-to-end yang dapat dijalankan dengan satu perintah.

Berbeda dari implementasi standar, proyek ini dirancang dengan dua prinsip utama:

- **Adaptif & fleksibel** — bekerja pada dataset dari domain apa pun (finance, retail, healthcare, dll.) tanpa perlu mengubah kode.
- **Dilengkapi lapisan LLM** — menerjemahkan hasil teknis (profiling, cleaning log, validation report) menjadi insight berbahasa natural yang mudah dipahami.

Dikerjakan secara individu (solo) dalam durasi **4 bulan**.

## 🧩 Arsitektur Singkat

```
Dataset Mentah
     │
     ▼
[ Modul 1: Profiling ] ──▶ profiling_report.json
     │
     ▼
[ Modul 2: Cleaning ] ──▶ cleaned_data.csv + cleaning_log.json
     │
     ▼
[ Modul 3: Validation ] ──▶ validation_report.json
     │
     ▼
[ Modul 4: Orchestrator / CLI / Docker ]
     │
     ▼
Output akhir: dataset bersih + laporan + insight (LLM)
```

## Rencana tech stack

Python · pandas · scikit-learn · PyOD · PyYAML · pytest · Docker · GitHub Actions · LLM API (Anthropic/OpenAI/Ollama)

## Program

Proyek pembelajaran — CadetX Virtual Work Experience Program.
