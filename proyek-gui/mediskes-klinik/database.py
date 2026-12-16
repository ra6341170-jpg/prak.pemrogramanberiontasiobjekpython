"""Lapisan data SQLite Mediskes (tanpa ketergantungan GUI)."""

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
import shutil

from utils import (BATAS_EXPIRED, BATAS_STOK, BENTUK, DATA_DIR, GOLONGAN, SATUAN, MediskesError,
                   kunci_produk, parse_angka, parse_tanggal, sisa_hari)

SKEMA = """
CREATE TABLE IF NOT EXISTS obat (
    id_obat INTEGER PRIMARY KEY AUTOINCREMENT,
    kode_obat TEXT NOT NULL,
    nama_obat TEXT NOT NULL,
    golongan TEXT NOT NULL,
    bentuk_sediaan TEXT NOT NULL,
    dosis TEXT NOT NULL,
    nomor_batch TEXT NOT NULL,
    tanggal_expired TEXT NOT NULL,
    stok INTEGER NOT NULL CHECK (stok >= 0),
    satuan TEXT NOT NULL,
    harga_beli INTEGER NOT NULL CHECK (harga_beli >= 0),
    harga_jual INTEGER NOT NULL CHECK (harga_jual >= 0),
    aktif INTEGER NOT NULL DEFAULT 1          -- 0 = dihapus (riwayat tetap utuh)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_obat_batch
    ON obat (kode_obat COLLATE NOCASE, nomor_batch COLLATE NOCASE) WHERE aktif = 1;
CREATE TABLE IF NOT EXISTS transaksi (
    id_transaksi INTEGER PRIMARY KEY AUTOINCREMENT,
    no_transaksi TEXT UNIQUE,
    waktu TEXT NOT NULL,
    nama_pasien TEXT NOT NULL,
    nama_dokter TEXT NOT NULL,
    total INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'AKTIF',
    waktu_batal TEXT,
    alasan_batal TEXT
);
CREATE TABLE IF NOT EXISTS transaksi_item (
    id_item INTEGER PRIMARY KEY AUTOINCREMENT,
    id_transaksi INTEGER NOT NULL REFERENCES transaksi,
    id_obat INTEGER NOT NULL REFERENCES obat,
    nama_obat TEXT, dosis TEXT, bentuk_sediaan TEXT, satuan TEXT,
    nomor_batch TEXT, tanggal_expired TEXT,
    jumlah INTEGER, harga_beli INTEGER, harga_jual INTEGER, subtotal INTEGER, signa TEXT
);
CREATE TABLE IF NOT EXISTS mutasi (
    id_mutasi INTEGER PRIMARY KEY AUTOINCREMENT,
    waktu TEXT NOT NULL,
    jenis TEXT NOT NULL,                      -- MASUK | KELUAR | KOREKSI | PEMUSNAHAN
    id_obat INTEGER NOT NULL REFERENCES obat,
    kode_obat TEXT, nama_obat TEXT, dosis TEXT, nomor_batch TEXT,
    jumlah INTEGER NOT NULL,                  -- positif = bertambah, negatif = berkurang
    stok_sesudah INTEGER NOT NULL,
    keterangan TEXT,
    no_transaksi TEXT
);
"""

KOLOM_OBAT = ["kode_obat", "nama_obat", "golongan", "bentuk_sediaan", "dosis", "nomor_batch",
              "tanggal_expired", "stok", "satuan", "harga_beli", "harga_jual"]


def _sekarang() -> str:
    return datetime.now().isoformat(sep=" ", timespec="seconds")


