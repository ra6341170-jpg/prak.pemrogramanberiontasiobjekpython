"""Mediskes - Sistem Farmasi & Obat Klinik. Jalankan: python main.py"""

import sys
from datetime import date, datetime
from tkinter import filedialog, messagebox

try:
    import customtkinter as ctk
    import matplotlib
    import openpyxl  # noqa: F401  (dipakai saat ekspor)
    import pandas  # noqa: F401
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator
    from PIL import Image, ImageTk
except ImportError as e:
    sys.exit(f"Pustaka belum terpasang: {e.name}\nJalankan: python -m pip install -r requirements.txt")

import ui_components as ui
from database import Database
from utils import (BENTUK, GOLONGAN, LOGO_PATH, SATUAN, MediskesError, buka_file, ekspor_excel,
                   kode_bulan, nama_bulan, parse_angka, rupiah, simpan_struk, sisa_hari, status_obat,
                   tanggal_panjang, tanggal_pendek)

SIGNA_UMUM = ["3 x 1 Tablet Sesudah Makan", "2 x 1 Tablet Sesudah Makan", "1 x 1 Tablet Malam Hari",
              "3 x 1 Tablet Sebelum Makan", "3 x 1 Kapsul Sesudah Makan, habiskan",
              "3 x 1 Sendok Takar (5 mL) Sesudah Makan", "Oleskan 2 x sehari pada bagian yang sakit",
              "Untuk disuntikkan oleh tenaga kesehatan"]


class Halaman(ctk.CTkFrame):
    judul = subjudul = ""

    def __init__(self, master, app):
        super().__init__(master, fg_color=ui.SLATE, corner_radius=0)
        self.app, self.db = app, app.db
        self.grid_columnconfigure(0, weight=1)
        bilah = ctk.CTkFrame(self, fg_color=ui.PUTIH, corner_radius=0)
        bilah.grid(row=0, column=0, sticky="ew", pady=(0, 18))
        self.kepala = ctk.CTkFrame(bilah, fg_color="transparent")
        self.kepala.pack(fill="x", padx=28, pady=16)
        ctk.CTkFrame(bilah, height=1, corner_radius=0, fg_color=ui.GARIS).pack(fill="x")
        teks = ctk.CTkFrame(self.kepala, fg_color="transparent")
        teks.pack(side="left")
        self.lbl_judul = ui.label(teks, self.judul, 23, ui.TEKS, True, judul=True, height=32)
        self.lbl_judul.pack(anchor="w")
        self.lbl_sub = ui.label(teks, self.subjudul, 13, ui.REDUP, height=20)
        self.lbl_sub.pack(anchor="w")

    def refresh(self):
        pass


# ================================================================ 0. Beranda
class Beranda(Halaman):
    judul, subjudul = "Beranda", " "

    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_rowconfigure(2, weight=1)
        if app.role == "admin":
            ui.tombol(self.kepala, "Transaksi Resep Baru", lambda: app.buka("kasir"), width=170).pack(side="right")
            ui.tombol(self.kepala, "Tambah Obat", self.tambah_obat, "garis", width=120).pack(side="right", padx=10)

        if app.role == "petugas":
            self.grid_rowconfigure(1, weight=1)
            kartu = ui.Kartu(self)
            kartu.grid(row=1, column=0, sticky="new", padx=24, pady=(0, 12))
            ui.label(kartu, "AKSES PETUGAS KASIR", 11, ui.TEAL, True).pack(
                anchor="w", padx=22, pady=(20, 6))
            ui.label(kartu, "Siap melayani resep?", 22, ui.TEKS, True, judul=True).pack(
                anchor="w", padx=22)
            ui.label(kartu, "Mulai transaksi baru untuk mencari obat dan memproses resep.",
                     13, ui.REDUP).pack(anchor="w", padx=22, pady=(6, 18))
            ui.tombol(kartu, "Buka Resep & Kasir", lambda: app.buka("kasir"), width=190).pack(
                anchor="w", padx=22, pady=(0, 20))
            return

        deret = ctk.CTkFrame(self, fg_color="transparent")
        deret.grid(row=1, column=0, sticky="ew", padx=24)
        self.kpi = ui.deret_kpi(deret, [
            ("transaksi", "Transaksi hari ini", "resep diproses", None),
            ("unit", "Obat keluar hari ini", "total unit", None),
            ("pendapatan", "Pendapatan hari ini", "dari penebusan resep", None),
            ("tindakan", "Perlu tindakan", "restock atau kedaluwarsa", "#B45309")])

        isi = ctk.CTkFrame(self, fg_color="transparent")
        isi.grid(row=2, column=0, sticky="nsew", padx=24, pady=(16, 20))
        isi.grid_rowconfigure(1, weight=1)
        isi.grid_columnconfigure(0, weight=11, uniform="beranda")
        isi.grid_columnconfigure(1, weight=9, uniform="beranda")

        def judul_bagian(kolom, teks, aksi, tujuan):
            baris = ctk.CTkFrame(isi, fg_color="transparent")
            baris.grid(row=0, column=kolom, sticky="ew", padx=(0 if kolom == 0 else 14, 0), pady=(0, 6))
            ui.label(baris, teks, 16, ui.TEKS, True, judul=True).pack(side="left")
            ctk.CTkButton(baris, text=aksi, command=lambda: app.buka(tujuan), fg_color="transparent",
                          hover_color="#EAF1F8", text_color=ui.BIRU, font=ui.font(12), width=10,
                          height=26).pack(side="right")

        judul_bagian(0, "Transaksi terakhir", "Lihat riwayat", "riwayat")
        judul_bagian(1, "Perlu perhatian", "Buka dashboard", "dashboard")
        self.trx = ui.Tabel(isi, [("Waktu", 100, "w", False), ("Pasien", 150, "w", True),
                                  ("Total", 90, "e", False)], tinggi=6, on_ganda=self.struk)
        self.trx.grid(row=1, column=0, sticky="nsew")
        self.perhatian = ui.Tabel(isi, [("Obat", 170, "w", True), ("Keterangan", 110, "w", False)], tinggi=6)
        self.perhatian.grid(row=1, column=1, sticky="nsew", padx=(14, 0))

    def refresh(self):
        jam = datetime.now().hour
        waktu = "pagi" if jam < 11 else "siang" if jam < 15 else "sore" if jam < 18 else "malam"
        self.lbl_judul.configure(text=f"Selamat {waktu}")
        self.lbl_sub.configure(text=tanggal_panjang(date.today()))
        if self.app.role == "petugas":
            return
        hari, prioritas = self.db.ringkasan_hari(), self.db.prioritas()
        self.kpi["transaksi"].isi(hari["transaksi"])
        self.kpi["unit"].isi(hari["unit"])
        self.kpi["pendapatan"].isi(rupiah(hari["pendapatan"]))
        self.kpi["tindakan"].isi(len(prioritas))
        self.trx.isi([(t["no_transaksi"], (
            t["waktu"][11:16] if t["waktu"][:10] == date.today().isoformat() else tanggal_pendek(t["waktu"]),
            t["nama_pasien"], rupiah(t["total"])), "aman")
            for t in self.db.transaksi_terakhir(20)], "Belum ada transaksi.")
        self.perhatian.isi([(i, (p["obat"], p["detail"]), p["level"]) for i, p in enumerate(prioritas)],
                           "Tidak ada yang mendesak.")

    @ui.aman
    def struk(self):
        self.app.tampilkan_struk(self.trx.terpilih())

    def tambah_obat(self):
        self.app.buka("inventaris")
        self.app.halaman["inventaris"].tambah()


