"""Fungsi bantu Mediskes: format, status obat, struk/etiket, dan ekspor Excel."""

import os
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

# ---------------------------------------------------------------- Konstanta
GOLONGAN = ["Obat Bebas", "Bebas Terbatas", "Obat Keras", "Vitamin/Suplemen"]
BENTUK = ["Tablet", "Kapsul", "Sirup", "Salep", "Injeksi"]
SATUAN = ["Strip", "Botol", "Tube", "Box"]

BATAS_STOK = 15      # stok < 15 dianggap menipis
BATAS_EXPIRED = 60   # sisa < 60 hari dianggap mendekati kedaluwarsa

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("MEDISKES_DATA_DIR", BASE_DIR))
LOGO_PATH = BASE_DIR / "assets" / "Logo-kemenkes.png"


class MediskesError(Exception):
    """Kesalahan yang pesannya aman ditampilkan langsung kepada pengguna."""


# ---------------------------------------------------------------- Format & validasi
def rupiah(nilai) -> str:
    return "Rp " + f"{int(round(nilai or 0)):,}".replace(",", ".")


def parse_tanggal(teks: str) -> date:
    teks = (teks or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", teks):
        raise MediskesError("Tanggal harus berformat YYYY-MM-DD, contoh: 2027-08-31.")
    try:
        return date.fromisoformat(teks)
    except ValueError:
        raise MediskesError(f"Tanggal {teks} tidak ada di kalender.")


def parse_angka(teks, label: str, minimum: int = 0) -> int:
    """Menerima bilangan bulat; titik pemisah ribuan (12.500) diperbolehkan."""
    bersih = str(teks).strip()
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", bersih):
        bersih = bersih.replace(".", "")
    if not re.fullmatch(r"[0-9]{1,12}", bersih):
        raise MediskesError(f"{label} harus berupa angka bulat tanpa huruf atau simbol.")
    nilai = int(bersih)
    if nilai < minimum:
        raise MediskesError(f"{label} minimal {minimum}.")
    return nilai


def kunci_produk(obat) -> tuple:
    """Batch dianggap obat yang sama bila nama, dosis, bentuk, dan satuan sama."""
    return (
        " ".join(obat["nama_obat"].split()).casefold(),
        "".join(obat["dosis"].split()).casefold(),
        obat["bentuk_sediaan"],
        obat["satuan"],
    )


NAMA_BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
              "September", "Oktober", "November", "Desember"]
NAMA_HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]


def tanggal_pendek(iso: str) -> str:
    """'2027-01-07' -> '07 Jan 2027' (hanya untuk tampilan)."""
    d = date.fromisoformat(iso[:10])
    return f"{d.day:02d} {NAMA_BULAN[d.month - 1][:3]} {d.year}"


def tanggal_panjang(d: date) -> str:
    return f"{NAMA_HARI[d.weekday()]}, {d.day} {NAMA_BULAN[d.month - 1]} {d.year}"


def nama_bulan(kode: str) -> str:
    """'2026-12' -> 'Desember 2026'."""
    return f"{NAMA_BULAN[int(kode[5:7]) - 1]} {kode[:4]}"


def kode_bulan(nama: str) -> str:
    bulan, tahun = nama.split()
    return f"{tahun}-{NAMA_BULAN.index(bulan) + 1:02d}"


# ---------------------------------------------------------------- Status
def sisa_hari(tanggal_expired: str, hari_ini: date | None = None) -> int:
    return (date.fromisoformat(tanggal_expired) - (hari_ini or date.today())).days


def status_obat(stok: int, tanggal_expired: str) -> tuple[str, str]:
    """Mengembalikan (teks status, level) dengan level: bahaya | waspada | aman."""
    hari = sisa_hari(tanggal_expired)
    if hari < 0:
        return "Kedaluwarsa", "bahaya"
    if stok <= 0:
        return "Stok habis", "bahaya"
    if hari < BATAS_EXPIRED:
        return f"ED {hari} hari", "waspada"
    if stok < BATAS_STOK:
        return "Stok menipis", "waspada"
    return "Aman", "aman"


# ---------------------------------------------------------------- Struk & etiket
LEBAR = 42


def _bungkus(teks: str, lebar: int = LEBAR) -> list[str]:
    baris, kini = [], ""
    for kata in teks.split():
        while len(kata) > lebar:
            if kini:
                baris.append(kini)
                kini = ""
            baris.append(kata[:lebar])
            kata = kata[lebar:]
        if kini and len(kini) + 1 + len(kata) > lebar:
            baris.append(kini)
            kini = kata
        else:
            kini = f"{kini} {kata}".strip()
    return baris + ([kini] if kini else [])