class Database:
    def __init__(self, path: Path | str | None = None, seed: bool = True):
        path = Path(path) if path else DATA_DIR / "mediskes.db"
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        baru = not self.path.exists() or self.path.stat().st_size == 0
        self._buka_koneksi()
        self.conn.executescript(SKEMA)
        self._migrasi()
        if baru and seed:
            seed_dummy_data(self)
        if seed and self.path == DATA_DIR / "mediskes.db":
            self.backup_otomatis()

    def _buka_koneksi(self):
        """Buka koneksi dengan timeout dan mode WAL untuk mencegah lock sesaat."""
        self.conn = sqlite3.connect(self.path, isolation_level=None, timeout=10)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA busy_timeout = 10000")
        try:
            self.conn.execute("PRAGMA journal_mode = WAL")
        except sqlite3.DatabaseError:
            pass

    def _migrasi(self):
        kolom = {r["name"] for r in self.conn.execute("PRAGMA table_info(transaksi)").fetchall()}
        for nama, definisi in (
            ("status", "TEXT NOT NULL DEFAULT 'AKTIF'"),
            ("waktu_batal", "TEXT"),
            ("alasan_batal", "TEXT"),
        ):
            if nama not in kolom:
                self.conn.execute(f"ALTER TABLE transaksi ADD COLUMN {nama} {definisi}")

    def close(self):
        self.conn.close()

    def backup_otomatis(self) -> Path:
        folder = DATA_DIR / "backups"
        folder.mkdir(parents=True, exist_ok=True)
        nama = f"mediskes-{date.today().isoformat()}.db"
        tujuan = folder / nama
        if not tujuan.exists():
            cadangan = sqlite3.connect(tujuan)
            self.conn.backup(cadangan)
            cadangan.close()
        return tujuan

    def buat_backup(self, tujuan: Path | str) -> Path:
        tujuan = Path(tujuan)
        tujuan.parent.mkdir(parents=True, exist_ok=True)
        cadangan = sqlite3.connect(tujuan)
        try:
            self.conn.backup(cadangan)
        finally:
            cadangan.close()
        return tujuan

    def daftar_backup(self) -> list[Path]:
        folder = DATA_DIR / "backups"
        if not folder.exists():
            return []
        return sorted(folder.glob("mediskes-*.db"), key=lambda p: p.stat().st_mtime, reverse=True)

    def pulihkan_backup(self, sumber: Path | str) -> None:
        sumber = Path(sumber)
        if not sumber.is_file():
            raise MediskesError("File backup tidak ditemukan.")
        try:
            cek = sqlite3.connect(sumber)
            try:
                hasil = cek.execute("PRAGMA quick_check").fetchone()
            finally:
                cek.close()
            if not hasil or hasil[0] != "ok":
                raise MediskesError("File backup tidak valid.")
        except sqlite3.DatabaseError:
            raise MediskesError("File backup bukan database SQLite yang valid.")

        self.conn.execute("PRAGMA wal_checkpoint(FULL)")
        self.close()
        for sisi in (Path(str(self.path) + "-wal"), Path(str(self.path) + "-shm")):
            if sisi.exists():
                sisi.unlink()
        temp = self.path.with_suffix(".restore.db")
        shutil.copy2(sumber, temp)
        temp.replace(self.path)
        self._buka_koneksi()

    @contextmanager
    def _tulis(self):
        """Semua perubahan atomik: berhasil seluruhnya atau dibatalkan seluruhnya."""
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield self.conn
            self.conn.execute("COMMIT")
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise

    def _query(self, sql, params=()) -> list[dict]:
        return [dict(r) for r in self.conn.execute(sql, params)]

    def _mutasi(self, obat: dict, jenis, jumlah, stok_sesudah, ket, no_trx=None, waktu=None):
        self.conn.execute(
            "INSERT INTO mutasi (waktu, jenis, id_obat, kode_obat, nama_obat, dosis, nomor_batch, "
            "jumlah, stok_sesudah, keterangan, no_transaksi) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (waktu or _sekarang(), jenis, obat["id_obat"], obat["kode_obat"], obat["nama_obat"],
             obat["dosis"], obat["nomor_batch"], jumlah, stok_sesudah, ket, no_trx))

    # ------------------------------------------------------------ Master obat
    def daftar_obat(self, cari: str = "", golongan: str | None = None) -> list[dict]:
        rows = self._query("SELECT * FROM obat WHERE aktif = 1 "
                           "ORDER BY nama_obat COLLATE NOCASE, tanggal_expired, id_obat")
        kata = cari.casefold().strip()
        return [o for o in rows
                if (not golongan or o["golongan"] == golongan)
                and (not kata or kata in " ".join(
                    (o["kode_obat"], o["nama_obat"], o["dosis"], o["nomor_batch"],
                     o["bentuk_sediaan"])).casefold())]

    def ambil_obat(self, id_obat: int) -> dict:
        rows = self._query("SELECT * FROM obat WHERE id_obat = ? AND aktif = 1", (id_obat,))
        if not rows:
            raise MediskesError("Data obat tidak ditemukan. Muat ulang halaman.")
        return rows[0]

    def kode_berikutnya(self) -> str:
        angka = [int(r["kode_obat"][4:]) for r in self._query("SELECT kode_obat FROM obat")
                 if r["kode_obat"].startswith("OBT-") and r["kode_obat"][4:].isdigit()]
        return f"OBT-{max(angka, default=0) + 1:03d}"

    @staticmethod
    def validasi(data: dict) -> dict:
        label = {"kode_obat": "Kode obat", "nama_obat": "Nama obat", "dosis": "Dosis",
                 "nomor_batch": "Nomor batch"}
        bersih = {k: " ".join(str(data.get(k, "")).split()) for k in KOLOM_OBAT}
        for k, nama in label.items():
            if not bersih[k]:
                raise MediskesError(f"{nama} wajib diisi.")
        for k, pilihan, nama in (("golongan", GOLONGAN, "Golongan"),
                                 ("bentuk_sediaan", BENTUK, "Bentuk sediaan"),
                                 ("satuan", SATUAN, "Satuan")):
            if bersih[k] not in pilihan:
                raise MediskesError(f"{nama} harus dipilih dari daftar.")
        bersih["tanggal_expired"] = parse_tanggal(bersih["tanggal_expired"]).isoformat()
        bersih["stok"] = parse_angka(bersih["stok"], "Stok")
        bersih["harga_beli"] = parse_angka(bersih["harga_beli"], "Harga beli")
        bersih["harga_jual"] = parse_angka(bersih["harga_jual"], "Harga jual")
        return bersih

    def simpan_obat(self, data: dict, id_obat: int | None = None) -> int:
        """Tambah (id_obat None) atau ubah satu batch obat."""
        d = self.validasi(data)
        try:
            with self._tulis() as c:
                if id_obat is None:
                    cur = c.execute(f"INSERT INTO obat ({','.join(KOLOM_OBAT)}) VALUES "
                                    f"({','.join('?' * len(KOLOM_OBAT))})", [d[k] for k in KOLOM_OBAT])
                    id_obat = cur.lastrowid
                    if d["stok"]:
                        self._mutasi({**d, "id_obat": id_obat}, "MASUK", d["stok"], d["stok"],
                                     "Stok awal batch baru")
                else:
                    lama = self.ambil_obat(id_obat)
                    c.execute(f"UPDATE obat SET {','.join(k + '=?' for k in KOLOM_OBAT)} WHERE id_obat=?",
                              [d[k] for k in KOLOM_OBAT] + [id_obat])
                    selisih = d["stok"] - lama["stok"]
                    if selisih:
                        self._mutasi({**d, "id_obat": id_obat}, "KOREKSI", selisih, d["stok"],
                                     "Koreksi stok lewat ubah data")
        except sqlite3.IntegrityError:
            raise MediskesError(f"Batch {d['nomor_batch']} untuk kode {d['kode_obat']} sudah terdaftar.")
        return id_obat

    def restock(self, id_obat: int, jumlah, keterangan: str = ""):
        jumlah = parse_angka(jumlah, "Jumlah restock", 1)
        with self._tulis() as c:
            o = self.ambil_obat(id_obat)
            if sisa_hari(o["tanggal_expired"]) < 0:
                raise MediskesError("Batch ini sudah kedaluwarsa. Tambahkan barang masuk sebagai batch baru.")
            c.execute("UPDATE obat SET stok = stok + ? WHERE id_obat = ?", (jumlah, id_obat))
            self._mutasi(o, "MASUK", jumlah, o["stok"] + jumlah, keterangan.strip() or "Restock")

    def musnahkan(self, id_obat: int):
        """Menarik seluruh stok batch (kedaluwarsa/rusak/retur)."""
        with self._tulis() as c:
            o = self.ambil_obat(id_obat)
            if o["stok"] == 0:
                raise MediskesError("Stok batch ini sudah kosong.")
            c.execute("UPDATE obat SET stok = 0 WHERE id_obat = ?", (id_obat,))
            self._mutasi(o, "PEMUSNAHAN", -o["stok"], 0, "Ditarik dari rak")

    def hapus_obat(self, id_obat: int):
        with self._tulis() as c:
            o = self.ambil_obat(id_obat)
            if o["stok"]:
                self._mutasi(o, "KOREKSI", -o["stok"], 0, "Data batch dihapus")
            c.execute("UPDATE obat SET aktif = 0, stok = 0 WHERE id_obat = ?", (id_obat,))

    # ------------------------------------------------------------ FEFO & resep
    def daftar_produk(self, cari: str = "") -> list[dict]:
        """Batch digabung per obat. 'tersedia' hanya menghitung batch yang belum kedaluwarsa.

        Obat yang stoknya habis total tetap dicantumkan agar muncul di daftar restock.
        """
        grup: dict[tuple, list[dict]] = {}
        for o in self.daftar_obat():
            grup.setdefault(kunci_produk(o), []).append(o)
        hasil = []
        for kunci, batch in grup.items():
            batch.sort(key=lambda o: (o["tanggal_expired"], o["id_obat"]))  # urutan FEFO
            layak = [o for o in batch if o["stok"] > 0 and sisa_hari(o["tanggal_expired"]) >= 0]
            basi = [o for o in batch if o["stok"] > 0 and sisa_hari(o["tanggal_expired"]) < 0]
            p = {"kunci": kunci, "nama_obat": batch[0]["nama_obat"], "dosis": batch[0]["dosis"],
                 "bentuk_sediaan": batch[0]["bentuk_sediaan"], "satuan": batch[0]["satuan"],
                 "golongan": batch[0]["golongan"], "batch": layak, "batch_expired": basi,
                 "tersedia": sum(o["stok"] for o in layak)}
            if cari.casefold().strip() in f"{p['nama_obat']} {p['dosis']}".casefold():
                hasil.append(p)
        return sorted(hasil, key=lambda p: (p["nama_obat"].casefold(), p["dosis"]))

    def alokasi_fefo(self, kunci: tuple, jumlah) -> list[tuple[dict, int]]:
        """Membagi permintaan ke batch dengan tanggal expired terdekat lebih dulu."""
        jumlah = parse_angka(jumlah, "Jumlah", 1)
        produk = next((p for p in self.daftar_produk() if p["kunci"] == tuple(kunci)), None)
        if not produk:
            raise MediskesError("Obat tidak ditemukan.")
        nama = f"{produk['nama_obat']} {produk['dosis']}"
        if not produk["batch"]:
            if produk["batch_expired"]:
                raise MediskesError(f"Transaksi ditolak: seluruh stok {nama} sudah KEDALUWARSA. "
                                    "Tarik dari rak dan lakukan restock.")
            raise MediskesError(f"Stok {nama} habis.")
        if jumlah > produk["tersedia"]:
            raise MediskesError(f"Stok {nama} tidak cukup. Tersedia {produk['tersedia']} {produk['satuan']} "
                                "(batch kedaluwarsa tidak dihitung).")
        hasil, sisa = [], jumlah
        for o in produk["batch"]:
            ambil = min(sisa, o["stok"])
            hasil.append((o, ambil))
            sisa -= ambil
            if not sisa:
                break
        return hasil

    def proses_resep(self, pasien: str, dokter: str, keranjang: list[dict], waktu: str | None = None):
        """keranjang: [{'kunci', 'jumlah', 'signa'}]. Mengembalikan (transaksi, item)."""
        pasien, dokter = " ".join(pasien.split()), " ".join(dokter.split())
        if not pasien:
            raise MediskesError("Nama pasien wajib diisi.")
        if not dokter:
            raise MediskesError("Nama dokter pemeriksa wajib diisi.")
        if not keranjang:
            raise MediskesError("Keranjang masih kosong. Tambahkan obat terlebih dahulu.")
        waktu = waktu or _sekarang()
        with self._tulis() as c:
            idt = c.execute("INSERT INTO transaksi (waktu, nama_pasien, nama_dokter, total) "
                            "VALUES (?,?,?,0)", (waktu, pasien, dokter)).lastrowid
            no = f"TRX-{waktu[:10].replace('-', '')}-{idt:04d}"
            total = 0
            for baris in keranjang:
                signa = " ".join(baris.get("signa", "").split())
                if not signa:
                    raise MediskesError("Aturan pakai (signa) wajib diisi untuk setiap obat.")
                # Dihitung ulang di dalam transaksi supaya memakai stok paling baru.
                for o, qty in self.alokasi_fefo(baris["kunci"], baris["jumlah"]):
                    subtotal = qty * o["harga_jual"]
                    total += subtotal
                    cur = c.execute(
                        "UPDATE obat SET stok = stok - ? WHERE id_obat = ? AND stok >= ?",
                        (qty, o["id_obat"], qty))
                    if cur.rowcount != 1:
                        raise MediskesError("Stok berubah saat transaksi diproses. Silakan ulangi.")
                    c.execute("INSERT INTO transaksi_item (id_transaksi, id_obat, nama_obat, dosis, "
                              "bentuk_sediaan, satuan, nomor_batch, tanggal_expired, jumlah, harga_beli, "
                              "harga_jual, subtotal, signa) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                              (idt, o["id_obat"], o["nama_obat"], o["dosis"], o["bentuk_sediaan"],
                               o["satuan"], o["nomor_batch"], o["tanggal_expired"], qty, o["harga_beli"],
                               o["harga_jual"], subtotal, signa))
                    self._mutasi(o, "KELUAR", -qty, o["stok"] - qty, f"Resep: {pasien}", no, waktu)
            c.execute("UPDATE transaksi SET no_transaksi = ?, total = ? WHERE id_transaksi = ?",
                      (no, total, idt))
        return self.ambil_transaksi(no)

    def ambil_transaksi(self, no_transaksi: str):
        trx = self._query("SELECT * FROM transaksi WHERE no_transaksi = ?", (no_transaksi,))
        if not trx:
            raise MediskesError("Transaksi tidak ditemukan.")
        items = self._query("SELECT * FROM transaksi_item WHERE id_transaksi = ? ORDER BY id_item",
                            (trx[0]["id_transaksi"],))
        return trx[0], items

    def batalkan_transaksi(self, no_transaksi: str, alasan: str = "") -> dict:
        """Pembatalan atomik: mengembalikan stok ke batch asal dan mencatat mutasi."""
        alasan = " ".join(alasan.split())
        if not alasan:
            raise MediskesError("Alasan pembatalan wajib diisi.")
        with self._tulis() as c:
            trx = c.execute("SELECT * FROM transaksi WHERE no_transaksi = ?", (no_transaksi,)).fetchone()
            if not trx:
                raise MediskesError("Transaksi tidak ditemukan.")
            if trx["status"] == "BATAL":
                raise MediskesError("Transaksi ini sudah dibatalkan.")
            items = c.execute(
                "SELECT * FROM transaksi_item WHERE id_transaksi = ? ORDER BY id_item",
                (trx["id_transaksi"],)).fetchall()
            waktu = _sekarang()
            for item in items:
                obat = c.execute("SELECT * FROM obat WHERE id_obat = ?", (item["id_obat"],)).fetchone()
                if not obat:
                    raise MediskesError("Batch transaksi tidak ditemukan.")
                stok_baru = obat["stok"] + item["jumlah"]
                c.execute("UPDATE obat SET stok = ?, aktif = 1 WHERE id_obat = ?", 
                          (stok_baru, obat["id_obat"]))
                data = dict(obat)
                data["stok"] = stok_baru
                self._mutasi(data, "KEMBALIAN", item["jumlah"], stok_baru,
                             f"Pembatalan {no_transaksi}: {alasan}", no_transaksi, waktu)
            c.execute(
                "UPDATE transaksi SET status = 'BATAL', waktu_batal = ?, alasan_batal = ? "
                "WHERE id_transaksi = ?",
                (waktu, alasan, trx["id_transaksi"]))
        trx_baru, _ = self.ambil_transaksi(no_transaksi)
        return trx_baru

    # ------------------------------------------------------------ Laporan
    def daftar_mutasi(self, jenis: str | None = None, bulan: str | None = None, cari: str = ""):
        rows = self._query("SELECT * FROM mutasi ORDER BY waktu DESC, id_mutasi DESC")
        kata = cari.casefold().strip()
        return [m for m in rows
                if (not jenis or m["jenis"] == jenis)
                and (not bulan or m["waktu"].startswith(bulan))
                and (not kata or kata in f"{m['kode_obat']} {m['nama_obat']} {m['nomor_batch']} "
                                         f"{m['keterangan']} {m['no_transaksi']}".casefold())]

    def daftar_bulan(self) -> list[str]:
        bulan = {r["b"] for r in self._query("SELECT DISTINCT substr(waktu,1,7) b FROM mutasi")}
        return sorted(bulan | {date.today().strftime("%Y-%m")}, reverse=True)

    def transaksi_bulan(self, bulan: str):
        return self._query(
            "SELECT * FROM transaksi WHERE substr(waktu,1,7) = ? AND status = 'AKTIF' ORDER BY waktu",
            (bulan,))

    def item_bulan(self, bulan: str):
        return self._query("SELECT t.no_transaksi, i.* FROM transaksi_item i JOIN transaksi t "
                           "USING (id_transaksi) WHERE substr(t.waktu,1,7) = ? "
                           "AND t.status = 'AKTIF' ORDER BY i.id_item", (bulan,))

    # ------------------------------------------------------------ Beranda
    def ringkasan_hari(self) -> dict:
        hari = date.today().isoformat()
        trx = self._query("SELECT COUNT(*) n, COALESCE(SUM(total),0) total FROM transaksi "
                          "WHERE substr(waktu,1,10) = ? AND status = 'AKTIF'", (hari,))[0]
        unit = self._query("SELECT COALESCE(SUM(i.jumlah),0) n FROM transaksi_item i JOIN transaksi t "
                           "USING (id_transaksi) WHERE substr(t.waktu,1,10) = ? "
                           "AND t.status = 'AKTIF'", (hari,))[0]["n"]
        return {"transaksi": trx["n"], "pendapatan": trx["total"], "unit": unit}

    def transaksi_terakhir(self, n: int = 8) -> list[dict]:
        return self._query(
            "SELECT * FROM transaksi WHERE status = 'AKTIF' "
            "ORDER BY waktu DESC, id_transaksi DESC LIMIT ?", (n,))

    # ------------------------------------------------------------ Dashboard
    def ringkasan(self) -> dict:
        produk = self.daftar_produk()
        obat = self.daftar_obat()
        return {
            "jenis": len(produk),
            "stok": sum(o["stok"] for o in obat),
            "menipis": sum(p["tersedia"] < BATAS_STOK for p in produk),
            "expired": sum(o["stok"] > 0 and sisa_hari(o["tanggal_expired"]) < BATAS_EXPIRED for o in obat),
        }

    def top_keluar(self, n: int = 5) -> list[tuple[str, int]]:
        """Obat dengan pengeluaran resep terbanyak (seluruh periode)."""
        rows = self._query(
            "SELECT i.nama_obat, i.dosis, i.bentuk_sediaan, i.satuan, SUM(i.jumlah) total "
            "FROM transaksi_item i JOIN transaksi t USING (id_transaksi) "
            "WHERE t.status = 'AKTIF' "
            "GROUP BY lower(i.nama_obat), replace(lower(i.dosis),' ',''), "
            "i.bentuk_sediaan, i.satuan ORDER BY total DESC, i.nama_obat LIMIT ?", (n,))
        return [(f"{r['nama_obat']} {r['dosis']}", r["total"]) for r in rows]

    def prioritas(self) -> list[dict]:
        """Urutan: kedaluwarsa, mendekati kedaluwarsa, lalu perlu restock."""
        hasil = []
        for o in self.daftar_obat():
            hari = sisa_hari(o["tanggal_expired"])
            if o["stok"] <= 0 or hari >= BATAS_EXPIRED:
                continue
            hasil.append({
                "urut": (0 if hari < 0 else 1, hari),
                "tindakan": "Tarik dari rak" if hari < 0 else "Keluarkan dulu / retur",
                "obat": f"{o['nama_obat']} {o['dosis']}", "batch": o["nomor_batch"],
                "detail": f"Lewat {-hari} hari" if hari < 0 else f"ED {hari} hari lagi",
                "level": "bahaya" if hari < 0 else "waspada", "id_obat": o["id_obat"]})
        for p in self.daftar_produk():
            if p["tersedia"] < BATAS_STOK:
                habis = p["tersedia"] == 0
                hasil.append({
                    "urut": (0 if habis else 2, p["tersedia"]), "tindakan": "Restock",
                    "obat": f"{p['nama_obat']} {p['dosis']}", "batch": "Semua batch",
                    "detail": f"Sisa {p['tersedia']} {p['satuan']}",
                    "level": "bahaya" if habis else "waspada", "id_obat": None})
        return sorted(hasil, key=lambda h: h["urut"])


