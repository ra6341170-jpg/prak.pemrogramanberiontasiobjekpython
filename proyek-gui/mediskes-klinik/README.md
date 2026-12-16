# MEDISKES

Sistem Farmasi dan Obat Klinik berbasis Python, Tkinter, dan SQLite.
<img width="1920" height="1020" alt="image" src="https://github.com/user-attachments/assets/3cce0a33-91ad-4510-91cc-717140e9e8ef" />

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
<img width="1920" height="1020" alt="Screenshot 2026-12-16 104156" src="https://github.com/user-attachments/assets/67017e03-bba9-4e47-98a2-bcf51821423b" />

### Data & Batch Obat

Pengguna dapat menambah obat, mengubah data batch, membuat batch baru, melakukan restock, menarik stok,
atau menghapus data batch. Penghapusan batch hanya menyembunyikan batch dari daftar aktif dan tetap
menyimpan riwayat mutasinya.
<img width="1920" height="1020" alt="Screenshot 2026-12-16 104204" src="https://github.com/user-attachments/assets/319ea17a-e59a-45d8-8e65-143dc5c99903" />


### Resep & Kasir

1. Masukkan nama pasien dan nama dokter.
2. Cari obat pada daftar.
3. Masukkan jumlah dan pilih aturan pakai.
4. Tambahkan obat ke keranjang.
5. Periksa total transaksi.
6. Proses transaksi untuk mengurangi stok dengan metode FEFO.
7. Cetak struk atau buka PDF hasil transaksi.
<img width="1920" height="1020" alt="Screenshot 2026-12-16 104212" src="https://github.com/user-attachments/assets/6e94e8e5-240c-417c-a633-44418290a5e2" />

## Aturan Stok dan Kedaluwarsa

- Obat kedaluwarsa pada hari setelah tanggal kedaluwarsa.
- Pada hari tanggal kedaluwarsa, obat masih dianggap berlaku.
- Stok kurang dari 15 unit ditandai sebagai stok menipis.
- Batch dengan sisa kurang dari 60 hari ditandai mendekati kedaluwarsa.
- Restock tidak dapat dilakukan pada batch yang sudah kedaluwarsa.

## Riwayat & Laporan

- **Filter & Pencarian Data:**
  - Filter log mutasi berdasarkan periode **Bulan**.
  - Kolom pencarian cepat berdasarkan nama obat, kode batch, nama pasien, atau nomor transaksi.
  - Filter kategori jenis mutasi: `Semua`, `Masuk`, `Keluar`, `Koreksi`, `Pemusnahan`, dan `Pengembalian`.
- **Tabel Log Mutasi Obat:** Menampilkan detail lengkap setiap pergerakan stok yang mencakup `Waktu`, `Jenis`, `Obat`, `Batch`, `Jumlah`, `Sisa`, `Keterangan`, dan `No. Transaksi`.
- **Ringkasan Bulanan:** Menampilkan total jumlah transaksi dan total pendapatan bersih untuk periode bulan yang dipilih pada bagian kanan bawah.
- **Aksi Transaksi & Database:**
  - **Cetak Ulang Struk:** Membuka kembali atau mencetak ulang struk transaksi yang dipilih.
  - **Batalkan Transaksi:** Membatalkan transaksi yang sudah diproses dan mengembalikan stok ke batch asal.
  - **Backup Database:** Menyimpan salinan manual database aplikasi.
  - **Pulihkan Backup:** Mengembalikan data aplikasi dari file backup `.db`.
  - **Export Laporan ke Excel (.xlsx):** Mengunduh rekapitulasi laporan bulanan dalam format Excel.
<img width="1920" height="1020" alt="Screenshot 2026-12-16 104219" src="https://github.com/user-attachments/assets/6f34a942-2db9-48ca-a3db-66714f4e05c3" />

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
