"""Tema dan komponen antarmuka Mediskes yang dipakai ulang."""

import traceback
from datetime import datetime
from functools import wraps
from tkinter import messagebox, ttk
import tkinter as tk
import tkinter.font as tkfont

import customtkinter as ctk
from PIL import Image, ImageDraw

from utils import DATA_DIR, LOGO_PATH, MediskesError

# ---------------------------------------------------------------- Palet
PUTIH, SLATE = "#FFFFFF", "#F4F7FB"
BIRU, BIRU_TUA = "#1A4E8A", "#143D6D"
TEAL, TEAL_TUA = "#328F83", "#26766D"
AMBER, CORAL = "#F59E0B", "#EF4444"
TEKS, REDUP, GARIS = "#172B4D", "#66758A", "#E6ECF2"
# (latar lembut, teks) per level status
LEVEL = {"bahaya": ("#FDEDED", "#9B1C1C"), "waspada": ("#FFF6DD", "#854D0E"), "aman": (PUTIH, TEKS)}

KELUARGA = "Segoe UI"
KELUARGA_JUDUL = "Georgia"


def siapkan_font(root):
    """Pakai satu font sans untuk UI dan serif untuk judul, dengan fallback ringkas."""
    global KELUARGA, KELUARGA_JUDUL
    ada = {nama.casefold(): nama for nama in tkfont.families(root)}
    default = tkfont.nametofont("TkDefaultFont", root=root).actual("family")
    KELUARGA = next((ada[nama.casefold()] for nama in ("Segoe UI", "Arial")
                     if nama.casefold() in ada), default)
    KELUARGA_JUDUL = next((ada[nama.casefold()] for nama in ("Georgia", "Times New Roman")
                           if nama.casefold() in ada), KELUARGA)


def font(ukuran=13, tebal=False, judul=False):
    keluarga = KELUARGA_JUDUL if judul else KELUARGA
    return ctk.CTkFont(family=keluarga, size=ukuran, weight="bold" if tebal else "normal")


def skala(widget) -> float:
    return ctk.ScalingTracker.get_widget_scaling(widget)


