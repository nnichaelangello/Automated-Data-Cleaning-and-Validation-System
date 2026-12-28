# Kontrak engine

## Orchestrator

`run_pipeline(source, output, config_path=DEFAULT_CONFIG, delimiter=",", method=None, llm=False, baseline=None)` di src/orchestrator/runner.py menjalankan batch di memori dan mengembalikan dictionary dengan kunci profile, cleaning, validation dan summary. Artifact dibuat di staging dan dipublikasikan setelah semua tahap berhasil. Lock melindungi penulisan bersamaan ke folder yang sama. Jika proses dibunuh paksa, pastikan proses sudah berhenti sebelum menghapus direktori .pipeline-running untuk menjalankan kembali.

CSV harus UTF-8 dengan header terisi dan unik. UTF-8 BOM, kutipan, sel multiline, dan delimiter kustom didukung. Input mentah serta baseline harus berada di luar nama file keluaran yang akan ditimpa. Nilai dan teks asli dapat muncul di cleaned_data.csv atau pratinjau Studio. Gunakan data sintetis saat membagikan demo.

## Profiling

`describe(frame, metadata, config)` menerima DataFrame string dengan sel kosong direpresentasikan sebagai None, metadata dari table_metadata, dan pengaturan validation. Laporan berisi rows, columns, quality dan correlations. Setiap kolom menyimpan name, type, semantic, missing, type_counts, unique, consistency, potential_pii, flags dan statistics. Konsistensi adalah proporsi nilai nonkosong dengan tipe terbanyak. Statistik numerik menggunakan mean, standar deviasi sampel, min, kuartil dan max. Nilai tak terdefinisi ditulis sebagai null.

Korelasi Pearson memakai pasangan data yang tersedia. Gambar profil membatasi visualisasi ke 100 baris × 20 kolom pertama serta delapan kolom numerik. Laporan JSON memuat seluruh kolom. Aturan profil menandai kolom kosong, tipe campuran, tingkat missing yang melampaui ambang dan nilai yang menyerupai PII.

## Cleaning

`clean(frame, profile, config)` menghasilkan DataFrame baru dan log. Pipeline memangkas whitespace, mengubah token missing menjadi sel kosong, lalu menghapus duplikat identik setelah normalisasi awal. Tanggal dikenali dari konfigurasi dan ditulis dalam ISO. Kategori yang hanya berbeda kapitalisasi mengikuti bentuk paling lazim. Dengan fill_categories, modus mengisi nilai kategori kosong. Teks bebas, nama, email, ID, kolom campuran dan kolom sepenuhnya kosong mempertahankan nilai kosong.

Imputasi numerik mendukung median, mean, most_frequent, KNN dan regresi iteratif. KNN dan regresi memakai matriks kolom numerik yang layak. Keluaran features.csv memisahkan z-score numerik, frekuensi kategori dan tahun dari dataset bersih. Kecocokan fuzzy menggunakan kemiripan urutan karakter di dalam kelompok dengan inisial sel yang sama, maksimum 20 pembanding terakhir per kelompok dan 100 pasangan per laporan. Kandidat fuzzy tetap tersedia untuk diperiksa manusia.

Skor kualitas = 100 × proporsi sel terisi × proporsi baris unik. Dataset tanpa baris mendapat skor 0. Nomor removed_source_records dan kandidat fuzzy merujuk ke urutan record data asal mulai dari satu.

## Validation

`validate(frame, profile, config, baseline=None)` memeriksa data bersih dengan skema hasil inferensi profil awal. Rentang numerik default menggunakan pagar IQR. Komposisi tipe mentah digunakan untuk mendeteksi sel yang menyimpang dari tipe dominan. Classifier TF-IDF character n-gram membandingkan header dengan kosakata referensi sebagai petunjuk tambahan untuk email, telepon dan kode pos. Prediksi petunjuk header dapat keliru pada singkatan atau bahasa di luar kosakata.

Nomor record pada issues dan anomalies menunjuk ke posisi dalam cleaned_data.csv mulai dari satu. Skor kesehatan = persentase record bersih yang bebas dari temuan aturan maupun anomali. Nilai severity high atau warning menyatakan prioritas tinjauan. Ukuran sampel, proporsi outlier atau kesalahan inferensi dapat memengaruhi hasil.

Untuk sampel yang mencukupi, fitur numerik bervariasi distandardisasi sebelum Isolation Forest, LOF dan autoencoder rekonstruksi berbasis MLP dijalankan. Satu suara menghasilkan warning, sedikitnya dua suara menghasilkan high. scores memuat rata-rata persentil dari ketiga skor per record. Drift membandingkan kolom baru/hilang, perubahan tipe dan pergeseran mean lebih dari tiga simpangan baku baseline.

Contoh aturan yang dapat ditempatkan di validation.rules pada salinan konfigurasi:

```yaml
contact:
  required: true
  format: email
units:
  range: [1, 500]
stage:
  allowed: ["paid", "shipped"]
```

Format eksplisit mendukung email, phone, postcode, dan id. Required memeriksa hasil setelah cleaning. Format telepon dan kode pos adalah pemeriksaan bentuk umum. Untuk aturan bisnis spesifik, gunakan allowed atau range. Aturan dengan nama kolom yang tidak ditemukan menghasilkan pesan kesalahan.

## Ringkasan opsional

`summarize(profile, cleaning, validation, model=None)` selalu menyusun ringkasan berdasarkan angka aktual. Untuk narasi generatif, sediakan Ollama lokal di port 11434 dengan model yang terpasang dan cocok dengan llm.model, lalu pilih --with-llm-summary atau llm.enabled di YAML. Permintaan model hanya membawa hitungan agregat. Jika model atau layanannya gagal, ringkasan statistik tetap tersedia dan summary.json mencatat statusnya.