# ================================================================ 1. Dashboard
class Dashboard(Halaman):
    judul, subjudul = "Dashboard", "Ringkasan stok dan tindakan yang perlu diprioritaskan"

    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_rowconfigure(3, weight=1)
        deret = ctk.CTkFrame(self, fg_color="transparent")
        deret.grid(row=1, column=0, sticky="ew", padx=24)
        self.kpi = ui.deret_kpi(deret, [
            ("jenis", "Total jenis obat", "nama dan dosis berbeda", None),
            ("stok", "Total stok unit", "seluruh batch di rak", None),
            ("menipis", "Stok menipis", "obat di bawah 15 unit", "#B45309"),
            ("expired", "Mendekati kedaluwarsa", "batch < 60 hari atau lewat", "#B91C1C")])

        kartu = ui.Kartu(self)
        kartu.grid(row=2, column=0, sticky="ew", padx=24, pady=14)
        ui.label(kartu, "5 obat dengan pengeluaran terbanyak", 16, ui.TEKS, True, judul=True).pack(
            anchor="w", padx=20, pady=(16, 0))
        self.dpi = 100 * ui.skala(self)
        self.figur = Figure(figsize=(6, 1.75), dpi=self.dpi, facecolor=ui.PUTIH)
        self.kanvas = FigureCanvasTkAgg(self.figur, master=kartu)
        widget = self.kanvas.get_tk_widget()
        widget.configure(height=round(1.75 * self.dpi), highlightthickness=0, background=ui.PUTIH)
        widget.pack(fill="x", padx=12, pady=(2, 10))

        bawah = ctk.CTkFrame(self, fg_color="transparent")
        bawah.grid(row=3, column=0, sticky="nsew", padx=24, pady=(0, 20))
        bawah.grid_rowconfigure(1, weight=1)
        bawah.grid_columnconfigure(0, weight=1)
        ui.label(bawah, "Prioritas tindakan", 16, ui.TEKS, True, judul=True).grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        self.tabel = ui.Tabel(bawah, [("Tindakan", 190, "w", False), ("Obat", 260, "w", True),
                                      ("Batch", 120, "w", False), ("Keterangan", 170, "w", False)], tinggi=4)
        self.tabel.grid(row=1, column=0, sticky="nsew")

    def refresh(self):
        for kunci, nilai in self.db.ringkasan().items():
            self.kpi[kunci].isi(nilai)
        self._grafik(self.db.top_keluar(5))
        self.tabel.isi([(i, (p["tindakan"], p["obat"], p["batch"], p["detail"]), p["level"])
                        for i, p in enumerate(self.db.prioritas())],
                       "Semua aman. Tidak ada tindakan mendesak.")

    def _grafik(self, data):
        self.figur.clear()
        ax = self.figur.add_subplot()
        ax.set_facecolor(ui.PUTIH)
        for sisi in ax.spines.values():
            sisi.set_visible(False)
        ax.set_xticks([])
        ax.tick_params(length=0, labelsize=9, labelcolor=ui.TEKS)
        if data:
            nama = [n if len(n) <= 30 else n[:29] + "…" for n, _ in data]
            nilai = [v for _, v in data]
            posisi = range(len(data))
            batang = ax.barh(posisi, nilai, color=ui.TEAL, height=0.6)
            ax.set_yticks(posisi, nama, family=ui.KELUARGA)
            ax.invert_yaxis()
            ax.bar_label(batang, labels=[f"{v} unit" for v in nilai], padding=6, fontsize=9, color=ui.REDUP, family=ui.KELUARGA)
            ax.set_xlim(0, max(nilai) * 1.12)
        else:
            ax.set_yticks([])
            ax.text(0.5, 0.5, "Belum ada pengeluaran obat.", ha="center", va="center",
                    color=ui.REDUP, transform=ax.transAxes)
        self.figur.subplots_adjust(left=0.22, right=0.97, top=0.97, bottom=0.03)
        self.kanvas.draw_idle()


