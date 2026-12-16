# MEDISKES

Sistem Farmasi dan Obat Klinik berbasis Python, Tkinter, dan SQLite.

MEDISKES membantu pengelolaan data obat, batch kedaluwarsa, stok, transaksi resep, riwayat mutasi,
laporan, backup database, dan pencetakan struk atau etiket obat. Aplikasi ini dibuat sebagai program
desktop untuk tugas kuliah dan demonstrasi alur kerja farmasi klinik.

## Fitur Utama

- Login pengguna tunggal untuk membuka aplikasi.
- Beranda dengan ringkasan transaksi, obat keluar, pendapatan, dan tindakan yang perlu diperhatikan.
- Ringkasan operasional yang menggabungkan transaksi, stok keluar, pendapatan, dan tindakan prioritas.
- Pengelolaan obat dan batch.
- Restock, koreksi stok, penarikan atau pemusnahan obat, dan penghapusan batch.
- Pencarian obat dan penyaringan berdasarkan golongan.
- Pembuatan resep dengan pemilihan batch otomatis menggunakan metode FEFO.
- Penolakan transaksi untuk stok habis atau seluruh batch kedaluwarsa.
- Transaksi atomik, sehingga kegagalan proses tidak meninggalkan stok atau transaksi setengah selesai.
- Pembatalan transaksi beserta pengembalian stok ke batch asal.
- Riwayat masuk, keluar, koreksi, pemusnahan, dan pengembalian.
- Ekspor laporan bulanan ke Excel.
- Pencetakan struk dan etiket sebagai file TXT dan PDF.
- Backup harian otomatis serta backup dan restore database secara manual.

## Persyaratan

- Python 3.10 atau lebih baru.
- Sistem operasi Windows, macOS, atau Linux.
- Dependensi Python pada `requirements.txt`.

## Instalasi

### Windows

Install dependensi:

```powershell
python -m pip install -r requirements.txt
```

Jalankan aplikasi:

```powershell
python main.py
```

### macOS atau Linux

Install dependensi:

```bash
python3 -m pip install -r requirements.txt
python3 main.py
```

Pada Linux, jika modul Tkinter belum tersedia:

```bash
sudo apt install python3-tk
```

## Akun Awal

| Nama pengguna | Kata sandi | Akses |
|---|---|---|
| `admin` | `admin123` | Seluruh halaman dan fitur |

Catatan: akun dan kata sandi saat ini bersifat bawaan untuk demonstrasi. Sistem hanya menyediakan satu
jenis pengguna dan belum menggunakan database pengguna, hash kata sandi, atau autentikasi jaringan.

## Database dan Data Awal

Database `mediskes.db` dibuat otomatis pada folder aplikasi. Pada database baru tersedia:

- 10 jenis obat contoh.
- 11 batch obat.
- 6 resep contoh untuk mengisi riwayat transaksi dan dashboard Beranda.

Untuk menjalankan aplikasi dengan database kosong:

```powershell
python main.py --kosong
```

Opsi `--kosong` hanya berfungsi sebelum database dibuat atau setelah `mediskes.db` dihapus.

## Struktur Project

| File atau Folder | Kegunaan |
|---|---|
| `main.py` | Jendela utama, login, navigasi, dan halaman aplikasi |
| `database.py` | Skema SQLite, CRUD obat, FEFO, transaksi, mutasi, backup, dan restore |
| `ui_components.py` | Tema, sidebar, tabel, kartu, dialog, dan komponen UI |
| `utils.py` | Validasi, format, status obat, struk, PDF, dan ekspor Excel |
| `test_mediskes.py` | Pengujian logika database, FEFO, pembatalan, backup, dan laporan |
| `requirements.txt` | Daftar pustaka Python |
| `mediskes.db` | Database aplikasi |
| `assets/` | Logo aplikasi |
| `struk/` | Struk dan etiket dalam format TXT atau PDF |
| `backups/` | Backup harian dan backup manual |

## Cara Menggunakan

### Ringkasan Beranda

Beranda menampilkan sapaan berdasarkan waktu, tanggal, ringkasan transaksi hari ini, jumlah obat yang
keluar, pendapatan, transaksi terakhir, dan daftar obat yang perlu diperhatikan.

- Sebelum pukul 11.00: **Selamat pagi**
- Pukul 11.00–14.59: **Selamat siang**
- Pukul 15.00–17.59: **Selamat sore**
- Mulai pukul 18.00: **Selamat malam**

Informasi dan pengelolaan stok dilakukan pada halaman **Data & Batch Obat**.

### Data & Batch Obat

Pengguna dapat menambah obat, mengubah data batch, membuat batch baru, melakukan restock, menarik stok,
atau menghapus data batch. Penghapusan batch hanya menyembunyikan batch dari daftar aktif dan tetap
menyimpan riwayat mutasinya.

