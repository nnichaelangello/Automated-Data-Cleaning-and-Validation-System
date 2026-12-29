# Forma Data Studio

Platform analisis data lokal tanpa kode untuk CadetX. Halaman utama Workflow Studio menyediakan impor CSV/Excel, eksplorasi data, preprocessing per kolom, pemodelan dan evaluasi. Menu Data Quality menyediakan audit kualitas otomatis. Antarmuka dibangun dengan HTML, CSS, dan JavaScript. CLI Python tetap tersedia untuk audit batch.

[Panduan Workflow Studio dan katalog metode](docs/workflow.md)

![Tampilan desktop Workflow Studio](docs/workflow.png)

## Mulai di Windows

Jalankan dari folder data-quality-pipeline. Untuk instalasi baru gunakan Python 3.11+.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe pipeline.py --studio
```

Buka [Workflow Studio](http://127.0.0.1:8765). Pilih **Iris** untuk klasifikasi atau **Diabetes** untuk regresi. Untuk audit otomatis, buka [Data Quality](http://127.0.0.1:8765/quality) dan pilih contoh **Logistik** untuk melihat imputasi, penghapusan duplikat dan deteksi anomali dalam satu analisis. Halaman Data Quality juga menerima drag-and-drop CSV UTF-8 hingga 4 MiB. Workflow Studio menerima CSV/XLSX/XLS hingga 8 MiB. Unduh ZIP untuk menyimpan hasil sebelum menutup server. Studio menyimpan sepuluh analisis terakhir di direktori temporer sesi. Gunakan Ctrl+C untuk menutup server. Opsi `--port` memilih port lain.

Pada Linux/macOS gunakan `.venv/bin/python`. Dalam venv aktif, perintah berikut berlaku di semua platform.

## CLI

```bash
python pipeline.py --input data/test_datasets/logistics.csv --output outputs/logistics
python pipeline.py --input data/test_datasets/retail.csv --output outputs/retail --imputation knn
python pipeline.py --input data/test_datasets/finance.csv --output outputs/finance --with-llm-summary
python pipeline.py --help
```

Pilih `--delimiter ";"` untuk CSV bertitik koma dan `--config <file.yaml>` untuk aturan khusus. `--baseline <profiling_report.json>` membandingkan skema dan rata-rata numerik terhadap profil sebelumnya. Gunakan folder output berbeda untuk tiap versi dataset. Folder yang sama akan memperbarui delapan file hasil.

## Arsitektur

```text
CSV → parser → metadata dan profil → cleaning → validasi → laporan dan CSV
                       │                │           │
                       └────────────────┴───────────┴──→ ringkasan statistik / Ollama
CLI dan Studio memanggil run_pipeline() untuk seluruh alur.
```

| Keluaran | Isi |
|---|---|
| cleaned_data.csv | Data bersih dalam urutan kolom asli |
| metadata_report.json | Kontrak metadata yang digunakan sejak Sprint 2 |
| profiling_report.json | Kardinalitas, konsistensi tipe, distribusi, korelasi, potensi PII, dan skor awal |
| profiling.png | Peta missing value, boxplot dan heatmap korelasi |
| cleaning_log.json | Skor sebelum/sesudah, hitungan perubahan, duplikat dan kandidat fuzzy |
| features.csv | Fitur turunan untuk analisis numerik, kategori, dan tanggal |
| validation_report.json | Skema, aturan yang dilanggar, skor anomali, drift, dan skor kesehatan |
| summary.json | Ringkasan bahasa Indonesia dan narasi Ollama bila aktif |

## Docker

```powershell
docker build -t forma-data .
docker run --rm -p 127.0.0.1:8765:8765 forma-data
docker run --rm -v "${PWD}/outputs:/app/outputs" forma-data --input data/test_datasets/logistics.csv --output outputs/docker
```

## Verifikasi dan demo

```bash
python -m pytest -q
python -m evaluation.run
```

Evaluasi menghasilkan laporan lima domain, confusion matrix, precision, recall, F1, ROC-AUC, dan grafik ROC di `outputs/evaluation`. Untuk uji browser, pasang `requirements-dev.txt`, jalankan Studio, lalu `python tests/browser_smoke.py` dengan Google Chrome terpasang. GitHub Actions menjalankan pytest dan smoke test Docker pada push dan pull request. Git LFS dikonfigurasi untuk CSV di `data/raw`; jalankan `git lfs install` sebelum menambahkan data mentah yang memang akan dibagikan.

[Presentasi PDF](docs/forma-demo.pdf) · [Presentasi interaktif](docs/presentasi.html) · [JSON Schema profil](docs/profiling.schema.json) · [Kontrak engine dan konfigurasi](docs/engine.md) · [Skenario demo dan interpretasi evaluasi](docs/demo.md) · [API metadata](docs/metadata.md) · [Desain awal dan eksplorasi](docs/fondasi.md)