# ================================================================ 2. Inventaris
class Inventaris(Halaman):
    judul, subjudul = "Data & Batch Obat", "Satu baris mewakili satu batch"

    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_rowconfigure(2, weight=1)
        ui.tombol(self.kepala, "Tambah Obat", self.tambah, width=150).pack(side="right")

        filter_ = ctk.CTkFrame(self, fg_color="transparent")
        filter_.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 12))
        self.cari = ui.isian(filter_, "Cari nama, kode, atau batch…", width=270)
        self.cari.pack(side="left")
        for peristiwa in ("<KeyRelease>", "<<Paste>>", "<<Cut>>"):
            self.cari.bind(peristiwa, lambda _e: self.after(10, self.refresh))
        self.golongan = ctk.CTkSegmentedButton(
            filter_, values=["Semua"] + GOLONGAN, command=lambda _v: self.refresh(), height=38,
            font=ui.font(12, True), fg_color="#EDF2F8", selected_color="#DCEBFA",
            selected_hover_color="#D1E3F5", unselected_color="#EDF2F8",
            unselected_hover_color="#E3EBF4", text_color=ui.BIRU_TUA, corner_radius=9)
        self.golongan.set("Semua")
        self.golongan.pack(side="right")

        self.tabel = ui.Tabel(self, [
            ("Kode", 68, "w", False), ("Nama Obat", 150, "w", True), ("Status", 98, "w", False),
            ("Stok", 70, "e", False), ("Expired", 86, "center", False), ("Batch", 76, "w", False),
            ("Dosis", 66, "w", False), ("Sediaan", 62, "w", False), ("Golongan", 116, "w", False),
            ("Harga Beli", 80, "e", False), ("Harga Jual", 80, "e", False)],
            tinggi=10, on_ganda=self.ubah, gulir_x=True)
        self.tabel.grid(row=2, column=0, sticky="nsew", padx=24)

        aksi = ctk.CTkFrame(self, fg_color="transparent")
        aksi.grid(row=3, column=0, sticky="ew", padx=24, pady=(12, 20))
        for teks, cmd in (("Ubah", self.ubah), ("Batch Baru", self.batch_baru), ("Restock", self.restock)):
            ui.tombol(aksi, teks, cmd, "garis", width=110).pack(side="left", padx=(0, 8))
        ui.tombol(aksi, "Hapus", self.hapus, "bahaya", width=90).pack(side="right")
        ui.tombol(aksi, "Tarik / Musnahkan", self.musnahkan, "bahaya", width=150).pack(side="right", padx=8)

    def refresh(self):
        gol = self.golongan.get()
        rows = self.db.daftar_obat(self.cari.get(), None if gol == "Semua" else gol)
        baris = []
        for o in rows:
            status, level = status_obat(o["stok"], o["tanggal_expired"])
            baris.append((o["id_obat"], (
                o["kode_obat"], o["nama_obat"], status, f"{o['stok']} {o['satuan']}",
                tanggal_pendek(o["tanggal_expired"]),
                o["nomor_batch"], o["dosis"], o["bentuk_sediaan"], o["golongan"],
                rupiah(o["harga_beli"]), rupiah(o["harga_jual"])), level))
        self.tabel.isi(baris, "Tidak ada obat yang cocok.")

    def _terpilih(self) -> dict:
        iid = self.tabel.terpilih()
        if not iid:
            raise MediskesError("Pilih satu baris obat pada tabel terlebih dahulu.")
        return self.db.ambil_obat(int(iid))

    def _form(self, judul, awal, id_obat=None, keterangan=""):
        def f(kunci, nama, opsi=None, hint=""):
            return (kunci, nama, opsi, awal.get(kunci, ""), hint)

        def simpan(nilai):
            self.db.simpan_obat(nilai, id_obat)
            self.refresh()

        ui.DialogForm(self, judul, [
            f("kode_obat", "Kode obat"), f("nama_obat", "Nama obat", hint="contoh: Paracetamol"),
            f("golongan", "Golongan", GOLONGAN), f("bentuk_sediaan", "Bentuk sediaan", BENTUK),
            f("dosis", "Dosis", hint="contoh: 500 mg"), f("satuan", "Satuan", SATUAN),
            f("nomor_batch", "Nomor batch"), f("tanggal_expired", "Tanggal expired", hint="YYYY-MM-DD"),
            f("stok", "Stok"), f("harga_beli", "Harga beli (Rp)"), f("harga_jual", "Harga jual (Rp)")],
            simpan, keterangan)

    @ui.aman
    def tambah(self):
        self._form("Tambah Obat", {"kode_obat": self.db.kode_berikutnya()})

    @ui.aman
    def ubah(self):
        o = self._terpilih()
        self._form("Ubah Data Batch", o, o["id_obat"], "Perubahan stok di sini dicatat sebagai koreksi.")

    @ui.aman
    def batch_baru(self):
        o = self._terpilih()
        awal = {**o, "nomor_batch": "", "tanggal_expired": "", "stok": ""}
        self._form("Barang Masuk: Batch Baru", awal, keterangan=f"{o['nama_obat']} {o['dosis']}")

    @ui.aman
    def restock(self):
        o = self._terpilih()

        def simpan(nilai):
            self.db.restock(o["id_obat"], nilai["jumlah"], nilai["ket"])
            self.refresh()

        ui.DialogForm(self, "Restock Batch", [
            ("jumlah", f"Jumlah masuk ({o['satuan']})", None, "", "contoh: 20"),
            ("ket", "Keterangan (opsional)", None, "", "contoh: nama pemasok")],
            simpan, f"{o['nama_obat']} {o['dosis']} · batch {o['nomor_batch']} · stok {o['stok']}")

    @ui.aman
    def musnahkan(self):
        o = self._terpilih()
        if messagebox.askyesno("Tarik dari rak", f"Keluarkan seluruh stok ({o['stok']} {o['satuan']}) "
                               f"{o['nama_obat']} batch {o['nomor_batch']}?", parent=self):
            self.db.musnahkan(o["id_obat"])
            self.refresh()

    @ui.aman
    def hapus(self):
        o = self._terpilih()
        if messagebox.askyesno("Hapus data", f"Hapus {o['nama_obat']} batch {o['nomor_batch']}?\n"
                               "Riwayat mutasi tetap disimpan.", icon="warning", parent=self):
            self.db.hapus_obat(o["id_obat"])
            self.refresh()