def siapkan_gaya_tabel(root):
    s, k = ttk.Style(root), skala(root)
    s.theme_use("clam")
    s.configure("M.Treeview", background=PUTIH, fieldbackground=PUTIH, foreground=TEKS, borderwidth=0,
                rowheight=round(42 * k), font=(KELUARGA, -round(13 * k)))
    s.configure("M.Treeview.Heading", background="#F7F9FC", foreground="#53647A", relief="flat", borderwidth=0,
                padding=(round(10 * k), round(11 * k)), font=(KELUARGA, -round(12 * k), "bold"))
    s.map("M.Treeview.Heading", background=[("active", "#EEF2F7")])
    s.map("M.Treeview", background=[("selected", "#CFE3F7")], foreground=[("selected", TEKS)])
    s.layout("M.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])


# ---------------------------------------------------------------- Penanganan error
def lapor_error(parent, exc: BaseException):
    if isinstance(exc, MediskesError):
        messagebox.showwarning("Perlu diperiksa", str(exc), parent=parent)
        return
    catatan = DATA_DIR / "error.log"
    try:
        with catatan.open("a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}]\n")
            f.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
    except OSError:
        pass
    messagebox.showerror("Terjadi kendala",
                         "Maaf, tindakan tidak dapat diselesaikan.\n\n"
                         f"Rincian: {exc}\nCatatan teknis disimpan di {catatan.name}.", parent=parent)


def aman(fungsi):
    """Dekorator untuk metode widget: tampilkan error sebagai dialog yang ramah."""
    @wraps(fungsi)
    def bungkus(self, *args):
        try:
            return fungsi(self, *args)
        except Exception as exc:
            lapor_error(self.winfo_toplevel(), exc)
    return bungkus


# ---------------------------------------------------------------- Komponen dasar
def tombol(master, teks, command, jenis="utama", **kw):
    gaya = {
        "utama": dict(fg_color=BIRU, hover_color=BIRU_TUA, text_color=PUTIH),
        "aksen": dict(fg_color=TEAL, hover_color=TEAL_TUA, text_color=PUTIH),
        "garis": dict(fg_color=PUTIH, hover_color="#EEF4FA", text_color=BIRU,
                      border_width=1, border_color="#D7E0EA"),
        "bahaya": dict(fg_color=PUTIH, hover_color="#FFF4F3", text_color="#B91C1C",
                       border_width=1, border_color="#F4D5D2"),
    }[jenis]
    opsi = dict(height=42, corner_radius=9, font=font(13, True), **gaya)
    opsi.update(kw)
    return ctk.CTkButton(master, text=teks, command=command, **opsi)


def isian(master, placeholder="", **kw):
    return ctk.CTkEntry(master, placeholder_text=placeholder, height=42, corner_radius=9, border_width=1,
                        border_color="#D7E0EA", fg_color=PUTIH, text_color=TEKS, font=font(13), **kw)


def pilihan(master, values, command=None, state="readonly", **kw):
    return ctk.CTkComboBox(master, values=values, command=command, state=state, height=42, corner_radius=9,
                           border_width=1, border_color="#D7E0EA", fg_color=PUTIH, text_color=TEKS,
                           button_color="#D7E0EA", button_hover_color="#94A3B8", font=font(13),
                           dropdown_font=font(13), dropdown_fg_color=PUTIH, dropdown_text_color=TEKS,
                           dropdown_hover_color="#EEF4FA", **kw)


def label(master, teks, ukuran=13, warna=TEKS, tebal=False, judul=False, **kw):
    return ctk.CTkLabel(master, text=teks, font=font(ukuran, tebal, judul), text_color=warna, **kw)


class Kartu(ctk.CTkFrame):
    def __init__(self, master, **kw):
        opsi = dict(fg_color=PUTIH, corner_radius=12, border_width=1, border_color=GARIS)
        opsi.update(kw)
        super().__init__(master, **opsi)


class KartuKPI(Kartu):
    """Angka ringkasan. warna hanya dipakai bila nilainya perlu perhatian (> 0)."""

    def __init__(self, master, judul, keterangan, warna=None):
        super().__init__(master)
        self.warna = warna
        label(self, judul, 12, "#53647A", anchor="w", height=20).pack(fill="x", padx=20, pady=(17, 3))
        self.nilai = label(self, "0", 28, TEKS, True, judul=True, anchor="w", height=38)
        self.nilai.pack(fill="x", padx=20)
        label(self, keterangan, 11, REDUP, anchor="w", height=18).pack(fill="x", padx=20, pady=(1, 15))

    def isi(self, angka):
        teks = angka if isinstance(angka, str) else f"{angka:,}".replace(",", ".")
        self.nilai.configure(text=teks, text_color=self.warna if self.warna and angka else TEKS)


def deret_kpi(master, spesifikasi) -> dict:
    """spesifikasi: [(kunci, judul, keterangan, warna)] -> kartu sama lebar."""
    kartu = {}
    for i, (kunci, judul, ket, warna) in enumerate(spesifikasi):
        master.grid_columnconfigure(i, weight=1, uniform="kpi")
        kartu[kunci] = KartuKPI(master, judul, ket, warna)
        kartu[kunci].grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 12, 0))
    return kartu