# ---------------------------------------------------------------- Data contoh
def seed_dummy_data(db: Database):
    """10 obat umum klinik (Paracetamol memiliki 2 batch untuk uji FEFO) + riwayat contoh.

    Tanggal expired dihitung relatif terhadap hari ini agar alert selalu bisa diuji.
    """
    if db.daftar_obat():
        return
    ed = lambda hari: (date.today() + timedelta(days=hari)).isoformat()
    data = [
        # kode, nama, golongan, sediaan, dosis, batch, ED, stok, satuan, beli, jual
        ("OBT-001", "Paracetamol", "Obat Bebas", "Tablet", "500 mg", "PCT2401", ed(150), 40, "Strip", 3000, 5000),
        ("OBT-001", "Paracetamol", "Obat Bebas", "Tablet", "500 mg", "PCT2502", ed(540), 100, "Strip", 3200, 5000),
        ("OBT-002", "Amoxicillin", "Obat Keras", "Kapsul", "500 mg", "AMX2312", ed(28), 36, "Strip", 4500, 7500),
        ("OBT-003", "Antasida DOEN", "Obat Bebas", "Tablet", "200 mg", "ANT2405", ed(420), 55, "Strip", 2500, 4000),
        ("OBT-004", "Cetirizine", "Obat Keras", "Tablet", "10 mg", "CTZ2408", ed(380), 48, "Strip", 3500, 6000),
        ("OBT-005", "CTM", "Bebas Terbatas", "Tablet", "4 mg", "CTM2403", ed(300), 9, "Strip", 1500, 3000),
        ("OBT-006", "OBH Sirup", "Bebas Terbatas", "Sirup", "100 mL", "OBH2407", ed(260), 32, "Botol", 9000, 14000),
        ("OBT-007", "Vitamin C", "Vitamin/Suplemen", "Tablet", "500 mg", "VTC2501", ed(600), 80, "Strip", 4000, 6500),
        ("OBT-008", "Gentamicin Salep", "Obat Keras", "Salep", "0,1% 5 g", "GTM2206", ed(-12), 7, "Tube", 3500, 6000),
        ("OBT-009", "Ibuprofen", "Bebas Terbatas", "Tablet", "200 mg", "IBU2404", ed(330), 60, "Strip", 3000, 5500),
        ("OBT-010", "Dexamethasone Injeksi", "Obat Keras", "Injeksi", "5 mg/mL", "DXM2409", ed(210), 18, "Box", 45000, 62000),
    ]
    for baris in data:
        db.simpan_obat(dict(zip(KOLOM_OBAT, baris)))
    # Stok awal dibuat lebih lama daripada resep contoh agar urutan riwayat masuk akal.
    db.conn.execute("UPDATE mutasi SET waktu = ?",
                    ((datetime.now() - timedelta(hours=1)).isoformat(sep=" ", timespec="seconds"),))

    # Riwayat resep contoh supaya grafik dashboard langsung terisi.
    produk = {p["nama_obat"]: p["kunci"] for p in db.daftar_produk()}
    contoh = [("Paracetamol", 18, "3 x 1 Tablet Sesudah Makan"), ("Vitamin C", 12, "1 x 1 Tablet Sesudah Makan"),
              ("Amoxicillin", 9, "3 x 1 Kapsul Sesudah Makan, habiskan"),
              ("Antasida DOEN", 7, "3 x 1 Tablet Sebelum Makan, dikunyah"),
              ("Cetirizine", 5, "1 x 1 Tablet Malam Hari"), ("OBH Sirup", 3, "3 x 1 Sendok Takar Sesudah Makan")]
    for i, (nama, qty, signa) in enumerate(contoh):
        waktu = (datetime.now() - timedelta(minutes=5 * (len(contoh) - i))).isoformat(sep=" ", timespec="seconds")
        db.proses_resep(f"Pasien Contoh {i + 1}", "dr. Contoh",
                        [{"kunci": produk[nama], "jumlah": qty, "signa": signa}], waktu=waktu)
