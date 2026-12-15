import hashlib
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pandas as pd
import utils_barcode_receipt
from PIL import Image, ImageDraw
from database import DatabaseManager, calculate_discount_amount
from main import parse_discount_percent, parse_rupiah_amount, validate_report_date_range
from utils_barcode_receipt import generate_barcode_image, generate_receipt_pdf
from utils_excel import create_product_import_template, parse_product_import_excel


class ReviewFixTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db = DatabaseManager(os.path.join(self.temp_dir.name, "test.db"))

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_seeded_user_must_change_password(self) -> None:
        user = self.db.authenticate_user("admin", "admin123")
        self.assertIsNotNone(user)
        self.assertEqual(user["must_change_password"], 1)

        self.db.update_password(user["id"], "new-secure-pass")
        self.assertIsNone(self.db.authenticate_user("admin", "admin123"))
        updated_user = self.db.authenticate_user("admin", "new-secure-pass")
        self.assertEqual(updated_user["must_change_password"], 0)

    def test_legacy_password_is_upgraded_on_successful_login(self) -> None:
        legacy_hash = hashlib.sha256(b"kasir123").hexdigest()
        with self.db.get_connection() as conn:
            conn.execute(
                "UPDATE users SET password_hash = ?, must_change_password = 1 "
                "WHERE username = 'kasir'",
                (legacy_hash,),
            )

        user = self.db.authenticate_user("kasir", "kasir123")
        self.assertEqual(user["must_change_password"], 1)
        with self.db.get_connection() as conn:
            stored_hash = conn.execute(
                "SELECT password_hash FROM users WHERE username = 'kasir'"
            ).fetchone()["password_hash"]
        self.assertTrue(stored_hash.startswith("pbkdf2_sha256$"))

    def test_existing_database_schema_is_migrated(self) -> None:
        legacy_hash = hashlib.sha256(b"admin123").hexdigest()
        with self.db.get_connection() as conn:
            conn.execute("ALTER TABLE users DROP COLUMN must_change_password")
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE username = 'admin'",
                (legacy_hash,),
            )

        migrated_db = DatabaseManager(self.db.db_path)
        user = migrated_db.authenticate_user("admin", "admin123")
        self.assertEqual(user["must_change_password"], 1)

    def test_legacy_transactions_are_linked_to_unique_cashier_accounts(self) -> None:
        cashier = self.db.authenticate_user("kasir", "kasir123")
        product = self.db.get_product_by_sku("8991001001")
        ok, receipt = self.db.create_transaction(
            cashier["full_name"],
            [{"product_id": product["id"], "name": product["name"], "qty": 1}],
            "nominal",
            0,
            "Tunai",
            product["sell_price"],
        )
        self.assertTrue(ok)

        with self.db.get_connection() as conn:
            conn.execute("ALTER TABLE transactions DROP COLUMN cashier_user_id")
            conn.execute("ALTER TABLE transactions DROP COLUMN store_name_snapshot")
            conn.execute("ALTER TABLE transactions DROP COLUMN store_address_snapshot")
            conn.execute("ALTER TABLE transactions DROP COLUMN store_phone_snapshot")
            conn.execute("ALTER TABLE transactions DROP COLUMN receipt_footer_snapshot")

        migrated_db = DatabaseManager(self.db.db_path)
        transaction = migrated_db.get_cashier_transaction_details(
            receipt["invoice_no"],
            cashier["id"],
        )
        self.assertIsNotNone(transaction)
        self.assertEqual(transaction["cashier_user_id"], cashier["id"])
        self.assertIsNone(transaction["store_name_snapshot"])

    def test_transaction_store_identity_is_snapshotted(self) -> None:
        cashier = self.db.authenticate_user("kasir", "kasir123")
        product = self.db.get_product_by_sku("8991001001")
        store_info = {
            "store_name": "Toko Lama",
            "store_address": "Alamat Lama",
            "store_phone": "08123456789",
            "receipt_footer": "Terima kasih",
        }
        ok, receipt = self.db.create_transaction(
            cashier["full_name"],
            [{"product_id": product["id"], "name": product["name"], "qty": 1}],
            "nominal",
            0,
            "Tunai",
            product["sell_price"],
            cashier_user_id=cashier["id"],
            store_info=store_info,
        )
        self.assertTrue(ok)

        transaction = self.db.get_cashier_transaction_details(
            receipt["invoice_no"],
            cashier["id"],
        )
        self.assertEqual(transaction["store_name_snapshot"], "Toko Lama")
        self.assertEqual(transaction["store_address_snapshot"], "Alamat Lama")
        self.assertEqual(transaction["store_phone_snapshot"], "08123456789")
        self.assertEqual(transaction["receipt_footer_snapshot"], "Terima kasih")

    def test_cashier_history_is_scoped_filtered_and_summarized(self) -> None:
        cashier = self.db.authenticate_user("kasir", "kasir123")
        admin = self.db.authenticate_user("admin", "admin123")
        self.db.add_product("HISTORY-1", "Produk Riwayat", "Umum", 50, 100, 8)
        product = self.db.get_product_by_sku("HISTORY-1")

        def create_sale(user, method, quantity):
            return self.db.create_transaction(
                user["full_name"],
                [{"product_id": product["id"], "name": product["name"], "qty": quantity}],
                "nominal",
                0,
                method,
                product["sell_price"] * quantity,
                cashier_user_id=user["id"],
            )

        cash_ok, cash_receipt = create_sale(cashier, "Tunai", 1)
        qris_ok, qris_receipt = create_sale(cashier, "QRIS", 2)
        other_ok, other_receipt = create_sale(admin, "Transfer", 1)
        self.assertTrue(cash_ok and qris_ok and other_ok)

        summary = self.db.get_cashier_transaction_summary(cashier["id"])
        self.assertEqual(summary["transaction_count"], 2)
        self.assertEqual(summary["cash_total"], 100)
        self.assertEqual(summary["non_cash_total"], 200)

        qris_transactions = self.db.get_cashier_transactions(
            cashier["id"],
            invoice_query=qris_receipt["invoice_no"][-4:],
            payment_method="QRIS",
        )
        self.assertEqual([tx["invoice_no"] for tx in qris_transactions], [qris_receipt["invoice_no"]])
        self.assertEqual(
            self.db.get_cashier_transaction_details(
                qris_receipt["invoice_no"], cashier["id"]
            )["items"][0]["qty"],
            2,
        )
        self.assertIsNone(
            self.db.get_cashier_transaction_details(other_receipt["invoice_no"], cashier["id"])
        )
        self.assertNotIn(
            other_receipt["invoice_no"],
            [tx["invoice_no"] for tx in self.db.get_cashier_transactions(cashier["id"])],
        )

    def test_payment_settings_are_persisted(self) -> None:
        payment_settings = {
            "qris_image_path": os.path.join("assets", "payments", "qris.png"),
            "bank_name": "Bank Contoh",
            "bank_account_number": "001234567890",
            "bank_account_holder": "Pemilik Toko",
        }

        self.db.update_store_settings(payment_settings)

        stored_settings = self.db.get_store_settings()
        for key, value in payment_settings.items():
            self.assertEqual(stored_settings[key], value)

    def test_invoice_numbers_advance_and_invalid_quantity_is_rejected(self) -> None:
        product = self.db.get_product_by_sku("8991001001")
        cart_item = {
            "product_id": product["id"],
            "name": product["name"],
            "qty": 1,
        }
        transactions = [
            self.db.create_transaction(
                "Kasir",
                [cart_item],
                "nominal",
                0,
                "Tunai",
                70000,
            )
            for _ in range(2)
        ]
        self.assertTrue(all(ok for ok, _ in transactions))
        self.assertEqual(
            [result["invoice_no"][-4:] for _, result in transactions],
            ["0001", "0002"],
        )

        invalid_item = dict(cart_item, qty=0)
        ok, message = self.db.create_transaction(
            "Kasir",
            [invalid_item],
            "nominal",
            0,
            "Tunai",
            0,
        )
        self.assertFalse(ok)
        self.assertIn("bilangan bulat positif", message)

    def test_currency_input_rejects_ambiguous_values(self) -> None:
        self.assertEqual(parse_rupiah_amount("15.000"), 15000)
        with self.assertRaises(ValueError):
            parse_rupiah_amount("1.5")
        self.assertEqual(parse_discount_percent("10,5"), 10.5)
        with self.assertRaises(ValueError):
            parse_discount_percent("nan")
        self.assertEqual(calculate_discount_amount(100, "percent", 10.5), 11)

    def test_report_date_range_validation(self) -> None:
        self.assertEqual(
            validate_report_date_range("2026-12-01", "2026-12-13"),
            ("2026-12-01", "2026-12-13"),
        )
        for start_date, end_date in (
            ("abc", "2026-12-13"),
            ("2026-02-30", "2026-03-01"),
            ("2026-12-14", "2026-12-13"),
        ):
            with self.subTest(start_date=start_date, end_date=end_date):
                with self.assertRaises(ValueError):
                    validate_report_date_range(start_date, end_date)

    def test_fractional_percent_discount_rounds_to_whole_rupiah(self) -> None:
        self.db.add_product("ROUND-1", "Produk tes", "Umum", 40, 100, 2)
        product = self.db.get_product_by_sku("ROUND-1")
        ok, receipt = self.db.create_transaction(
            "Kasir",
            [{"product_id": product["id"], "name": product["name"], "qty": 1}],
            "percent",
            10.5,
            "Tunai",
            100,
        )
        self.assertTrue(ok)
        self.assertEqual(receipt["discount_amount"], 11)
        self.assertEqual(receipt["total_amount"], 89)

    def test_concurrent_checkouts_get_unique_invoice_numbers(self) -> None:
        product = self.db.get_product_by_sku("8991001001")

        def create_sale(cashier: str):
            return self.db.create_transaction(
                cashier,
                [{"product_id": product["id"], "name": product["name"], "qty": 1}],
                "nominal",
                0,
                "Tunai",
                70000,
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(create_sale, ("Kasir A", "Kasir B")))

        self.assertTrue(all(ok for ok, _ in results))
        invoice_numbers = [result["invoice_no"] for _, result in results]
        self.assertEqual(len(set(invoice_numbers)), 2)

    def test_default_generated_files_stay_with_project(self) -> None:
        with patch.object(utils_barcode_receipt, "BASE_DIR", self.temp_dir.name):
            assets_dir = os.path.join(self.temp_dir.name, "assets")
            os.makedirs(assets_dir, exist_ok=True)
            logo = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
            ImageDraw.Draw(logo).rectangle((35, 35, 65, 65), fill=(20, 120, 60, 255))
            logo.save(os.path.join(assets_dir, "logo.png"))

            receipt = {
                "invoice_no": "INV-TEST",
                "transaction_date": "2026-12-08 17:00:00",
                "cashier_name": "Kasir",
                "items": [],
                "subtotal": 0,
                "discount_amount": 0,
                "total_amount": 0,
                "payment_method": "Tunai",
                "amount_paid": 0,
                "change_amount": 0,
            }
            store = {"store_name": "KIRA"}
            pdf_path = generate_receipt_pdf(receipt, store)
            barcode_path = generate_barcode_image("TEST-001")

        self.assertTrue(pdf_path.startswith(os.path.join(self.temp_dir.name, "receipts")))
        self.assertTrue(barcode_path.startswith(os.path.join(self.temp_dir.name, "assets", "barcodes")))
        self.assertTrue(os.path.isfile(pdf_path))
        self.assertTrue(os.path.isfile(barcode_path))
        with open(pdf_path, "rb") as pdf_file:
            self.assertIn(b"/Subtype /Image", pdf_file.read())

    def test_import_rejects_fractional_stock_and_prices(self) -> None:
        workbook_path = os.path.join(self.temp_dir.name, "products.xlsx")
        pd.DataFrame(
            [
                {
                    "SKU": "TEST-1",
                    "Nama_Produk": "Produk pecahan",
                    "Kategori": "Umum",
                    "Harga_Modal": 100.5,
                    "Harga_Jual": 150,
                    "Stok": 2,
                },
                {
                    "SKU": "TEST-2",
                    "Nama_Produk": "Produk normal",
                    "Kategori": "Umum",
                    "Harga_Modal": 100,
                    "Harga_Jual": 150,
                    "Stok": 2,
                },
            ]
        ).to_excel(workbook_path, index=False)

        valid_items, errors = parse_product_import_excel(workbook_path)
        self.assertEqual([item["sku"] for item in valid_items], ["TEST-2"])
        self.assertEqual(len(errors), 1)

    def test_product_template_uses_requested_headers_and_two_examples(self) -> None:
        workbook_path = os.path.join(self.temp_dir.name, "template.xlsx")
        create_product_import_template(workbook_path)

        template = pd.read_excel(workbook_path)
        self.assertEqual(
            list(template.columns),
            ["Kode SKU", "Nama Produk", "Kategori", "Harga Modal", "Harga Jual", "Jumlah Stok"],
        )
        self.assertEqual(len(template), 2)

    def test_csv_import_accepts_localized_headers_and_skips_duplicate_skus(self) -> None:
        csv_path = os.path.join(self.temp_dir.name, "products.csv")
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as csv_file:
            csv_file.write(
                "Kode SKU;Nama Produk;Kategori;Harga Modal;Harga Jual;Jumlah Stok\n"
                "SKU-CSV;Produk CSV;Umum;15.000;20.000;5\n"
                "SKU-CSV;Produk Duplikat;Umum;15.000;20.000;5\n"
            )

        valid_items, errors = parse_product_import_excel(csv_path)

        self.assertEqual(len(valid_items), 1)
        self.assertEqual(valid_items[0]["cost_price"], 15000)
        self.assertEqual(valid_items[0]["sell_price"], 20000)
        self.assertEqual(valid_items[0]["stock"], 5)
        self.assertEqual(len(errors), 1)
        self.assertIn("duplikat", errors[0])

    def test_bulk_import_updates_existing_product_by_sku(self) -> None:
        product = self.db.get_product_by_sku("8991001001")
        inserted, updated = self.db.bulk_upsert_products(
            [
                {
                    "sku": product["sku"],
                    "name": product["name"],
                    "category": product["category"],
                    "cost_price": 60000,
                    "sell_price": 71000,
                    "stock": 9,
                }
            ]
        )

        refreshed_product = self.db.get_product_by_sku(product["sku"])
        self.assertEqual((inserted, updated), (0, 1))
        self.assertEqual(refreshed_product["sell_price"], 71000)
        self.assertEqual(refreshed_product["stock"], 9)


if __name__ == "__main__":
    unittest.main()