class Tabel(Kartu):
    """Treeview bergaya bersih. kolom: [(judul, lebar, anchor, melar)]."""

    def __init__(self, master, kolom, tinggi=8, on_pilih=None, on_ganda=None, gulir_x=False):
        super().__init__(master)
        k = skala(self)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        ids = [f"c{i}" for i in range(len(kolom))]
        self.tree = ttk.Treeview(self, columns=ids, show="headings", height=tinggi,
                                 style="M.Treeview", selectmode="browse")
        for cid, (judul, lebar, anchor, melar) in zip(ids, kolom):
            self.tree.heading(cid, text=judul, anchor=anchor)
            self.tree.column(cid, width=round(lebar * k), minwidth=round(min(lebar, 60) * k),
                             anchor=anchor, stretch=melar)
        for nama, (latar, teks) in LEVEL.items():
            self.tree.tag_configure(nama, background=latar, foreground=teks)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(10, 4), pady=(8, 8))
        sy = ctk.CTkScrollbar(self, command=self.tree.yview, width=12, button_color=PUTIH)
        sy.grid(row=0, column=1, sticky="ns", padx=(0, 8), pady=10)
        self.tree.configure(yscrollcommand=self._gulir_otomatis(sy))
        if gulir_x:
            sx = ctk.CTkScrollbar(self, command=self.tree.xview, orientation="horizontal",
                                  height=14, button_color="#CBD5E1")
            sx.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 4))
            self.tree.configure(xscrollcommand=self._gulir_otomatis(sx))
        self.kosong = label(self, "", 13, REDUP, fg_color=PUTIH)
        if on_pilih:
            self.tree.bind("<<TreeviewSelect>>", lambda _e: on_pilih())
        if on_ganda:
            self.tree.bind("<Double-1>", lambda e: self.tree.identify_row(e.y) and on_ganda())

    @staticmethod
    def _gulir_otomatis(batang):
        """Samarkan batang gulir bila seluruh isi sudah terlihat.

        Hanya warnanya yang diubah; ruangnya tetap, sehingga kolom tabel tidak bergeser.
        """
        def atur(awal, akhir):
            perlu = float(awal) > 0 or float(akhir) < 1
            batang.configure(button_color="#CBD5E1" if perlu else PUTIH,
                             button_hover_color="#94A3B8" if perlu else PUTIH)
            batang.set(awal, akhir)
        return atur

    def isi(self, baris, pesan_kosong="Belum ada data."):
        """baris: [(iid, nilai, level)]"""
        terpilih = self.terpilih()
        self.tree.delete(*self.tree.get_children())
        for iid, nilai, level in baris:
            self.tree.insert("", "end", iid=str(iid), values=nilai, tags=(level,))
        if terpilih and self.tree.exists(terpilih):
            self.tree.selection_set(terpilih)
        if baris:
            self.kosong.place_forget()
        else:
            self.kosong.configure(text=pesan_kosong)
            self.kosong.place(relx=0.5, rely=0.55, anchor="center")

    def terpilih(self) -> str | None:
        pilih = self.tree.selection()
        return pilih[0] if pilih else None