def _kiri_kanan(kiri: str, kanan: str) -> str:
    return kiri + " " * max(1, LEBAR - len(kiri) - len(kanan)) + kanan


def teks_struk(trx: dict, items: list[dict]) -> str:
    garis, tebal = "-" * LEBAR, "=" * LEBAR
    waktu = datetime.fromisoformat(trx["waktu"]).strftime("%d-%m-%Y %H:%M")
    out = [tebal, "MEDISKES".center(LEBAR), "Sistem Farmasi & Obat Klinik".center(LEBAR), tebal,
           f"No     : {trx['no_transaksi']}", f"Waktu  : {waktu}"]
    out += _bungkus(f"Pasien : {trx['nama_pasien']}")
    out += _bungkus(f"Dokter : {trx['nama_dokter']}")
    out.append(garis)
    for it in items:
        out += _bungkus(f"{it['nama_obat']} {it['dosis']}")
        out.append(_kiri_kanan(f"  {it['jumlah']} {it['satuan']} x {rupiah(it['harga_jual'])}",
                               rupiah(it["subtotal"])))
        out.append(f"  Batch {it['nomor_batch']} | ED {it['tanggal_expired']}")
    out += [garis, _kiri_kanan("TOTAL", rupiah(trx["total"])), tebal,
            "Semoga lekas sembuh".center(LEBAR), "", ""]

    out.append("- - - - gunting untuk etiket obat - - - -".center(LEBAR))
    # Satu etiket per obat + aturan pakai, walaupun diambil dari beberapa batch.
    etiket: dict[tuple, dict] = {}
    for it in items:
        k = (it["nama_obat"], it["dosis"], it["bentuk_sediaan"], it["satuan"], it["signa"])
        if k not in etiket:
            etiket[k] = dict(it)
        else:
            etiket[k]["jumlah"] += it["jumlah"]
            etiket[k]["tanggal_expired"] = min(etiket[k]["tanggal_expired"], it["tanggal_expired"])
    for it in etiket.values():
        luar = it["bentuk_sediaan"] in ("Salep", "Injeksi")
        jenis = "ETIKET BIRU - OBAT LUAR" if luar else "ETIKET PUTIH - OBAT DALAM"
        if it["bentuk_sediaan"] == "Injeksi":
            jenis = "ETIKET BIRU - INJEKSI"
        out += ["", "+" + "-" * (LEBAR - 2) + "+", jenis.center(LEBAR), "KLINIK - MEDISKES".center(LEBAR),
                f"Tgl    : {waktu[:10]}"]
        out += _bungkus(f"Pasien : {trx['nama_pasien']}")
        out += _bungkus(f"Obat   : {it['nama_obat']} {it['dosis']}")
        out.append(f"Jumlah : {it['jumlah']} {it['satuan']}   ED: {it['tanggal_expired']}")
        out.append("")
        out += [b.center(LEBAR).rstrip() for b in _bungkus(it["signa"].upper())]
        if it["bentuk_sediaan"] == "Sirup":
            out.append("Kocok dahulu sebelum diminum".center(LEBAR))
        out.append("+" + "-" * (LEBAR - 2) + "+")
    return "\n".join(out) + "\n"


def simpan_struk(trx: dict, items: list[dict]) -> Path:
    folder = DATA_DIR / "struk"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{trx['no_transaksi']}.txt"
    path.write_text(teks_struk(trx, items), encoding="utf-8")
    return path


def simpan_struk_pdf(trx: dict, items: list[dict]) -> Path:
    """Simpan struk dan etiket sebagai PDF siap dibuka atau dicetak."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.pdfgen import canvas

    folder = DATA_DIR / "struk"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{trx['no_transaksi']}.pdf"
    pdf = canvas.Canvas(str(path), pagesize=A4)
    lebar, tinggi = A4
    x0, y = 42, tinggi - 42
    font = "Courier"
    pdf.setFont(font, 9)
    jarak = 11
    for baris in teks_struk(trx, items).splitlines():
        if y < 42:
            pdf.showPage()
            pdf.setFont(font, 9)
            y = tinggi - 42
        if stringWidth(baris, font, 9) > lebar - 84:
            baris = baris[:max(1, int((lebar - 84) / 5.4))]
        pdf.drawString(x0, y, baris)
        y -= jarak
    pdf.save()
    return path


def buka_file(path: Path) -> bool:
    """Membuka file dengan aplikasi bawaan OS. False bila tidak bisa."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            cmd = "open" if sys.platform == "darwin" else "xdg-open"
            subprocess.Popen([cmd, str(path)])
        return True
    except OSError:
        return False


