# Fondasi dan review minggu 1

Project Description — engine batch untuk menyelidiki kualitas data tabular lintas domain, kemudian membersihkan dan memvalidasinya. Sasaran sprint kedua adalah mengetahui apa isi setiap kolom sebelum memilih transformasi.

## Eksplorasi awal

Ketiga CSV dalam data/test_datasets disusun khusus sebagai data sintetis untuk pengujian. Ukuran di bawah mengecualikan header.

| Dataset | Baris × kolom | Struktur dan temuan |
|---|---|---|
| Finance | 6 × 5 | Ledger berisi kode empat digit bernol awal, posted tanggal ISO, amount angka desimal bertanda atau eksponen, channel dua kategori, memo teks bebas. Satu amount dan satu memo kosong. |
| Retail | 5 × 5 | Order berupa kode berawalan tetap, buyer menyerupai nama, contact menyerupai email, units hitungan, stage dua kategori. Satu contact kosong. |
| Healthcare | 7 × 4 | Visit kode kunjungan, observed tanggal hari/bulan/tahun, reading campuran angka dan status pending, unit dua kategori. Satu reading kosong. |

## Kontrak modul

| Tahap | Masukan | Keluaran |
|---|---|---|
| Ekstraksi metadata (minggu 2) | CSV UTF-8 berheader dan konfigurasi profiling | Jumlah baris, daftar kolom berurutan beserta tipe fisik dan label semantik |
| Profiling lengkap (minggu 3–4) | Dataset mentah dan metadata | profiling_report.json dan visualisasi |
| Cleaning (bulan 2) | Dataset mentah, profil dan konfigurasi | cleaned_data.csv dan cleaning_log.json |
| Validation (bulan 3) | Dataset hasil cleaning dan aturan | validation_report.json |
| Orchestrator (bulan 4) | Lokasi input, output dan konfigurasi | Menjalankan tahap berurutan dan menghimpun keluaran |
| Interpreter opsional | Laporan JSON dari tahap terkait | Ringkasan untuk pembaca nonteknis |

## Backlog minggu 2

1. Bedakan angka, tanggal, kategori, dan teks berdasarkan nilai.
2. Tambahkan heuristik email, nama dan ID yang tetap bekerja setelah header diganti.
3. Laporkan percampuran tipe serta nilai kosong.
4. Uji ketiga domain dan input rusak, lalu dokumentasikan cara menjalankan dan batas inferensinya.
