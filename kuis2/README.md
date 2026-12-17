# Gramedia - Toko Buku Online

Aplikasi desktop toko buku dan produk Gramedia sederhana, dibuat dengan Python, CustomTkinter, dan SQLite. Aplikasi menyediakan katalog produk, keranjang belanja, checkout, serta akun pengguna.
<img width="1920" height="1020" alt="Screenshot 2026-12-16 235820" src="https://github.com/user-attachments/assets/f3290a29-70b3-40df-b8a0-2fe114911ffd" />

## Fitur

- Melihat katalog dan gambar produk.
- Mencari produk berdasarkan nama atau merek, serta memfilter berdasarkan kategori.
- Melihat detail produk dan menambahkan produk ke keranjang.
- Mengubah isi keranjang dan checkout dengan pilihan kurir serta metode pembayaran.
- Memperbarui stok dan menyimpan pesanan ke database secara transaksional.
- Mendaftar, masuk, dan melihat riwayat pesanan setelah masuk.

> Aplikasi ini merupakan simulasi toko. Pilihan pembayaran hanya dicatat pada pesanan; tidak ada pemrosesan pembayaran sungguhan.

## Persyaratan

- Windows dengan Python 3.10 atau lebih baru.
- Tkinter (umumnya disertakan pada instalasi Python Windows).
- Paket Python yang tercantum di `requirements.txt`.

## Instalasi dan menjalankan

Buka PowerShell di folder proyek, lalu jalankan:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Jika perintah `py` tidak tersedia, buat virtual environment dengan `python -m venv .venv`.

## Database dan aset

- `gramedia.db` menyimpan data produk, stok, akun, dan pesanan.
- Saat aplikasi dijalankan, tabel yang diperlukan dibuat otomatis. Data produk contoh akan dimasukkan jika tabel produk masih kosong.
- Gambar produk dan logo berada di folder `assets`.
- `main.py` adalah titik masuk aplikasi; `database.py` mengelola database SQLite.

## Penggunaan

1. Jalankan aplikasi dan telusuri atau cari produk.
2. Pilih **Detail** untuk melihat informasi produk, atau tambahkan langsung ke keranjang.
3. Buka keranjang, sesuaikan jumlah produk, lalu pilih **Lanjut Checkout**.
4. Isi informasi penerima, pilih pengiriman dan metode pembayaran, lalu tekan **Bayar Sekarang** untuk menyimpan pesanan.
5. Checkout dan riwayat pesanan memerlukan akun. Jika belum masuk, aplikasi membuka modal Masuk/Daftar (termasuk tombol **Masuk Cepat (Demo User)**) lalu melanjutkan otomatis.
