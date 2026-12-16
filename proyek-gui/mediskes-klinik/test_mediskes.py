"""Uji logika inti (tanpa GUI). Jalankan: python -m unittest -v"""

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from openpyxl import load_workbook

from database import Database
from utils import MediskesError, ekspor_excel, simpan_struk_pdf, teks_struk


class TesMediskes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.tmp.name) / "uji.db")
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.db.close)

    def produk(self, nama):
        return next(p for p in self.db.daftar_produk() if p["nama_obat"] == nama)

    def stok(self, batch):
        return next(o["stok"] for o in self.db.daftar_obat() if o["nomor_batch"] == batch)

    def resep(self, nama, jumlah, **kw):
        keranjang = [{"kunci": self.produk(nama)["kunci"], "jumlah": jumlah, "signa": "3 x 1"}]
        return self.db.proses_resep(kw.get("pasien", "Ani"), "dr. Sari", keranjang)

    def test_data_awal(self):
        self.assertEqual(self.db.ringkasan()["jenis"], 10)
        self.assertEqual(len(self.db.top_keluar()), 5)

    def test_ringkasan_beranda(self):
        sebelum = self.db.ringkasan_hari()
        trx, _ = self.resep("CTM", 2)
        sesudah = self.db.ringkasan_hari()
        self.assertEqual(sesudah["transaksi"], sebelum["transaksi"] + 1)
        self.assertEqual(sesudah["unit"], sebelum["unit"] + 2)
        self.assertEqual(sesudah["pendapatan"], sebelum["pendapatan"] + trx["total"])
        self.assertEqual(self.db.transaksi_terakhir(1)[0]["no_transaksi"], trx["no_transaksi"])

    def test_data_awal_tidak_diulang(self):
        jumlah = len(self.db.daftar_obat())
        ulang = Database(Path(self.tmp.name) / "uji.db")
        self.assertEqual(len(ulang.daftar_obat()), jumlah)
        ulang.close()

    def test_fefo_membagi_ke_batch_terdekat(self):
        awal = self.stok("PCT2401")
        _, item = self.resep("Paracetamol", awal + 5)
        self.assertEqual([(i["nomor_batch"], i["jumlah"]) for i in item], [("PCT2401", awal), ("PCT2502", 5)])
        self.assertEqual((self.stok("PCT2401"), self.stok("PCT2502")), (0, 95))

    def test_kedaluwarsa_ditolak(self):
        with self.assertRaisesRegex(MediskesError, "KEDALUWARSA"):
            self.resep("Gentamicin Salep", 1)
        self.assertEqual(self.stok("GTM2206"), 7)

    def test_batch_kedaluwarsa_dilewati(self):
        o = next(o for o in self.db.daftar_obat() if o["nomor_batch"] == "GTM2206")
        o.update(nomor_batch="GTM-BARU", tanggal_expired=(date.today() + timedelta(90)).isoformat())
        self.db.simpan_obat(o)
        _, item = self.resep("Gentamicin Salep", 2)
        self.assertEqual(item[0]["nomor_batch"], "GTM-BARU")

    def test_gagal_berarti_tidak_ada_perubahan(self):
        sebelum = (self.db.daftar_obat(), self.db.daftar_mutasi())
        keranjang = [{"kunci": self.produk("Paracetamol")["kunci"], "jumlah": 5, "signa": "3 x 1"},
                     {"kunci": self.produk("CTM")["kunci"], "jumlah": 999, "signa": "3 x 1"}]
        with self.assertRaisesRegex(MediskesError, "tidak cukup"):
            self.db.proses_resep("Ani", "dr. Sari", keranjang)
        self.assertEqual((self.db.daftar_obat(), self.db.daftar_mutasi()), sebelum)

    def test_validasi_input(self):
        dasar = self.db.daftar_obat()[0]
        for salah in ({"tanggal_expired": "2027-02-30"}, {"tanggal_expired": "31/12/2027"},
                      {"stok": "-1"}, {"stok": "1,5"}, {"harga_jual": "abc"}, {"nama_obat": "  "}):
            with self.subTest(salah=salah), self.assertRaises(MediskesError):
                self.db.simpan_obat({**dasar, "nomor_batch": "X1", **salah})
        with self.assertRaisesRegex(MediskesError, "sudah terdaftar"):
            self.db.simpan_obat(dasar)

    def test_restock_hapus_dan_riwayat(self):
        o = next(o for o in self.db.daftar_obat() if o["nomor_batch"] == "CTM2403")
        self.db.restock(o["id_obat"], "11")
        self.assertEqual(self.stok("CTM2403"), 20)
        self.db.hapus_obat(o["id_obat"])
        self.assertTrue(any(m["nomor_batch"] == "CTM2403" for m in self.db.daftar_mutasi("MASUK")))
        self.db.simpan_obat(o)  # batch yang sudah dihapus boleh didaftarkan lagi

    def test_batalkan_transaksi_mengembalikan_stok(self):
        trx, _ = self.resep("Paracetamol", 25)
        total_sebelum = sum(o["stok"] for o in self.db.daftar_obat()
                            if o["nama_obat"] == "Paracetamol")
        hasil = self.db.batalkan_transaksi(trx["no_transaksi"], "Salah memasukkan resep")
        self.assertEqual(hasil["status"], "BATAL")
        total_sesudah = sum(o["stok"] for o in self.db.daftar_obat()
                            if o["nama_obat"] == "Paracetamol")
        self.assertEqual(total_sesudah, total_sebelum + 25)
        self.assertTrue(any(m["jenis"] == "KEMBALIAN"
                           and m["no_transaksi"] == trx["no_transaksi"]
                           for m in self.db.daftar_mutasi()))
        with self.assertRaisesRegex(MediskesError, "sudah dibatalkan"):
            self.db.batalkan_transaksi(trx["no_transaksi"], "Coba lagi")

    def test_backup_dan_restore_database(self):
        trx, _ = self.resep("CTM", 2)
        file = Path(self.tmp.name) / "backup.db"
        self.db.buat_backup(file)
        self.assertTrue(file.is_file())
        self.db.hapus_obat(next(o["id_obat"] for o in self.db.daftar_obat()
                                if o["nomor_batch"] == "CTM2403"))
        self.db.pulihkan_backup(file)
        self.assertTrue(any(o["nomor_batch"] == "CTM2403"
                            and o["aktif"] == 1 for o in self.db.daftar_obat()))
        self.assertEqual(self.db.ambil_transaksi(trx["no_transaksi"])[0]["no_transaksi"],
                         trx["no_transaksi"])

    def test_struk_dan_excel(self):
        trx, item = self.resep("Paracetamol", 25, pasien="=1+1")
        struk = teks_struk(trx, item)
        self.assertIn(trx["no_transaksi"], struk)
        self.assertEqual(struk.count("ETIKET PUTIH"), 1)  # dua batch, satu etiket
        self.assertTrue(all(len(b) <= 42 for b in struk.splitlines()))
        pdf = simpan_struk_pdf(trx, item)
        self.assertTrue(pdf.exists())
        self.assertGreater(pdf.stat().st_size, 100)
        file = Path(self.tmp.name) / "laporan.xlsx"
        ekspor_excel(self.db, str(file), trx["waktu"][:7])
        wb = load_workbook(file)
        self.assertEqual(len(wb.sheetnames), 4)
        pasien = [r[2] for r in wb.worksheets[1].iter_rows(min_row=2) if r[2].value == "=1+1"]
        self.assertEqual(pasien[0].data_type, "s")


if __name__ == "__main__":
    unittest.main()