def ikon(nama: str, warna: str = PUTIH, ukuran: int = 18) -> ctk.CTkImage:
    """Ikon garis sederhana, digambar sendiri pada kisi 24x24 (tanpa file tambahan)."""
    k = 8
    gambar = Image.new("RGBA", (24 * k, 24 * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(gambar)
    tebal = int(1.8 * k)

    def garis(*titik):
        d.line([(x * k, y * k) for x, y in titik], fill=warna, width=tebal, joint="curve")

    def kotak(x0, y0, x1, y1, r=2):
        d.rounded_rectangle((x0 * k, y0 * k, x1 * k, y1 * k), radius=r * k, outline=warna, width=tebal)

    if nama == "beranda":
        garis((3, 11), (12, 3.5), (21, 11))
        garis((5.5, 9.5), (5.5, 20), (18.5, 20), (18.5, 9.5))
        garis((10, 20), (10, 14), (14, 14), (14, 20))
    elif nama == "dashboard":
        for x0, y0, x1, y1 in ((3, 3, 10.5, 13), (13.5, 3, 21, 9), (13.5, 12, 21, 21), (3, 16, 10.5, 21)):
            kotak(x0, y0, x1, y1, 1.5)
    elif nama == "inventaris":
        kotak(3, 4, 21, 9, 1)
        garis((4.5, 9), (4.5, 20), (19.5, 20), (19.5, 9))
        garis((9.5, 13), (14.5, 13))
    elif nama == "kasir":
        garis((5, 3), (19, 3), (19, 21), (16.5, 19), (14, 21), (12, 19), (10, 21), (7.5, 19), (5, 21), (5, 3))
        for y in (8, 12):
            garis((8.5, y), (15.5, y))
    elif nama == "riwayat":
        d.ellipse((3 * k, 3 * k, 21 * k, 21 * k), outline=warna, width=tebal)
        garis((12, 7), (12, 12), (16, 14))
    return ctk.CTkImage(light_image=gambar.resize((96, 96), Image.LANCZOS), size=(ukuran, ukuran))


class Sidebar(ctk.CTkFrame):
    def __init__(self, master, menu, on_pilih, on_logout, role):
        super().__init__(master, width=232, corner_radius=0, fg_color=BIRU)
        self.grid_propagate(False)
        self.pack_propagate(False)
        merek = ctk.CTkFrame(self, fg_color="transparent")
        merek.pack(fill="x", padx=20, pady=(24, 22))
        kotak = ctk.CTkFrame(merek, width=50, height=50, corner_radius=11, fg_color=PUTIH)
        kotak.pack(side="left")
        kotak.pack_propagate(False)
        try:
            gambar = Image.open(LOGO_PATH).convert("RGBA")
            gambar = gambar.crop(gambar.getchannel("A").getbbox())  # buang tepi transparan
            w, h = gambar.size
            rasio = 34 / max(w, h)
            self.logo = ctk.CTkImage(light_image=gambar, size=(round(w * rasio), round(h * rasio)))
            ctk.CTkLabel(kotak, image=self.logo, text="").pack(expand=True)
        except (OSError, ValueError):
            label(kotak, "M", 22, BIRU, True).pack(expand=True)
        teks = ctk.CTkFrame(merek, fg_color="transparent")
        teks.pack(side="left", padx=(11, 0))
        label(teks, "MEDISKES", 17, PUTIH, True, anchor="w", height=24).pack(anchor="w")
        label(teks, "Sistem Farmasi &\nObat Klinik", 11, "#C6D9EF", anchor="w",
              justify="left").pack(anchor="w")
        label(teks, "ADMIN" if role == "admin" else "PETUGAS KASIR", 10, "#8ED8CD",
              True, anchor="w").pack(anchor="w", pady=(3, 0))
        ctk.CTkFrame(self, height=1, fg_color="#3A689F").pack(fill="x", padx=20, pady=(0, 18))

        self.tombol = {}
        for kunci, nama in menu:
            baris = ctk.CTkFrame(self, fg_color="transparent")
            baris.pack(fill="x", pady=3)
            penanda = ctk.CTkFrame(baris, width=4, height=30, corner_radius=2, fg_color=BIRU)
            penanda.pack(side="left")
            b = ctk.CTkButton(baris, text=nama, image=ikon(kunci), compound="left", anchor="w", height=44,
                              corner_radius=9, fg_color="transparent", hover_color=BIRU_TUA,
                              text_color=PUTIH, font=font(13), command=lambda k=kunci: on_pilih(k))
            b.pack(side="left", fill="x", expand=True, padx=(9, 14))
            self.tombol[kunci] = (b, penanda)
        tombol_keluar = ctk.CTkButton(
            self, text="Keluar", command=on_logout, height=42, corner_radius=9,
            fg_color="transparent", hover_color="#8B2F3A", text_color=PUTIH,
            border_width=1, border_color="#8AA6C7", font=font(13, True))
        tombol_keluar.pack(side="bottom", fill="x", padx=18, pady=(0, 12))

    def aktifkan(self, kunci):
        for k, (b, penanda) in self.tombol.items():
            on = k == kunci
            b.configure(fg_color=BIRU_TUA if on else "transparent", font=font(13, on))
            penanda.configure(fg_color="#5FD0BF" if on else BIRU)


def _tampilkan_modal(jendela, induk):
    """Posisikan di tengah induk lalu kunci fokus."""
    jendela.update_idletasks()
    atas = induk.winfo_toplevel()
    x = atas.winfo_rootx() + (atas.winfo_width() - jendela.winfo_reqwidth()) // 2
    y = atas.winfo_rooty() + (atas.winfo_height() - jendela.winfo_reqheight()) // 3
    jendela.geometry(f"+{max(x, 0)}+{max(y, 0)}")
    jendela.transient(atas)

    def kunci():
        try:
            jendela.grab_set()
            jendela.focus_force()
        except tk.TclError:
            if jendela.winfo_exists():
                jendela.after(50, kunci)
    jendela.after(80, kunci)


class DialogForm(ctk.CTkToplevel):
    """Form modal 2 kolom.

    fields: [(kunci, label, daftar_pilihan_atau_None, nilai_awal, placeholder)]
    on_simpan(nilai: dict) boleh melempar MediskesError; dialog tetap terbuka.
    """

    def __init__(self, induk, judul, fields, on_simpan, keterangan="", teks_simpan="Simpan"):
        super().__init__(induk, fg_color=PUTIH)
        self.title(judul)
        self.resizable(False, False)
        self.on_simpan, self.input = on_simpan, {}
        isi = ctk.CTkFrame(self, fg_color="transparent")
        isi.pack(padx=30, pady=26)
        label(isi, judul, 20, BIRU, True, judul=True).grid(row=0, column=0, columnspan=2, sticky="w")
        if keterangan:
            label(isi, keterangan, 13, REDUP, justify="left", wraplength=500).grid(
                row=1, column=0, columnspan=2, sticky="w", pady=(5, 0))
        for i, (kunci, nama, opsi, awal, hint) in enumerate(fields):
            kotak = ctk.CTkFrame(isi, fg_color="transparent")
            kotak.grid(row=2 + i // 2, column=i % 2, padx=(0 if i % 2 == 0 else 18, 0), pady=(14, 0), sticky="w")
            label(kotak, nama, 12, REDUP, height=22).pack(anchor="w", pady=(0, 2))
            if opsi:
                w = pilihan(kotak, opsi, width=250)
                w.set(awal or opsi[0])
            else:
                w = isian(kotak, hint, width=250)
                if str(awal) != "":
                    w.insert(0, str(awal))
            w.pack()
            self.input[kunci] = w
        aksi = ctk.CTkFrame(isi, fg_color="transparent")
        aksi.grid(row=99, column=0, columnspan=2, sticky="e", pady=(26, 0))
        tombol(aksi, "Batal", self.destroy, "garis", width=100).pack(side="left", padx=(0, 10))
        tombol(aksi, teks_simpan, self._simpan, width=140).pack(side="left")
        self.bind("<Return>", lambda _e: self._simpan())
        self.bind("<Escape>", lambda _e: self.destroy())
        _tampilkan_modal(self, induk)

    @aman
    def _simpan(self):
        self.on_simpan({k: w.get() for k, w in self.input.items()})
        self.destroy()


class DialogStruk(ctk.CTkToplevel):
    def __init__(self, induk, path, buka):
        super().__init__(induk, fg_color=PUTIH)
        self.title("Struk & Etiket Obat")
        mono = ctk.CTkFont(family="Consolas" if "Consolas" in tkfont.families() else "Courier", size=13)
        label(self, "Struk & etiket siap dicetak", 19, BIRU, True, judul=True).pack(anchor="w", padx=24, pady=(22, 4))
        label(self, f"Tersimpan di {path}", 12, REDUP, wraplength=420, justify="left").pack(anchor="w", padx=24)
        kotak = ctk.CTkTextbox(self, width=440, height=430, font=mono, fg_color=SLATE, text_color=TEKS,
                               wrap="none")
        kotak.pack(padx=24, pady=14)
        kotak.insert("1.0", path.read_text(encoding="utf-8"))
        kotak.configure(state="disabled")
        aksi = ctk.CTkFrame(self, fg_color="transparent")
        aksi.pack(anchor="e", padx=24, pady=(0, 22))

        def cetak():
            if not buka(path):
                messagebox.showinfo("Buka manual", f"Buka file berikut lalu cetak:\n{path}", parent=self)

        tombol(aksi, "Tutup", self.destroy, "garis", width=100).pack(side="left", padx=(0, 10))
        tombol(aksi, "Buka File untuk Cetak", cetak, width=180).pack(side="left")
        _tampilkan_modal(self, induk)
