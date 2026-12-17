import json
import os
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace

from database import DatabaseManager
from main import CartItem, GramediaApp


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.db = DatabaseManager(self.db_path)
        self.db.init_db()
        self.db.init_users_table()

    def tearDown(self):
        self.db.close()
        os.remove(self.db_path)

    def test_checkout_rolls_back_all_stock_updates_on_failure(self):
        products = self.db.get_products()[:2]
        first_id, second_id = products[0]["id"], products[1]["id"]
        self.db._conn.execute(
            "UPDATE products SET stock = 5 WHERE id = ?", (first_id,)
        )
        self.db._conn.execute(
            "UPDATE products SET stock = 1 WHERE id = ?", (second_id,)
        )
        self.db._conn.commit()

        items_payload = [
            {
                "product_id": p["id"],
                "name": p["name"],
                "unit_price": p["discounted_price"],
                "original_price": p["original_price"],
                "qty": 2,
            }
            for p in products
        ]
        order = {
            "user_id": None,
            "buyer_name": "Tester",
            "address": "Alamat Lengkap Pengiriman",
            "courier": "Reguler",
            "payment_method": "COD",
            "shipping_cost": 15000,
            "total_discount": 0,
            "total_payment": 15000,
            "created_at": "2026-12-16 12:00:00",
            "items_json": json.dumps(items_payload),
        }

        with self.assertRaisesRegex(sqlite3.IntegrityError, r"(?i)stok.*tidak mencukupi"):
            self.db.checkout_transaction(
                order,
                [(first_id, 2), (second_id, 2)],
            )

        first = self.db.get_product_by_id(first_id)
        second = self.db.get_product_by_id(second_id)
        self.assertEqual(first["stock"], 5)
        self.assertEqual(second["stock"], 1)
        self.assertEqual(len(self.db.get_orders()), 0)

    def test_checkout_rejects_tampered_total_and_supports_cancel(self):
        prod = self.db.get_products()[0]
        qty = 2
        items_payload = [
            {
                "product_id": prod["id"],
                "name": prod["name"],
                "unit_price": prod["discounted_price"],
                "original_price": prod["original_price"],
                "qty": qty,
            }
        ]
        bad_order = {
            "user_id": None,
            "buyer_name": "Tester",
            "address": "Jl. Merdeka No. 10",
            "courier": "Reguler",
            "payment_method": "QRIS",
            "shipping_cost": 15000,
            "total_discount": 0,
            "total_payment": 1,  # tampered
            "created_at": "2026-12-16 12:00:00",
            "items_json": json.dumps(items_payload),
        }
        with self.assertRaisesRegex(sqlite3.IntegrityError, "tidak konsisten"):
            self.db.checkout_transaction(bad_order, [(prod["id"], qty)])

        disc = (prod["original_price"] - prod["discounted_price"]) * qty
        total = prod["discounted_price"] * qty + 15000
        good_order = dict(bad_order, total_discount=disc, total_payment=total)
        oid = self.db.checkout_transaction(good_order, [(prod["id"], qty)])
        self.assertEqual(self.db.get_product_by_id(prod["id"])["stock"], prod["stock"] - qty)

        self.db.cancel_order_transaction(oid)
        self.assertEqual(self.db.get_order_by_id(oid)["status"], "Dibatalkan")
        self.assertEqual(self.db.get_product_by_id(prod["id"])["stock"], prod["stock"])

    def test_cart_sync_refreshes_price_and_caps_quantity_to_stock(self):
        product = self.db.get_products()[0]
        self.db._conn.execute(
            """
            UPDATE products
            SET stock = 3, original_price = 20000, discounted_price = 12345
            WHERE id = ?
            """,
            (product["id"],),
        )
        self.db._conn.commit()

        app = SimpleNamespace(
            db=self.db,
            cart=[
                CartItem(
                    product["id"],
                    "Nama lama",
                    999,
                    10000,
                    8,
                    99,
                )
            ],
            header=SimpleNamespace(update_cart_badge=lambda _count: None),
        )
        app._refresh_badge = lambda: GramediaApp._refresh_badge(app)

        GramediaApp.sync_cart_with_database(app)

        item = app.cart[0]
        self.assertEqual(item.qty, 3)
        self.assertEqual(item.stock, 3)
        self.assertEqual(item.unit_price, 12345)
        self.assertEqual(item.original_price, 20000)
        self.assertEqual(item.name, product["name"])

    def test_authentication_accepts_registered_user(self):
        user = self.db.register_user("Test User", "Test@Example.com", "secret")
        authenticated = self.db.authenticate_user("test@example.com", "secret")

        self.assertEqual(authenticated["id"], user["id"])
        self.assertIsNone(
            self.db.authenticate_user("test@example.com", "wrong-password")
        )


if __name__ == "__main__":
    unittest.main()
