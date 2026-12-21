# Automated Data Cleaning & Validation System

> Backend engine yang secara otomatis memprofilkan, membersihkan, dan memvalidasi dataset apa pun sebelum digunakan — dilengkapi lapisan interpretasi berbasis LLM.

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

## 📂 Struktur Folder

```
src/                  → kode sumber tiap modul
data/                 → dataset mentah, hasil olahan, dataset uji multi-domain
tests/                → unit & integration test (pytest)
docs/                  → dokumentasi per modul
configs/              → file konfigurasi YAML
outputs/              → hasil report & log pipeline
.github/workflows/     → CI (GitHub Actions)
pipeline.py            → entry point CLI
```

## 🛠️ Tech Stack

Python · pandas · scikit-learn · PyOD · PyYAML · pytest · Docker · GitHub Actions · LLM API (Anthropic/OpenAI/Ollama)

## 🚀 Status Pengembangan

| Modul | Status |
| --- | --- |
| 1. Profiling | 🔄 Belum dimulai |
| 2. Cleaning | 🔄 Belum dimulai |
| 3. Validation | 🔄 Belum dimulai |
| 4. Automation | 🔄 Belum dimulai |

## ⚙️ Cara Instalasi (akan dilengkapi seiring progres)

```bash
git clone <repo-url>
cd data-quality-pipeline
pip install -r requirements.txt
```

## ▶️ Cara Menjalankan (akan dilengkapi di Modul 4)

```bash
python pipeline.py --input data/raw/dataset.csv --output outputs/
```

## 📄 Lisensi

Proyek pembelajaran — CadetX Virtual Work Experience Program.
