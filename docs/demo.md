# Demo Forma Data Studio

## 1. Dari file mentah ke hasil

Jalankan Studio, buka menu Data Quality, lalu klik **Logistik**. Dataset sintetis berisi 14 record dengan kode pengiriman, jarak, waktu, hub, dan tanggal. Tab Ringkasan menunjukkan perubahan dari 14 menjadi 13 baris dan dari satu sel kosong menjadi nol. Tab Data bersih menampilkan contoh record dan menyediakan unduhan CSV.

## 2. Telusuri perubahan

Unduh ZIP dan buka cleaning_log.json. Sumber record 13 menduplikasi record 5. Pipeline mengisi distance dengan median dan menyeragamkan kapitalisasi hub pada satu record. Skor kualitas naik dari 91,53 ke 100. Skor ini mengukur kelengkapan dan keunikan. Buka tab Validasi untuk melihat masalah nilai yang masih tersisa pada dataset lengkap tersebut.

## 3. Jelaskan data ekstrem

Record hasil 12 memuat jarak 900 dan waktu 800. Keduanya melewati rentang IQR. Laporan validasi menunjukkan model yang menandai record itu, sementara grafik boxplot memperlihatkan posisinya terhadap sebaran lain. Konfirmasikan satuan atau bukti pengiriman sebelum mengubah nilai. Skor kesehatan dataset setelah validasi adalah 84,62.

## 4. Periksa adaptivitas

Gunakan perintah python -m evaluation.run untuk menghasilkan tabel berikut kembali. Sel kosong pada email, teks bebas, atau kolom bertipe campuran tetap dilaporkan apabila imputasi otomatis dapat mengubah makna data.

| Domain | Baris awal → hasil | Skor kualitas awal → hasil | Temuan aturan |
|---|---:|---:|---:|
| Keuangan | 6 → 6 | 93,33 → 96,67 | 2 |
| Retail | 5 → 5 | 96,00 → 96,00 | 1 |
| Kesehatan | 7 → 7 | 96,43 → 96,43 | 2 |
| Logistik | 14 → 13 | 91,53 → 100,00 | 2 |
| Pendidikan | 6 → 5 | 79,86 → 95,00 | 1 |

## 5. Baca evaluasi model

Benchmark anomali sintetis menggunakan seed 42, 160 record normal dan delapan anomali dengan pergeseran distribusi. Model ditaksir pada batch yang sedang diperiksa, sesuai pemakaian unsupervised. Aturan satu atau lebih suara menghasilkan delapan true positive, sembilan false positive, 151 true negative dan nol false negative. Precision 0,471, recall 1,000, F1 0,640 dan ROC-AUC skor kontinu 0,767. Sembilan alarm pada data normal menunjukkan alasan peninjauan manusia penting.

Classifier nama kolom diuji pada 15 header contoh berlabel di tujuh kelas, termasuk unknown. Macro precision, recall dan F1 masing-masing 1,000 pada fixture tersebut. Contoh header dekat dengan kosakata referensi. Ukur kembali pada header organisasi sendiri untuk menilai generalisasi. Confusion matrix lengkap tersimpan di metrics.json. Grafik ROC tersimpan di roc.png dalam folder evaluasi.

## 6. Simpan bukti

Unduh laporan ZIP, tunjukkan profiling.png dan bandingkan cleaned_data.csv dengan CSV contoh. Gunakan summary.json untuk penjelasan nonteknis. Untuk menjalankan demo yang sama di terminal gunakan perintah CLI Logistik pada README. Untuk mengulang demo browser otomatis gunakan tests/browser_smoke.py. Screenshot desktop dan seluler disimpan di outputs/demo.