# ---------------------------------------------------------------- Ekspor Excel
def ekspor_excel(db, path: str, bulan: str) -> None:
    """bulan berformat YYYY-MM. Lembar: stok terkini, transaksi, item, mutasi."""
    import pandas as pd
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    stok = pd.DataFrame(
        [[o["kode_obat"], o["nama_obat"], o["golongan"], o["bentuk_sediaan"], o["dosis"],
          o["nomor_batch"], date.fromisoformat(o["tanggal_expired"]), o["stok"], o["satuan"],
          o["harga_beli"], o["harga_jual"], o["stok"] * o["harga_beli"],
          status_obat(o["stok"], o["tanggal_expired"])[0]] for o in db.daftar_obat()],
        columns=["Kode", "Nama Obat", "Golongan", "Sediaan", "Dosis", "Batch", "Tgl Expired", "Stok",
                 "Satuan", "Harga Beli", "Harga Jual", "Nilai Stok (Beli)", "Status"])
    trx = pd.DataFrame(
        [[t["no_transaksi"], datetime.fromisoformat(t["waktu"]), t["nama_pasien"], t["nama_dokter"],
          t["total"]] for t in db.transaksi_bulan(bulan)],
        columns=["No Transaksi", "Waktu", "Pasien", "Dokter", "Total"])
    item = pd.DataFrame(
        [[i["no_transaksi"], i["nama_obat"], i["dosis"], i["nomor_batch"], i["jumlah"], i["satuan"],
          i["harga_jual"], i["subtotal"], i["signa"]] for i in db.item_bulan(bulan)],
        columns=["No Transaksi", "Nama Obat", "Dosis", "Batch", "Jumlah", "Satuan", "Harga Jual",
                 "Subtotal", "Aturan Pakai"])
    mutasi = pd.DataFrame(
        [[datetime.fromisoformat(m["waktu"]), m["jenis"], m["kode_obat"], m["nama_obat"], m["nomor_batch"],
          m["jumlah"], m["stok_sesudah"], m["keterangan"]] for m in db.daftar_mutasi(bulan=bulan)],
        columns=["Waktu", "Jenis", "Kode", "Nama Obat", "Batch", "Jumlah", "Stok Sesudah", "Keterangan"])

    lembar = {"Stok Terkini": stok, f"Transaksi {bulan}": trx,
              f"Item {bulan}": item, f"Mutasi {bulan}": mutasi}
    uang = {"Harga Beli", "Harga Jual", "Nilai Stok (Beli)", "Total", "Subtotal"}
    try:
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            for nama, df in lembar.items():
                df.to_excel(writer, sheet_name=nama, index=False)
                ws = writer.sheets[nama]
                ws.freeze_panes = "A2"
                ws.auto_filter.ref = ws.dimensions
                for idx, kolom in enumerate(df.columns, 1):
                    huruf = get_column_letter(idx)
                    kepala = ws.cell(1, idx)
                    kepala.font = Font(bold=True, color="FFFFFF")
                    kepala.fill = PatternFill("solid", fgColor="1A4E8A")
                    kepala.alignment = Alignment(vertical="center")
                    terpanjang = max([len(str(kolom))] + [len(str(v)) for v in df[kolom]])
                    ws.column_dimensions[huruf].width = min(terpanjang + 4, 45)
                    for sel in ws[huruf][1:]:
                        # Teks yang diawali "=" harus tetap teks, bukan rumus.
                        if isinstance(sel.value, str):
                            sel.data_type = "s"
                        if kolom in uang:
                            sel.number_format = '"Rp" #,##0'
                        elif kolom == "Waktu":
                            sel.number_format = "yyyy-mm-dd hh:mm"
                        elif kolom == "Tgl Expired":
                            sel.number_format = "yyyy-mm-dd"
    except PermissionError:
        raise MediskesError("File tidak bisa disimpan. Tutup dulu file tersebut di Excel, lalu coba lagi.")
    except OSError as e:
        raise MediskesError(f"File tidak bisa disimpan: {e.strerror or e}")
