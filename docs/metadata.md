# Ekstraksi metadata

## Fungsi publik

Impor dari src.profiling.metadata.

| Fungsi | Masukan | Hasil |
|---|---|---|
| load_config(path=DEFAULT_CONFIG) | Path YAML, default configs/pipeline_config.yaml relatif terhadap repo | Dictionary pengaturan tervalidasi |
| infer_column(values, settings) | Iterable string mentah satu kolom dan hasil load_config | Dictionary type, semantic, missing, type_counts |
| extract_metadata(path, settings, delimiter=",") | Path CSV UTF-8 (BOM opsional), konfigurasi, satu karakter pemisah | Dictionary row_count dan columns sesuai urutan header |

Parser menghormati kutipan CSV dan newline dalam sel. Nama header dipangkas dan harus unik serta terisi. Baris fisik kosong dilewati. Header saja menghasilkan nol record. CSV tanpa header terisi atau dengan lebar record yang salah ditolak. Parser memperlakukan record pertama sebagai header. Dataset diproses dalam memori.

## Cara membaca hasil

Untuk kolom reading pada contoh healthcare, hasilnya:

```json
{"name":"reading","type":"mixed","semantic":null,"missing":1,"type_counts":{"numeric":5,"string":1}}
```

Sel kosong atau token missing_tokens dihitung setelah spasi tepi dipangkas dan kapitalisasi diabaikan. Nilai tersisa dikelompokkan menjadi numeric, date, atau string. Angka mendukung tanda, titik desimal dan eksponen. Digit bernol awal dipertahankan sebagai string. Parser tanggal mengikuti date_formats dan memeriksa kalender. Default menggunakan ISO dan hari/bulan/tahun.

Jika lebih dari satu kelompok ditemukan, tipe kolom adalah mixed. Jika semua sel hilang, tipenya empty. Untuk string homogen, rasio jumlah nilai unik terhadap jumlah nilai terisi menentukan kategori. Rasio hingga category_ratio menghasilkan categorical, sisanya text.

Untuk kolom string, semantic berisi label pola dominan yang mencapai semantic_ratio. Email dikenali dari struktur alamat, ID dari digit bernol awal, prefiks huruf dengan digit, atau UUID. Nama dikenali dari dua hingga empat kata berawalan kapital. Hasil seri atau bukti di bawah ambang menghasilkan null. Kedua rasio dapat diatur dalam rentang (0, 1].

Label semantik adalah perkiraan. Misalnya, nama lokasi dua kata bisa menyerupai nama orang, sedangkan ID numerik tanpa prefiks atau nol awal bisa menyerupai jumlah. Penghitungan memakai seluruh nilai terisi termasuk pengulangan. Laporan menyimpan hitungan tanpa menyalin nilai mentah.

## Review sprint 2

Kasus penerimaan meliputi ketiga dataset asli dan salinan dengan semua header diganti, input kosong, tanggal kabisat, nilai campuran, konfigurasi khusus, CSV rusak, dan pelestarian laporan lama jika proses gagal. Jalankan python -m pytest -q dari akar repo untuk mengulang pemeriksaan.
