"""
database.py

Handles all SQLite database initialization, product seeding, and CRUD operations
for the Gramedia Desktop App.
"""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from datetime import datetime
from typing import Optional


class DatabaseManager:
    def __init__(self, db_path: Optional[str] = None) -> None:
        """Create a SQLite connection to the given database file."""
        if db_path is None:
            db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gramedia.db")
        self._db_path = db_path
        self._conn = None
        self._connect()

    def _connect(self) -> None:
        """Establish connection, handling corrupt/missing DB by recreating it."""
        try:
            self._conn = sqlite3.connect(self._db_path)
            self._conn.row_factory = sqlite3.Row
            integrity = self._conn.execute("PRAGMA integrity_check").fetchone()
            if integrity is not None and integrity[0] != "ok":
                raise sqlite3.DatabaseError("Database integrity check failed")
        except sqlite3.OperationalError:
            # Terkunci / tidak bisa diakses BUKAN berarti rusak: jangan sentuh datanya.
            raise
        except sqlite3.DatabaseError:
            try:
                if self._conn:
                    self._conn.close()
            except Exception:
                pass
            try:
                if self._db_path != ":memory:" and os.path.exists(self._db_path):
                    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                    os.replace(self._db_path, f"{self._db_path}.rusak-{stamp}")
            except OSError:
                pass
            self._conn = sqlite3.connect(self._db_path)
            self._conn.row_factory = sqlite3.Row

    def close(self) -> None:
        """Close the database connection."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def init_db(self) -> None:
        """Create tables if they do not exist, migrate columns, and seed products."""
        cursor = self._conn.cursor()

        cursor.executescript("""
            CREATE TABLE IF NOT EXISTS products (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                name              TEXT    NOT NULL,
                author_brand      TEXT    NOT NULL,
                category          TEXT    NOT NULL,
                original_price    INTEGER NOT NULL,
                discounted_price  INTEGER NOT NULL,
                discount_percent  INTEGER NOT NULL DEFAULT 0,
                rating            REAL    NOT NULL DEFAULT 0.0,
                total_sold        INTEGER NOT NULL DEFAULT 0,
                description       TEXT    NOT NULL DEFAULT '',
                stock             INTEGER NOT NULL DEFAULT 0,
                placeholder_color TEXT    NOT NULL DEFAULT '#CCCCCC'
            );

            CREATE TABLE IF NOT EXISTS orders (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id         INTEGER,
                buyer_name      TEXT    NOT NULL,
                address         TEXT    NOT NULL,
                phone           TEXT    NOT NULL DEFAULT '',
                city            TEXT    NOT NULL DEFAULT '',
                postal_code     TEXT    NOT NULL DEFAULT '',
                courier         TEXT    NOT NULL,
                payment_method  TEXT    NOT NULL,
                shipping_cost   INTEGER NOT NULL,
                total_discount  INTEGER NOT NULL,
                total_payment   INTEGER NOT NULL,
                created_at      TEXT    NOT NULL,
                items_json      TEXT    NOT NULL,
                status          TEXT    NOT NULL DEFAULT 'Selesai'
            );
        """)

        # Migrasi aman jika database lama belum punya kolom user_id
        order_cols = {
            row["name"] for row in cursor.execute("PRAGMA table_info(orders)").fetchall()
        }
        if "user_id" not in order_cols:
            cursor.execute("ALTER TABLE orders ADD COLUMN user_id INTEGER")
        if "phone" not in order_cols:
            cursor.execute("ALTER TABLE orders ADD COLUMN phone TEXT NOT NULL DEFAULT ''")
        if "city" not in order_cols:
            cursor.execute("ALTER TABLE orders ADD COLUMN city TEXT NOT NULL DEFAULT ''")
        if "postal_code" not in order_cols:
            cursor.execute("ALTER TABLE orders ADD COLUMN postal_code TEXT NOT NULL DEFAULT ''")
        if "status" not in order_cols:
            cursor.execute("ALTER TABLE orders ADD COLUMN status TEXT NOT NULL DEFAULT 'Selesai'")

        self._conn.commit()

        cursor.execute("SELECT COUNT(*) FROM products")
        if cursor.fetchone()[0] == 0:
            self._seed_data()
        else:
            self._ensure_extra_products()

    @staticmethod
    def _default_products() -> list[tuple]:
        """Return the built-in catalog of seed products."""
        return [
            (
                "Tas Ransel Gramedia Premium",
                "Gramedia",
                "Tas & Aksesoris",
                189500,
                94750,
                50,
                4.5,
                230,
                "Tas ransel premium berbahan nilon tahan air dengan kompartemen laptop 15 inci. Cocok untuk kegiatan sehari-hari maupun perjalanan.",
                15,
                "#4A90D9",
            ),
            (
                "Dompet Kulit Mini",
                "Gramedia",
                "Tas & Aksesoris",
                49000,
                19600,
                60,
                4.3,
                450,
                "Dompet kulit mini dengan desain slim yang elegan. Memuat kartu, uang kertas, dan struk dengan rapi.",
                30,
                "#7B68EE",
            ),
            (
                "Tintin: Petualangan di Tanah Farao",
                "Hergé",
                "Buku Terlaris",
                90000,
                67500,
                25,
                5.0,
                1200,
                "Kisah petualangan Tintin dan Milo mengungkap misteri di tanah Mesir kuno. Edisi bahasa Indonesia dengan terjemahan berkualitas tinggi.",
                25,
                "#FFD700",
            ),
            (
                "Tintin: Rahasia Pulau Hitam",
                "Hergé",
                "Buku Terlaris",
                90000,
                67500,
                25,
                5.0,
                980,
                "Tintin menelusuri misteri Pulau Hitam yang menyimpan rahasia penyelundupan uang palsu. Penuh aksi dan kejutan.",
                20,
                "#FF8C00",
            ),
            (
                "Tintin: Di Tibet",
                "Hergé",
                "Buku Terlaris",
                90000,
                67500,
                25,
                5.0,
                1050,
                "Didorong intuisi, Tintin bertolak ke pegunungan Himalaya untuk menyelamatkan sahabatnya Tchang. Salah satu seri paling menyentuh.",
                18,
                "#20B2AA",
            ),
            (
                "Tintin: Kepiting Berkuku Besi",
                "Hergé",
                "Buku Terlaris",
                90000,
                67500,
                25,
                5.0,
                870,
                "Tintin dan Kapten Haddock memburu sindikat kejahatan di lautan. Petualangan seru penuh teka-teki yang menegangkan.",
                22,
                "#9370DB",
            ),
            (
                "Pensil Mekanik Pilot 0.5mm",
                "Pilot",
                "Alat Tulis",
                35000,
                35000,
                0,
                4.7,
                2300,
                "Pensil mekanik presisi dengan isi 0.5 mm. Pegangan grip anti-slip nyaman digunakan untuk menulis maupun menggambar teknis.",
                100,
                "#32CD32",
            ),
            (
                "Set Pulpen Gel Zebra",
                "Zebra",
                "Alat Tulis",
                45000,
                38250,
                15,
                4.6,
                1800,
                "Set 5 pulpen gel warna-warni dengan tinta smooth yang tidak mudah blobbing. Ideal untuk mencatat dan berkreasi.",
                80,
                "#1E90FF",
            ),
            (
                "Lego Mini Set Gramedia",
                "Lego",
                "Mainan & Koleksi",
                179000,
                143200,
                20,
                4.8,
                340,
                "Mini set Lego edisi eksklusif Gramedia dengan 150 kepingan. Cocok untuk koleksi maupun hadiah anak usia 6 tahun ke atas.",
                15,
                "#FF6347",
            ),
            (
                "Gundam Model Kit RX-78",
                "Bandai",
                "Mainan & Koleksi",
                150000,
                127500,
                15,
                4.9,
                290,
                "Model kit Gundam RX-78-2 skala 1/144 High Grade. Snap-fit tanpa lem, detail tinggi, cocok untuk pemula maupun kolektor.",
                12,
                "#FF4500",
            ),
            (
                "Notebook Spiral A5 Gramedia",
                "Gramedia",
                "Alat Tulis",
                25000,
                21250,
                15,
                4.5,
                3200,
                "Buku catatan spiral A5 dengan kertas HVS 70gsm. Tersedia garis horizontal, cocok untuk jurnal dan catatan kuliah.",
                150,
                "#FFA07A",
            ),
            (
                "Tas Selempang Canvas",
                "Gramedia",
                "Tas & Aksesoris",
                79000,
                39500,
                50,
                4.4,
                310,
                "Tas selempang canvas kasual dengan satu kantong utama dan satu kantong depan. Ringan dan tahan lama untuk aktivitas harian.",
                25,
                "#6495ED",
            ),
            (
                "Buku Catatan Spiral A5 Polos",
                "Gramedia",
                "Alat Tulis",
                32000,
                32000,
                0,
                4.8,
                410,
                "Buku catatan spiral ukuran A5 dengan sampul tebal dan kertas 80gsm halus. Nyaman untuk menulis catatan kuliah, sketsa ringan, maupun agenda harian.",
                45,
                "#F59E0B",
            ),
            (
                "Lego Classic Mini Brick Box",
                "Lego",
                "Mainan & Koleksi",
                165000,
                165000,
                0,
                4.9,
                520,
                "Set balok susun klasik berisi 120 kepingan warna-warni untuk melatih kreativitas dan imajinasi anak maupun kolektor.",
                28,
                "#EF4444",
            ),
        ]

    def _seed_data(self) -> None:
        """Insert initial product data into the products table."""
        with self._conn:
            self._conn.executemany(
                """
                INSERT INTO products
                    (name, author_brand, category,
                     original_price, discounted_price, discount_percent,
                     rating, total_sold, description, stock, placeholder_color)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                self._default_products(),
            )

    def _ensure_extra_products(self) -> None:
        """Ensure newly added default products exist in an already-populated DB."""
        existing = {
            row["name"]
            for row in self._conn.execute("SELECT name FROM products").fetchall()
        }
        missing = [p for p in self._default_products() if p[0] not in existing]
        if missing:
            with self._conn:
                self._conn.executemany(
                    """
                    INSERT INTO products
                        (name, author_brand, category,
                         original_price, discounted_price, discount_percent,
                         rating, total_sold, description, stock, placeholder_color)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    missing,
                )

    def get_products(self, category: Optional[str] = None) -> list[dict]:
        """Return all products, optionally filtered by category."""
        cursor = self._conn.cursor()
        if category:
            cursor.execute("SELECT * FROM products WHERE category = ?", (category,))
        else:
            cursor.execute("SELECT * FROM products")
        return [dict(row) for row in cursor.fetchall()]

    def get_product_by_id(self, product_id: int) -> Optional[dict]:
        """Return a single product by ID, or None if not found."""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

    def _decrement_stock_no_commit(self, product_id: int, qty: int) -> None:
        """Decrease stock and increment total_sold without committing."""
        if qty <= 0:
            raise sqlite3.IntegrityError("Jumlah produk tidak valid.")
        cursor = self._conn.execute(
            """
            UPDATE products
            SET stock = stock - ?,
                total_sold = total_sold + ?
            WHERE id = ? AND stock >= ?
            """,
            (qty, qty, product_id, qty),
        )
        if cursor.rowcount != 1:
            raise sqlite3.IntegrityError("Produk tidak ditemukan atau stok tidak mencukupi.")

    def _insert_order_no_commit(self, order: dict) -> int:
        """INSERT an order without committing — must be called inside a transaction."""
        items_json = order.get("items_json", "[]")
        try:
            items = json.loads(items_json)
            if not isinstance(items, list) or not items:
                raise ValueError
        except (json.JSONDecodeError, TypeError, ValueError):
            raise sqlite3.IntegrityError("Data item pesanan tidak valid.")

        required_text = ("buyer_name", "address", "courier", "payment_method", "created_at")
        for key in required_text:
            if not str(order.get(key, "")).strip():
                raise sqlite3.IntegrityError("Data pesanan tidak lengkap.")
        shipping = int(order.get("shipping_cost", -1))
        discount = int(order.get("total_discount", -1))
        total = int(order.get("total_payment", -1))
        if shipping < 0 or discount < 0 or total < 0:
            raise sqlite3.IntegrityError("Nilai pembayaran pesanan tidak valid.")

        cursor = self._conn.execute(
            """
            INSERT INTO orders
                (user_id, buyer_name, address, phone, city, postal_code,
                 courier, payment_method, shipping_cost, total_discount,
                 total_payment, created_at, items_json, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order.get("user_id"),
                order["buyer_name"],
                order["address"],
                order.get("phone", ""),
                order.get("city", ""),
                order.get("postal_code", ""),
                order["courier"],
                order["payment_method"],
                shipping,
                discount,
                total,
                order["created_at"],
                items_json,
                order.get("status", "Selesai"),
            ),
        )
        return cursor.lastrowid  # type: ignore[return-value]

    def decrement_stock(self, product_id: int, qty: int) -> None:
        with self._conn:
            self._decrement_stock_no_commit(product_id, qty)

    def insert_order(self, order: dict) -> int:
        with self._conn:
            return self._insert_order_no_commit(order)

    def get_orders(self, user_id: Optional[int] = None) -> list[dict]:
        """Return orders sorted by newest first, filtered by user_id when provided."""
        cursor = self._conn.cursor()
        if user_id is not None:
            cursor.execute(
                "SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC, id DESC",
                (user_id,),
            )
        else:
            cursor.execute("SELECT * FROM orders ORDER BY created_at DESC, id DESC")
        return [dict(row) for row in cursor.fetchall()]

    def get_order_by_id(self, order_id: int) -> Optional[dict]:
        """Return a single order by ID."""
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

    def checkout_transaction(self, order: dict, stock_updates: list[tuple]) -> int:
        """Atomically update stock & total_sold for every item and insert the order."""
        with self._conn:
            if not stock_updates:
                raise sqlite3.IntegrityError("Keranjang tidak boleh kosong.")
            aggregated: dict[int, dict] = {}
            for update in stock_updates:
                if len(update) not in (2, 4):
                    raise sqlite3.IntegrityError("Data keranjang tidak valid.")
                pid, qty = int(update[0]), int(update[1])
                if qty <= 0:
                    raise sqlite3.IntegrityError("Jumlah produk tidak valid.")
                entry = aggregated.setdefault(pid, {"qty": 0, "prices": None})
                entry["qty"] += qty
                if len(update) == 4:
                    expected = (int(update[2]), int(update[3]))
                    if entry["prices"] is not None and entry["prices"] != expected:
                        raise sqlite3.IntegrityError("Data harga produk tidak konsisten.")
                    entry["prices"] = expected

            expected_orig = 0
            expected_disc_sub = 0
            for pid, entry in aggregated.items():
                product = self.get_product_by_id(pid)
                if product is None:
                    raise sqlite3.IntegrityError("Produk tidak ditemukan.")
                if entry["prices"] is not None:
                    expected_unit, expected_original = entry["prices"]
                    if (
                        product["discounted_price"] != expected_unit
                        or product["original_price"] != expected_original
                    ):
                        raise sqlite3.IntegrityError(
                            f"Harga '{product['name']}' berubah. Silakan ulangi checkout."
                        )
                qty = entry["qty"]
                if product["stock"] < qty:
                    raise sqlite3.IntegrityError(
                        f"Stok '{product['name']}' tidak mencukupi "
                        f"(tersedia {product['stock']}, diminta {qty})."
                    )
                expected_orig += product["original_price"] * qty
                expected_disc_sub += product["discounted_price"] * qty
                self._decrement_stock_no_commit(pid, qty)

            expected_discount = expected_orig - expected_disc_sub
            shipping = int(order.get("shipping_cost", -1))
            if (
                shipping < 0
                or int(order.get("total_discount", -1)) != expected_discount
                or int(order.get("total_payment", -1)) != expected_disc_sub + shipping
            ):
                raise sqlite3.IntegrityError("Total pembayaran pesanan tidak konsisten.")
            return self._insert_order_no_commit(order)

    def cancel_order_transaction(self, order_id: int) -> None:
        """Cancel an order and restore every item's stock atomically."""
        with self._conn:
            order = self.get_order_by_id(order_id)
            if order is None:
                raise sqlite3.IntegrityError("Pesanan tidak ditemukan.")
            if order.get("status") == "Dibatalkan":
                raise sqlite3.IntegrityError("Pesanan sudah dibatalkan.")
            try:
                items = json.loads(order.get("items_json", "[]"))
                if not isinstance(items, list):
                    raise ValueError
            except (json.JSONDecodeError, TypeError, ValueError):
                raise sqlite3.IntegrityError("Data item pesanan tidak valid.")

            restored = {}
            for item in items:
                pid = int(item.get("product_id", 0))
                qty = int(item.get("qty", 0))
                if pid <= 0 or qty <= 0:
                    raise sqlite3.IntegrityError("Data item pesanan tidak valid.")
                restored[pid] = restored.get(pid, 0) + qty
            for pid, qty in restored.items():
                cursor = self._conn.execute(
                    """
                    UPDATE products
                    SET stock = stock + ?,
                        total_sold = MAX(total_sold - ?, 0)
                    WHERE id = ?
                    """,
                    (qty, qty, pid),
                )
                if cursor.rowcount != 1:
                    raise sqlite3.IntegrityError("Produk pesanan tidak ditemukan.")
            self._conn.execute(
                "UPDATE orders SET status = 'Dibatalkan' WHERE id = ?",
                (order_id,),
            )

    def init_users_table(self) -> None:
        """Create users table if not exists."""
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT    NOT NULL,
                email         TEXT    NOT NULL UNIQUE,
                password_hash TEXT    NOT NULL,
                salt          TEXT    NOT NULL,
                created_at    TEXT    NOT NULL
            );
        """)
        self._conn.commit()

    @staticmethod
    def _hash_password(salt: str, password: str) -> str:
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 310_000)
        return "pbkdf2$" + digest.hex()

    def register_user(self, name: str, email: str, password: str) -> dict:
        """Register a new user. Returns the user dict. Raises ValueError on duplicate email or name."""
        clean_name = name.strip()
        clean_email = email.lower().strip()
        existing_name = self._conn.execute(
            "SELECT 1 FROM users WHERE LOWER(name) = LOWER(?)", (clean_name,)
        ).fetchone()
        if existing_name is not None:
            raise ValueError("Nama/username sudah terdaftar.")
        salt = secrets.token_hex(16)
        password_hash = self._hash_password(salt, password)
        created_at = datetime.now().isoformat(sep=" ", timespec="seconds")
        try:
            with self._conn:
                cursor = self._conn.execute(
                    "INSERT INTO users (name, email, password_hash, salt, created_at) VALUES (?, ?, ?, ?, ?)",
                    (clean_name, clean_email, password_hash, salt, created_at),
                )
                return {"id": cursor.lastrowid, "name": clean_name, "email": clean_email}
        except sqlite3.IntegrityError:
            raise ValueError("Email sudah terdaftar.")

    def authenticate_user(self, identifier: str, password: str) -> Optional[dict]:
        """Verify email or username + password. Returns user dict or None."""
        clean_id = identifier.lower().strip()
        rows = self._conn.execute(
            "SELECT * FROM users WHERE email = ? OR LOWER(name) = ?",
            (clean_id, clean_id),
        ).fetchall()
        for raw_row in rows:
            row = dict(raw_row)
            if row["password_hash"].startswith("pbkdf2$"):
                expected = self._hash_password(row["salt"], password)
            else:  # akun lama (SHA-256) tetap bisa masuk
                expected = hashlib.sha256((row["salt"] + password).encode()).hexdigest()
            if hmac.compare_digest(expected, row["password_hash"]):
                return {"id": row["id"], "name": row["name"], "email": row["email"]}
        return None

    def get_or_create_demo_user(self) -> dict:
        """Return the built-in Demo User account, creating it in SQLite if needed."""
        demo_email = "demo@gramedia.com"
        row = self._conn.execute(
            "SELECT id, name, email FROM users WHERE email = ?", (demo_email,)
        ).fetchone()
        if row is not None:
            return dict(row)
        return self.register_user("Demo User", demo_email, "demo123")