# ================================================================ 3. Resep & kasir
class Kasir(Halaman):
    judul, subjudul = "Resep & Kasir", "Batch dipilih otomatis dengan metode FEFO"

    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_rowconfigure(2, weight=1)
        self.keranjang: list[dict] = []
        self.no_terakhir = None
        self.produk: list[dict] = []

        data = ui.Kartu(self)
        data.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 14))
        data.grid_columnconfigure((0, 1), weight=1, uniform="pasien")
        for kolom, (teks, nama, hint) in enumerate((("Nama pasien", "pasien", "Nama lengkap pasien"),
                                                    ("Dokter pemeriksa", "dokter", "contoh: dr. Sari"))):
            ui.label(data, teks, 12, "#475569", height=18).grid(row=0, column=kolom, sticky="w", padx=14,
                                                                 pady=(10, 2))
            masukan = ui.isian(data, hint)
            masukan.grid(row=1, column=kolom, sticky="ew", padx=14, pady=(0, 14))
            setattr(self, nama, masukan)

        isi = ctk.CTkFrame(self, fg_color="transparent")
        isi.grid(row=2, column=0, sticky="nsew", padx=24, pady=(0, 20))
        isi.grid_rowconfigure(0, weight=1)
        isi.grid_columnconfigure(1, weight=1)

        form = ui.Kartu(isi)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        form.grid_columnconfigure(0, weight=1)
        form.grid_rowconfigure(1, weight=1)
        self.cari = ui.isian(form, "Cari obat…", width=366)
        self.cari.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 8))
        self.cari.bind("<KeyRelease>", lambda _e: self._isi_produk())
        self.tabel_produk = ui.Tabel(form, [("Obat", 170, "w", True), ("Stok", 42, "e", False),
                                            ("ED", 88, "center", False)], tinggi=3, on_pilih=self._info)
        self.tabel_produk.grid(row=1, column=0, sticky="nsew", padx=14)
        self.info = ui.label(form, "", 11, ui.REDUP, justify="left", anchor="w", wraplength=300, height=34)
        self.info.grid(row=2, column=0, sticky="ew", padx=14, pady=(4, 0))
        bawah_form = ctk.CTkFrame(form, fg_color="transparent")
        bawah_form.grid(row=3, column=0, sticky="ew", padx=14, pady=(8, 14))
        bawah_form.grid_columnconfigure(1, weight=1)
        ui.label(bawah_form, "Jumlah", 12, "#475569", height=18).grid(row=0, column=0, sticky="w")
        ui.label(bawah_form, "Aturan pakai (signa)", 12, "#475569", height=18).grid(
            row=0, column=1, sticky="w", padx=(8, 0))
        self.jumlah = ui.isian(bawah_form, "0", width=70)
        self.jumlah.grid(row=1, column=0, sticky="w")
        self.signa = ui.pilihan(bawah_form, SIGNA_UMUM, state="normal")
        self.signa.set("")
        self.signa.grid(row=1, column=1, sticky="ew", padx=(8, 0))
        ui.tombol(bawah_form, "Tambah ke Keranjang", self.tambah, "garis").grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=(10, 0))

        kanan = ctk.CTkFrame(isi, fg_color="transparent")
        kanan.grid(row=0, column=1, sticky="nsew")
        kanan.grid_rowconfigure(0, weight=1)
        kanan.grid_columnconfigure(0, weight=1)
        self.tabel = ui.Tabel(kanan, [("Obat", 140, "w", True), ("Jml", 36, "e", False),
                                      ("Batch", 72, "w", False), ("ED", 84, "center", False),
                                      ("Subtotal", 82, "e", False), ("Aturan Pakai", 180, "w", False)],
                              tinggi=8, gulir_x=True)
        self.tabel.grid(row=0, column=0, sticky="nsew")

        bawah = ui.Kartu(kanan)
        bawah.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        bawah.grid_columnconfigure((0, 1), weight=1, uniform="aksi")
        ui.label(bawah, "Total biaya", 12, ui.REDUP).grid(row=0, column=0, sticky="w", padx=20, pady=(16, 0))
        self.total = ui.label(bawah, rupiah(0), 29, ui.BIRU, True, judul=True, height=40)
        self.total.grid(row=1, column=0, sticky="w", padx=20)
        kecil = ctk.CTkFrame(bawah, fg_color="transparent")
        kecil.grid(row=0, column=1, rowspan=2, sticky="e", padx=16, pady=(12, 0))
        ui.tombol(kecil, "Hapus Item", self.hapus, "garis", width=92).pack(side="left", padx=(0, 8))
        ui.tombol(kecil, "Kosongkan", self.kosongkan, "garis", width=92).pack(side="left")
        ui.tombol(bawah, "Proses Transaksi", self.proses, height=46).grid(
            row=2, column=0, sticky="ew", padx=(18, 8), pady=16)
        self.cetak_btn = ui.tombol(bawah, "Cetak Struk & Etiket Obat", self.cetak, "garis", height=46,
                                   state="disabled")
        self.cetak_btn.grid(row=2, column=1, sticky="ew", padx=(8, 18), pady=16)

    def refresh(self):
        self._isi_produk()
        self._isi_keranjang()

    def _isi_produk(self):
        self.produk = [p for p in self.db.daftar_produk(self.cari.get()) if p["batch"] or p["batch_expired"]]
        baris = []
        for i, p in enumerate(self.produk):
            layak = p["batch"]
            ed = layak[0]["tanggal_expired"] if layak else None
            level = "bahaya" if not ed else ("waspada" if sisa_hari(ed) < 60 else "aman")
            baris.append((i, (f"{p['nama_obat']} {p['dosis']}", p["tersedia"],
                              tanggal_pendek(ed) if ed else "Kedaluwarsa"), level))
        # Pilihan lama dibuang karena indeks daftar bisa berubah.
        self.tabel_produk.tree.selection_set(())
        self.tabel_produk.isi(baris, "Tidak ada stok.")
        self.info.configure(text="")

    def _produk_terpilih(self) -> dict:
        iid = self.tabel_produk.terpilih()
        if iid is None:
            raise MediskesError("Pilih obat dari daftar terlebih dahulu.")
        return self.produk[int(iid)]

    def _info(self):
        if self.tabel_produk.terpilih() is None:
            return
        p = self._produk_terpilih()
        if not p["batch"]:
            self.info.configure(text="Semua stok obat ini sudah kedaluwarsa dan tidak boleh diserahkan.",
                                text_color="#B91C1C")
            return
        o = p["batch"][0]
        teks = (f"FEFO: batch {o['nomor_batch']} (ED {tanggal_pendek(o['tanggal_expired'])}) dipakai lebih dulu. "
                f"{rupiah(o['harga_jual'])} / {p['satuan']}.")
        if p["batch_expired"]:
            teks += " Batch kedaluwarsa diabaikan."
        self.info.configure(text=teks, text_color=ui.REDUP)

    def _isi_keranjang(self):
        baris, total, peringatan = [], 0, []
        for i, item in enumerate(list(self.keranjang)):
            try:
                alokasi = self.db.alokasi_fefo(item["kunci"], item["jumlah"])
            except MediskesError as e:  # stok berubah setelah item ditambahkan
                self.keranjang.remove(item)
                peringatan.append(str(e))
                continue
            for n, (o, qty) in enumerate(alokasi):
                subtotal = qty * o["harga_jual"]
                total += subtotal
                baris.append((f"{len(baris)}:{self.keranjang.index(item)}", (
                    f"{o['nama_obat']} {o['dosis']}", qty, o["nomor_batch"], tanggal_pendek(o["tanggal_expired"]),
                    rupiah(subtotal), item["signa"]),
                    "waspada" if sisa_hari(o["tanggal_expired"]) < 60 else "aman"))
        self.tabel.isi(baris, "Keranjang kosong.")
        self.total.configure(text=rupiah(total))
        if peringatan:
            messagebox.showwarning("Keranjang diperbarui", "\n".join(peringatan), parent=self)

    @ui.aman
    def tambah(self):
        p = self._produk_terpilih()
        jumlah = parse_angka(self.jumlah.get(), "Jumlah", 1)
        signa = " ".join(self.signa.get().split())
        lama = next((x for x in self.keranjang if x["kunci"] == p["kunci"]), None)
        total = jumlah + (lama["jumlah"] if lama else 0)
        self.db.alokasi_fefo(p["kunci"], total)  # menolak stok kurang / kedaluwarsa
        if not signa:
            raise MediskesError("Isi aturan pakai (signa), contoh: 3 x 1 Tablet Sesudah Makan.")
        if lama:
            lama.update(jumlah=total, signa=signa)
        else:
            self.keranjang.append({"kunci": p["kunci"], "jumlah": jumlah, "signa": signa})
        self.jumlah.delete(0, "end")
        self.signa.set("")
        self._isi_keranjang()

    @ui.aman
    def hapus(self):
        iid = self.tabel.terpilih()
        if not iid:
            raise MediskesError("Pilih item di keranjang yang ingin dihapus.")
        del self.keranjang[int(iid.split(":")[1])]
        self.tabel.tree.selection_set(())
        self._isi_keranjang()

    @ui.aman
    def kosongkan(self):
        if self.keranjang and messagebox.askyesno("Kosongkan", "Kosongkan seluruh keranjang?", parent=self):
            self.keranjang.clear()
            self._isi_keranjang()

    @ui.aman
    def proses(self):
        trx, _ = self.db.proses_resep(self.pasien.get(), self.dokter.get(), self.keranjang)
        self.no_terakhir = trx["no_transaksi"]
        self.keranjang.clear()
        for w in (self.pasien, self.dokter, self.cari, self.jumlah):
            w.delete(0, "end")
        self.signa.set("")
        self.cetak_btn.configure(state="normal")
        self.refresh()
        messagebox.showinfo("Transaksi berhasil",
                            f"Nomor transaksi: {self.no_terakhir}\nTotal: {rupiah(trx['total'])}", parent=self)

    @ui.aman
    def cetak(self):
        self.app.tampilkan_struk(self.no_terakhir)


