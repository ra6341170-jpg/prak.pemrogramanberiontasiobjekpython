# Mediskes - Sistem Farmasi & Obat Klinik
<img width="1920" height="1020" alt="Screenshot 2026-12-15 170028" src="https://github.com/user-attachments/assets/80f3c9df-5a6f-4e0c-9a3c-52a0024eb749" />

## Menjalankan
Butuh Python 3.10 atau lebih baru.

- **Windows:** klik dua kali `run.bat` (pustaka dipasang otomatis saat pertama kali, perlu internet).
- **macOS / Linux:**
  ```
  python3 -m pip install -r requirements.txt
  python3 main.py
  ```
  Di Linux, bila muncul error `tkinter`, pasang paket `python3-tk`.

## Role dan login awal

- **Admin** — akses penuh ke seluruh halaman dan fitur. Login: `admin` / `admin123`.
- **Petugas Kasir** — akses ke Beranda dan Resep & Kasir; tidak dapat membuka Dashboard,
  mengelola inventaris, atau melihat Riwayat. Login: `petugas` / `petugas123`.

Akun bersifat tetap dan ditampilkan pada halaman login; belum ada fitur untuk mengubah kata sandi
atau mengelola pengguna.

Database `mediskes.db` dibuat otomatis di folder aplikasi, berisi **data contoh** (10 obat, 11 batch,
6 resep fiktif). Untuk memulai dengan database kosong, **sebelum** database pernah dibuat (atau setelah
menghapus `mediskes.db`) jalankan `python main.py --kosong`.

## Struktur
| File | Isi |
|---|---|
| `main.py` | Jendela utama dan 5 halaman (Beranda, Dashboard, Data & Batch, Resep & Kasir, Riwayat) |
| `database.py` | SQLite, CRUD, FEFO, transaksi, `seed_dummy_data()` |
| `ui_components.py` | Tema, sidebar, kartu, tabel, dialog |
| `utils.py` | Format, status, struk/etiket, ekspor Excel |
| `test_mediskes.py` | Uji logika: `python -m unittest -v` |

Folder `struk/` (hasil cetak) dan `error.log` muncul saat diperlukan.

## Aturan yang dipakai
- **Obat yang sama** = nama, dosis, bentuk sediaan, dan satuan sama. FEFO berlaku di antara batch-batch ini.
- **Kedaluwarsa** = tanggal expired sudah lewat. Pada hari-H obat masih dianggap berlaku.
- **Warna baris** dinilai per batch. **Stok menipis di dashboard** dihitung per obat (total batch yang
  masih berlaku), sehingga batch lama yang hampir habis tidak memicu restock bila batch lain masih banyak.
- **Hapus** hanya menyembunyikan batch; riwayatnya tetap tersimpan.

## Batasan
Satu komputer, akun role tetap (bukan sistem autentikasi aman untuk jaringan), tanpa pembatalan
transaksi atau backup otomatis. Salin `mediskes.db` secara berkala. Golongan dan harga pada data
contoh perlu diverifikasi apoteker sebelum dipakai.
