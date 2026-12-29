# Workflow Studio

Halaman utama menyediakan editor pipeline bertahap. Navigasi di sisi kiri membuka tahap mana pun setelah dataset tersedia. **Data Quality** di navigasi atas membuka pipeline audit otomatis yang sudah ada. Semua langkah Workflow Studio dapat dikonfigurasi melalui formulir, termasuk penyimpanan dan pemuatan kembali resep.

## Mencoba alur lengkap

1. Klik **Iris** atau impor CSV/Excel. Pada workbook dengan beberapa sheet, pilih worksheet. Periksa nama kolom, tipe terdeteksi, banyaknya nilai unik, sel kosong, dan pratinjau. Ubah tipe melalui dropdown jika sebuah kode numerik sebenarnya mewakili kategori.
2. Opsional, tambahkan kondisi di **Filter baris sebelum analisis**. Semua kondisi harus terpenuhi. Pembanding tanggal memakai ISO. Filter diterapkan sebelum EDA dan pemilihan fitur.
3. Buka **Eksplorasi**. Pilih grafik, pilih kolom sumbu yang ditawarkan, lalu klik **Tambah grafik**. Misalnya pilih scatter plot untuk membandingkan dua ukuran kelopak. Sebuah workflow dapat meminta hingga 12 grafik EDA.
4. Di **Preprocessing**, pilih fitur masukan. Tentukan metode umum dan buka **Pengaturan per kolom** untuk pengecualian. Pilihan encoding terkunci ketika tidak ada fitur kategorikal terpilih. Kolom tanggal dapat dipecah menjadi komponen kalender, teks dapat diubah menjadi TF-IDF atau panjang teks. PCA menggunakan matriks numerik hasil transformasi.
5. Di **Model & evaluasi**, pilih **Klasifikasi**, target bunga, model utama dan strategi evaluasi. Aktifkan hingga tiga model pembanding. Untuk regresi, gunakan contoh **Diabetes** dan pilih kolom target. Clustering dan analisis tanpa model dapat dijalankan tanpa target.
6. Klik **Jalankan workflow**. Hasil menampilkan statistik, pratinjau, grafik, dan metrik. **Unduh ZIP** menyimpan semua berkas bersama resep. **Simpan resep** dan **Muat resep JSON** dapat digunakan tanpa menulis atau menyunting JSON.

## Input dan skema

CSV UTF-8/BOM mendukung koma, titik koma, tab, dan pipa. Gunakan pilihan pemisah manual jika deteksi otomatis keliru. XLSX dan XLS memakai baris pertama worksheet sebagai header. Sel formula Excel memerlukan hasil yang sudah dihitung dan disimpan oleh aplikasi spreadsheet. Nilai string seperti 0001 dipertahankan saat membaca file. Tampilan angka melalui format sel Excel dapat berbeda dari nilai yang tersimpan. Header harus unik dan terisi.

Batas impor per file adalah 8 MiB. Satu tabel dapat memiliki hingga 100.000 baris, 256 kolom, dan 1,5 juta sel. Runtime menyimpan empat dataset dan sepuluh hasil workflow terakhir selama server aktif. Simpan resep dan hasil unduhan untuk penggunaan lintas sesi.

## Pilihan analisis

| Tahap | Metode |
|---|---|
| EDA | Statistik deskriptif, nilai unik dan kosong, 20 kategori teratas, histogram, boxplot, distribusi kumulatif, scatter plot, heatmap Pearson atau Spearman, frekuensi, rata-rata per kategori, tabulasi silang, dan tren terhadap tanggal |
| Seleksi data | Pemilihan kolom, filter bernilai atau kosong, hapus duplikat pada kombinasi fitur dan target, keluarkan baris tanpa fitur lengkap |
| Numerik | Imputasi median, mean, modus, nol atau KNN; clipping IQR dan persentil; log/akar bertanda; standard, min–max, robust dan max-absolute scaling |
| Kategorikal | Imputasi modus atau kategori kosong tersendiri; one-hot, ordinal, atau frequency encoding. Encoding memperlakukan missing yang dipertahankan sebagai kategori tersendiri |
| Tanggal dan teks | Komponen kalender atau hari sejak epoch; jumlah kata dan karakter atau TF-IDF karakter; pertahankan nilai asli untuk ekspor tanpa model |
| Reduksi | PCA dua komponen atau PCA yang mempertahankan 95% varians |
| Klasifikasi | Regresi logistik, decision tree, random forest, extra trees, gradient boosting, KNN, SVC, Gaussian naive Bayes |
| Regresi | Linear, ridge, lasso, decision tree, random forest, extra trees, gradient boosting, KNN, SVR |
| Clustering | K-means, agglomerative, DBSCAN |