### Resep & Kasir

1. Masukkan nama pasien dan nama dokter.
2. Cari obat pada daftar.
3. Masukkan jumlah dan pilih aturan pakai.
4. Tambahkan obat ke keranjang.
5. Periksa total transaksi.
6. Proses transaksi untuk mengurangi stok dengan metode FEFO.
7. Cetak struk atau buka PDF hasil transaksi.

## Metode FEFO

FEFO berarti *First Expired, First Out*. Obat dengan tanggal kedaluwarsa terdekat dipakai lebih dahulu,
walaupun batch tersedia dalam beberapa nomor batch.

Obat dianggap sama jika:

- Nama obat sama.
- Dosis sama.
- Bentuk sediaan sama.
- Satuan sama.

Batch kedaluwarsa tidak boleh dijual. Jika ada satu batch kedaluwarsa dan satu batch layak, transaksi
hanya menggunakan batch yang masih berlaku.

## Aturan Stok dan Kedaluwarsa

- Obat kedaluwarsa pada hari setelah tanggal kedaluwarsa.
- Pada hari tanggal kedaluwarsa, obat masih dianggap berlaku.
- Stok kurang dari 15 unit ditandai sebagai stok menipis.
- Batch dengan sisa kurang dari 60 hari ditandai mendekati kedaluwarsa.
- Restock tidak dapat dilakukan pada batch yang sudah kedaluwarsa.

## Pembatalan Transaksi

Pembatalan transaksi tersedia melalui halaman **Riwayat & Laporan**.

Saat transaksi dibatalkan:

1. Status transaksi berubah menjadi `BATAL`.
2. Waktu dan alasan pembatalan dicatat.
3. Stok dikembalikan ke setiap batch asal.
4. Mutasi bertipe `KEMBALIAN` ditambahkan ke riwayat.
5. Transaksi batal tidak dihitung dalam ringkasan pendapatan dan laporan aktif.

Setiap transaksi hanya dapat dibatalkan satu kali.

## Backup dan Pemulihan

### Backup otomatis

Satu backup harian dibuat otomatis saat aplikasi dibuka. Backup disimpan pada folder `backups/` dengan
nama `mediskes-YYYY-MM-DD.db`.

### Backup manual

Pada halaman **Riwayat & Laporan**, pilih **Backup Database** untuk menyimpan salinan database ke lokasi
yang ditentukan.

### Pemulihan

1. Pilih **Pulihkan Backup**.
2. Pilih file database `.db`.
3. Konfirmasi bahwa data saat ini akan diganti.
4. Aplikasi memeriksa validitas backup sebelum memulihkan data.

Selalu buat backup sebelum pemulihan atau perubahan database penting.

## Struk dan Etiket

Setelah transaksi diproses, aplikasi menyimpan struk dalam format TXT dan PDF. PDF dapat dibuka dengan
aplikasi PDF bawaan untuk dilihat atau dicetak.

Satu etiket dibuat untuk setiap jenis obat dalam transaksi, lengkap dengan nama pasien, nama obat, jumlah,
tanggal kedaluwarsa, dan aturan pakai.

## Ekspor Laporan

Pengguna dapat mengekspor laporan bulanan ke Excel. Laporan berisi empat lembar:

- Stok Terkini.
- Transaksi.
- Item Obat.
- Mutasi Stok.

## Pengujian

Jalankan seluruh pengujian unit:

```powershell
python -m unittest -v
```

Pengujian mencakup:

- Data awal dan pengaturan database.
- Pembagian stok dengan FEFO.
- Penolakan obat kedaluwarsa.
- Pembatalan transaksi atomik.
- Validasi data input.
- Restock dan penghapusan batch.
- Transaksi gagal yang tidak mengubah data.
- Backup dan pemulihan database.
- Ekspor struk, PDF, dan Excel.

Hasil yang diharapkan: seluruh 12 pengujian lulus.

## Keamanan dan Batasan

Aplikasi ini merupakan prototipe desktop untuk satu komputer. Pengguna dapat membatalkan transaksi,
tetapi tidak ada pengaturan pengguna dinamis atau hak akses tingkat database. Data masih perlu dilindungi
dengan sistem akun yang aman sebelum digunakan pada jaringan klinik sesungguhnya.

Batasan lain:

- Belum memiliki sinkronisasi atau server multi-komputer.
- Belum memiliki pengiriman resep elektronik.
- Belum memiliki tanda tangan digital atau audit trail pengguna login.
- Golongan dan harga obat contoh perlu diverifikasi oleh apoteker.

Data klinis nyata sebaiknya dipisahkan dari data contoh dan tidak ditangani hanya oleh aplikasi demo.