# ================================================================ 4. Riwayat & laporan
class Riwayat(Halaman):
    judul, subjudul = "Riwayat & Laporan", "Log obat masuk dan keluar"
    FILTER = {"Semua": None, "Masuk": "MASUK", "Keluar": "KELUAR", "Koreksi": "KOREKSI",
              "Pemusnahan": "PEMUSNAHAN"}

    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_rowconfigure(2, weight=1)
        ui.tombol(self.kepala, "Export Laporan ke Excel (.xlsx)", self.ekspor, "utama", width=240).pack(side="right")
        ini = nama_bulan(date.today().strftime("%Y-%m"))
        self.bulan = ui.pilihan(self.kepala, [ini], lambda _v: self.refresh(), width=165)
        self.bulan.set(ini)
        self.bulan.pack(side="right", padx=10)
        ui.label(self.kepala, "Bulan", 12, ui.REDUP).pack(side="right")

        filter_ = ctk.CTkFrame(self, fg_color="transparent")
        filter_.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 12))
        self.cari = ui.isian(filter_, "Cari obat, batch, pasien, atau no. transaksi…", width=330)
        self.cari.pack(side="left")
        self.cari.bind("<KeyRelease>", lambda _e: self.refresh())
        self.jenis = ctk.CTkSegmentedButton(
            filter_, values=list(self.FILTER), command=lambda _v: self.refresh(), height=38, font=ui.font(12, True),
            fg_color="#EDF2F8", selected_color="#DCEBFA", selected_hover_color="#D1E3F5",
            unselected_color="#EDF2F8", unselected_hover_color="#E3EBF4",
            text_color=ui.BIRU_TUA, corner_radius=9)
        self.jenis.set("Semua")
        self.jenis.pack(side="right")

        self.tabel = ui.Tabel(self, [
            ("Waktu", 140, "w", False), ("Jenis", 100, "w", False), ("Obat", 190, "w", True),
            ("Batch", 85, "w", False), ("Jumlah", 70, "e", False), ("Sisa", 60, "e", False),
            ("Keterangan", 200, "w", False), ("No. Transaksi", 150, "w", False)],
            tinggi=12, gulir_x=True)
        self.tabel.grid(row=2, column=0, sticky="nsew", padx=24)
        aksi = ctk.CTkFrame(self, fg_color="transparent")
        aksi.grid(row=3, column=0, sticky="ew", padx=24, pady=(12, 20))
        ui.tombol(aksi, "Cetak Ulang Struk", self.cetak, "garis", width=160).pack(side="left")
        self.rekap = ui.label(aksi, "", 12, ui.REDUP)
        self.rekap.pack(side="right")

    def refresh(self):
        bulan = kode_bulan(self.bulan.get())
        self.bulan.configure(values=[nama_bulan(b) for b in self.db.daftar_bulan()])
        rows = self.db.daftar_mutasi(self.FILTER[self.jenis.get()], bulan, self.cari.get())
        self.tabel.isi([(m["id_mutasi"], (
            f"{tanggal_pendek(m['waktu'])} {m['waktu'][11:16]}", m["jenis"].title(), f"{m['nama_obat']} {m['dosis']}", m["nomor_batch"],
            f"{m['jumlah']:+d}", m["stok_sesudah"], m["keterangan"], m["no_transaksi"] or "-"),
            "bahaya" if m["jenis"] == "PEMUSNAHAN" else "aman")
            for m in rows], "Tidak ada mutasi pada filter ini.")
        trx = self.db.transaksi_bulan(bulan)
        self.rekap.configure(text=f"{len(trx)} transaksi pada {nama_bulan(bulan)}  ·  "
                                  f"Pendapatan {rupiah(sum(t['total'] for t in trx))}")

    @ui.aman
    def cetak(self):
        iid = self.tabel.terpilih()
        no = None
        if iid:
            no = next((m["no_transaksi"] for m in self.db.daftar_mutasi() if m["id_mutasi"] == int(iid)), None)
        if not no:
            raise MediskesError("Pilih baris obat keluar yang memiliki nomor transaksi.")
        self.app.tampilkan_struk(no)

    @ui.aman
    def ekspor(self):
        bulan = kode_bulan(self.bulan.get())
        path = filedialog.asksaveasfilename(
            parent=self, title="Simpan laporan", defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")],
            initialfile=f"Laporan Mediskes {bulan} dibuat {datetime.now():%Y-%m-%d}.xlsx")
        if not path:
            return
        ekspor_excel(self.db, path, bulan)
        messagebox.showinfo("Export berhasil", f"Laporan tersimpan di:\n{path}", parent=self)