Jumlah fitur one-hot dibatasi hingga 48 per kolom dan TF-IDF hingga 64 per kolom. Heatmap korelasi menampilkan hingga 20 kolom numerik, frekuensi hingga 20 kategori, dan tabulasi silang hingga 15 kategori per sumbu. Jumlah tetangga, pohon, kedalaman, penalti dan parameter lain muncul sesuai algoritme.

## Evaluasi dan cara membaca hasil

Target supervised dipisahkan dari fitur. Baris tanpa label dikeluarkan. Holdout menggunakan pembagian 80/20 atau 70/30, sedangkan cross-validation menggunakan 3 atau 5 fold. Klasifikasi menjaga proporsi kelas dan memerlukan 2–50 kelas. Data yang terlalu sedikit untuk metode terpilih memunculkan alasan pada panel validasi. Pembagian memakai seed tetap agar model pembanding memakai baris uji yang sama.

Imputasi, clipping, encoding, TF-IDF, scaling dan PCA dilatih hanya pada subset latihan di tiap split. Preprocessing yang menggunakan metode dan pengaturan sama dipelajari bersama dalam kelompok fitur terkait. Pilihan metode berbeda per kolom dapat memisahkan kelompok KNN. Ekspor holdout menggunakan transformer hasil data latih. Setelah prediksi out-of-fold terkumpul, ekspor cross-validation memakai transformer yang di-fit ulang pada seluruh data terpilih. EDA mendeskripsikan data sumber setelah filter.

- **Klasifikasi** menampilkan akurasi, balanced accuracy, precision/recall/F1 macro dan confusion matrix. Pada target biner, label terakhir menurut urutan kelas model menjadi kelas positif untuk kurva ROC dan ROC-AUC.
- **Regresi** menampilkan MAE, RMSE, R², plot aktual/prediksi, dan residual. R² ditampilkan kosong jika nilai aktual evaluasi konstan.
- **Clustering** menampilkan jumlah cluster, noise, proyeksi cluster, silhouette dan Davies–Bouldin. Dua indeks terakhir memerlukan sedikitnya dua cluster valid. DBSCAN dapat menghasilkan noise saja.
- **Perbandingan model** memakai preprocessing terpilih dan strategi evaluasi yang sama. Pembanding menggunakan parameter default, sedangkan model utama menerima parameter dari formulir. Pertimbangkan ukuran dan representativitas data saat menilai selisih metrik. Pembagian acak mengasumsikan record independen. Prediksi deret waktu dan data kelompok memerlukan rancangan evaluasi khusus.

## Berkas hasil

- **processed.csv** memuat fitur hasil transformasi dan target terpisah bila tugas supervised.
- **row_map.csv** memasangkan nomor record hasil dengan record sumber, dimulai dari satu setelah header.
- **predictions.csv** memuat prediksi holdout/out-of-fold atau label cluster. Nomor record mengacu pada sumber.
- **report.json** memuat statistik, metrik, daftar grafik dan pratinjau. Grafik disimpan sebagai PNG.
- **workflow.json** menyimpan pilihan kolom, koreksi tipe, filter, metode, parameter, grafik, dan evaluasi. Muat resep pada dataset dengan nama kolom dan tipe yang kompatibel.
- **workflow.zip** menghimpun seluruh hasil termasuk file terpisah untuk model pembanding.

## Pengujian

Dari venv aktif jalankan `python -m pytest -q`. Uji browser memerlukan dependensi development, Chrome, dan server Studio aktif. Jalankan `python tests/browser_workflow.py --url http://127.0.0.1:8765` untuk menguji impor, worksheet, aturan encoding, pemodelan, perbandingan, unduh ZIP, dan pemuatan ulang resep. Alur audit lama tetap dapat diuji dengan `python tests/browser_smoke.py`.