# ================================================================ Aplikasi
class MediskesApp(ctk.CTk):
    MENU = [("beranda", "Beranda", Beranda), ("dashboard", "Dashboard", Dashboard), ("inventaris", "Data & Batch Obat", Inventaris),
            ("kasir", "Resep & Kasir", Kasir), ("riwayat", "Riwayat & Laporan", Riwayat)]
    AKUN = {
        "admin": {"password": "admin123", "role": "admin"},
        "petugas": {"password": "petugas123", "role": "petugas"},
    }

    def __init__(self, db: Database):
        super().__init__(fg_color=ui.SLATE)
        self.db = db
        self.role = None
        self.title("Mediskes - Sistem Farmasi & Obat Klinik")
        ui.siapkan_font(self)
        ui.siapkan_gaya_tabel(self)
        try:
            logo = Image.open(LOGO_PATH)
            self._ikon = ImageTk.PhotoImage(logo.resize((64, 57)))
            self.iconphoto(True, self._ikon)
        except OSError:
            pass
        self.protocol("WM_DELETE_WINDOW", self.tutup)
        self.bind("<Configure>", self._atur_kartu_login)
        self._buat_login()

    def _atur_kartu_login(self, _event=None):
        if _event is not None and _event.widget is not self:
            return
        kartu = getattr(self, "_login_card", None)
        if kartu is None or not kartu.winfo_exists():
            return
        skala = ui.skala(self)
        lebar = min(1040, max(820, round(self.winfo_width() / skala) - 40))
        tinggi = min(680, max(520, round(self.winfo_height() / skala) - 40))
        if getattr(self, "_ukuran_kartu_login", None) == (lebar, tinggi):
            return
        self._ukuran_kartu_login = (lebar, tinggi)
        kartu.configure(width=lebar, height=tinggi)
        kartu.place(relx=0.5, rely=0.5, anchor="center")

    def _buat_login(self):
        self.geometry("860x560")
        self.minsize(860, 560)
        self.resizable(True, True)

        login = ctk.CTkFrame(self, width=820, height=520, fg_color=ui.PUTIH, corner_radius=18,
                             border_width=1, border_color=ui.GARIS)
        login.grid_propagate(False)
        self._login_card = login
        self._ukuran_kartu_login = None
        login.place(relx=0.5, rely=0.5, anchor="center")
        login.grid_rowconfigure(0, weight=1)
        login.grid_columnconfigure(0, weight=7)
        login.grid_columnconfigure(1, weight=10)

        panel = ctk.CTkFrame(login, fg_color=ui.BIRU, corner_radius=16)
        panel.grid(row=0, column=0, sticky="nsew")
        panel.grid_rowconfigure(0, weight=1)
        panel.grid_columnconfigure(0, weight=1)

        merek = ctk.CTkFrame(panel, fg_color="transparent")
        merek.grid(row=0, column=0, sticky="nsew", padx=38)
        merek.grid_rowconfigure(0, weight=1)

        isi_merek = ctk.CTkFrame(merek, fg_color="transparent")
        isi_merek.place(relx=0.5, rely=0.47, anchor="center")
        logo_kartu = ctk.CTkFrame(isi_merek, width=136, height=136, corner_radius=20, fg_color=ui.PUTIH)
        logo_kartu.pack(pady=(0, 22))
        logo_kartu.pack_propagate(False)
        try:
            gambar = Image.open(LOGO_PATH).convert("RGBA")
            kotak = gambar.crop(gambar.getchannel("A").getbbox())
            w, h = kotak.size
            rasio = 92 / max(w, h)
            self._logo_login = ctk.CTkImage(light_image=kotak,
                                            size=(round(w * rasio), round(h * rasio)))
            ctk.CTkLabel(logo_kartu, image=self._logo_login, text="").pack(expand=True)
        except (OSError, ValueError):
            ui.label(logo_kartu, "M", 42, ui.BIRU, True).pack(expand=True)

        ui.label(isi_merek, "MEDISKES", 27, ui.PUTIH, True).pack()
        ui.label(isi_merek, "Sistem Farmasi & Obat Klinik", 14, "#D5E5F7",
                 anchor="center", justify="center").pack(pady=(8, 0))

        form = ctk.CTkFrame(login, fg_color=ui.PUTIH, corner_radius=0)
        form.grid(row=0, column=1, sticky="nsew")
        form.grid_rowconfigure(0, weight=1)
        form.grid_columnconfigure(0, weight=1)

        isi = ctk.CTkFrame(form, fg_color="transparent", width=420)
        isi.place(relx=0.5, rely=0.46, anchor="center")

        ui.label(isi, "Selamat datang", 31, ui.TEKS, True, judul=True).pack(anchor="w")
        ui.label(isi, "Masuk untuk mengelola stok dan transaksi", 15, ui.REDUP).pack(anchor="w", pady=(8, 28))

        ui.label(isi, "Nama pengguna", 14, "#53647A", True).pack(anchor="w", pady=(0, 8))
        self._login_user = ui.isian(isi, "Masukkan nama pengguna")
        self._login_user.configure(height=48)
        self._login_user.pack(fill="x", pady=(0, 18))

        ui.label(isi, "Kata sandi", 14, "#53647A", True).pack(anchor="w", pady=(0, 8))
        self._login_password = ui.isian(isi, "Masukkan kata sandi", show="*")
        self._login_password.configure(height=48)
        self._login_password.pack(fill="x")

        pilihan = ctk.CTkFrame(isi, fg_color="transparent")
        pilihan.pack(fill="x", pady=(10, 20))
        self._login_show = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(pilihan, text="Tampilkan kata sandi", variable=self._login_show,
                        command=self._ubah_kata_sandi, font=ui.font(13),
                        text_color=ui.REDUP, fg_color=ui.BIRU, hover_color=ui.BIRU_TUA,
                        checkbox_width=18, checkbox_height=18).pack(side="left")

        self._login_error = ui.label(isi, "", 12, "#B91C1C", True, height=24)
        self._login_error.pack(fill="x", pady=(0, 4))

        ui.tombol(isi, "Masuk", self._masuk, "utama", height=50).pack(fill="x")

        ui.label(isi, "©2026 Mediskes. Semua hak dilindungi.", 11, "#94A3B8",
                 anchor="center").pack(fill="x", pady=(28, 0))

        self._login_user.bind("<Return>", lambda _e: self._masuk())
        self._login_password.bind("<Return>", lambda _e: self._masuk())
        self.after(10, lambda: self._login_user.focus_set())
        self.after_idle(self._atur_kartu_login)

    def _ubah_kata_sandi(self):
        self._login_password.configure(show="" if self._login_show.get() else "*")

    def _masuk(self):
        username = self._login_user.get().strip()
        password = self._login_password.get()
        akun = self.AKUN.get(username.casefold())
        if akun and password == akun["password"]:
            self.role = akun["role"]
            self._tampilkan_aplikasi()
            return
        self._login_error.configure(text="Nama pengguna atau kata sandi salah.")
        self._login_password.delete(0, "end")
        self._login_password.focus_set()

    def _tampilkan_aplikasi(self):
        for widget in self.winfo_children():
            widget.destroy()

        lebar = min(1320, int(self.winfo_screenwidth() / ui.skala(self)) - 40)
        tinggi = min(820, int(self.winfo_screenheight() / ui.skala(self)) - 80)
        lebar = max(lebar, 1120)
        tinggi = max(tinggi, 660)
        self.resizable(True, True)
        self.geometry(f"{lebar}x{tinggi}")
        self.minsize(1120, 660)

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        if self.role == "admin":
            self.menu = self.MENU
        else:
            boleh = {"beranda", "kasir"}
            self.menu = [item for item in self.MENU if item[0] in boleh]
        self.sidebar = ui.Sidebar(self, [(k, n) for k, n, _ in self.menu],
                                  self.buka, self.logout, self.role)
        self.sidebar.grid(row=0, column=0, sticky="nsw")
        wadah = ctk.CTkFrame(self, fg_color=ui.SLATE, corner_radius=0)
        wadah.grid(row=0, column=1, sticky="nsew")
        wadah.grid_rowconfigure(0, weight=1)
        wadah.grid_columnconfigure(0, weight=1)
        self.halaman = {}
        for kunci, _, Kelas in self.menu:
            self.halaman[kunci] = Kelas(wadah, self)
        self.protocol("WM_DELETE_WINDOW", self.tutup)
        self.buka("beranda")

    def buka(self, kunci):
        if kunci not in self.halaman:
            messagebox.showwarning("Akses dibatasi", "Role Anda tidak memiliki akses ke halaman tersebut.",
                                   parent=self)
            return
        for k, h in self.halaman.items():
            if k != kunci:
                h.grid_remove()
        self.sidebar.aktifkan(kunci)
        self.halaman[kunci].grid(row=0, column=0, sticky="nsew")
        try:
            self.halaman[kunci].refresh()
        except Exception as exc:
            ui.lapor_error(self, exc)

    def tampilkan_struk(self, no_transaksi):
        path = simpan_struk(*self.db.ambil_transaksi(no_transaksi))
        ui.DialogStruk(self, path, buka_file)

    def logout(self):
        if not messagebox.askyesno("Keluar", "Anda yakin ingin keluar dari akun?", parent=self):
            return
        for widget in self.winfo_children():
            widget.destroy()
        self._buat_login()

    def report_callback_exception(self, exc, val, tb):
        ui.lapor_error(self, val.with_traceback(tb))

    def tutup(self):
        self.db.close()
        self.destroy()


def main():
    ctk.set_appearance_mode("light")
    try:
        db = Database(seed="--kosong" not in sys.argv)
    except Exception as e:
        root = ctk.CTk()
        root.withdraw()
        messagebox.showerror("Mediskes tidak bisa dibuka", f"Database gagal dibuka:\n{e}")
        sys.exit(1)
    MediskesApp(db).mainloop()


if __name__ == "__main__":
    main()
