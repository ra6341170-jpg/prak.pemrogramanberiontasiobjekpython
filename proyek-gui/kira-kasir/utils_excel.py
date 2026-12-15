import os
import re
from math import isfinite
from typing import Any, Dict, List, Tuple

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill


def create_product_import_template(filepath: str) -> str:
    sample_data = [
        {
            "Kode SKU": "KIRA-001",
            "Nama Produk": "Susu UHT Full Cream 1L",
            "Kategori": "Minuman",
            "Harga Modal": 16500,
            "Harga Jual": 19500,
            "Jumlah Stok": 20,
        },
        {
            "Kode SKU": "KIRA-002",
            "Nama Produk": "Mie Instan Goreng Dus",
            "Kategori": "Sembako",
            "Harga Modal": 108000,
            "Harga Jual": 118000,
            "Jumlah Stok": 10,
        },
    ]
    df = pd.DataFrame(sample_data)
    extension = os.path.splitext(filepath)[1].lower()
    if extension == ".csv":
        df.to_csv(filepath, index=False, encoding="utf-8-sig")
        return filepath
    if extension != ".xlsx":
        raise ValueError("Format template harus .xlsx atau .csv.")

    with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Template_Produk")
        worksheet = writer.sheets["Template_Produk"]

        header_fill = PatternFill(start_color="1B7339", end_color="1B7339", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        for col_idx, _column in enumerate(df.columns, start=1):
            cell = worksheet.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")
            worksheet.column_dimensions[cell.column_letter].width = 22

    return filepath


def _normalize_column_name(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def _parse_import_integer(value: Any) -> int:
    if pd.isna(value):
        raise ValueError("Nilai wajib diisi.")

    text = str(value).strip()
    if not text:
        raise ValueError("Nilai wajib diisi.")

    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", text):
        number = float(text.replace(".", ""))
    elif re.fullmatch(r"\d{1,3}(?:,\d{3})+", text):
        number = float(text.replace(",", ""))
    else:
        number = float(text.replace(",", "."))

    if not isfinite(number) or number < 0 or not number.is_integer():
        raise ValueError("Nilai harus bilangan bulat non-negatif.")
    return int(number)


def parse_product_import_excel(filepath: str) -> Tuple[List[Dict[str, Any]], List[str]]:
    extension = os.path.splitext(filepath)[1].lower()
    if extension == ".csv":
        try:
            df = pd.read_csv(filepath, sep=None, engine="python", dtype=str, encoding="utf-8-sig")
        except UnicodeDecodeError:
            df = pd.read_csv(filepath, sep=None, engine="python", dtype=str, encoding="cp1252")
    elif extension == ".xlsx":
        df = pd.read_excel(filepath, dtype=str)
    else:
        raise ValueError("Format impor harus .xlsx atau .csv.")

    aliases = {
        "sku": {"kodesku", "sku", "barcode"},
        "name": {"namaproduk"},
        "category": {"kategori"},
        "cost_price": {"hargamodal", "hargamodalhpp", "hpp"},
        "sell_price": {"hargajual"},
        "stock": {"jumlahstok", "stok"},
    }
    normalized_aliases = {
        alias: canonical
        for canonical, canonical_aliases in aliases.items()
        for alias in canonical_aliases
    }
    columns: Dict[str, Any] = {}
    for column in df.columns:
        canonical = normalized_aliases.get(_normalize_column_name(column))
        if canonical:
            if canonical in columns:
                raise ValueError(f"Kolom untuk {canonical} muncul lebih dari satu kali.")
            columns[canonical] = column

    required_cols = {"sku", "name", "cost_price", "sell_price", "stock"}
    missing = required_cols - set(columns)
    if missing:
        raise ValueError(
            "Format kolom tidak sesuai. Kolom yang wajib: Kode SKU, Nama Produk, "
            "Harga Modal, Harga Jual, dan Jumlah Stok."
        )

    valid_items: List[Dict[str, Any]] = []
    errors: List[str] = []
    seen_skus = set()

    for idx, row in df.iterrows():
        row_number = int(idx) + 2
        if all(pd.isna(value) or not str(value).strip() for value in row.tolist()):
            continue

        raw_sku = "" if pd.isna(row[columns["sku"]]) else str(row[columns["sku"]]).strip()
        if raw_sku.endswith(".0"):
            raw_sku = raw_sku[:-2]

        name_value = row[columns["name"]]
        name = "" if pd.isna(name_value) else str(name_value).strip()
        category = "Umum"
        if "category" in columns and not pd.isna(row[columns["category"]]):
            category = str(row[columns["category"]]).strip() or "Umum"

        if not raw_sku or not name:
            errors.append(f"Baris {row_number}: Kode SKU dan Nama Produk wajib diisi.")
            continue
        if raw_sku in seen_skus:
            errors.append(f"Baris {row_number} ({name}): Kode SKU duplikat di dalam file.")
            continue

        try:
            cost_price = _parse_import_integer(row[columns["cost_price"]])
            sell_price = _parse_import_integer(row[columns["sell_price"]])
            stock_value = _parse_import_integer(row[columns["stock"]])

            valid_items.append(
                {
                    "sku": raw_sku,
                    "name": name,
                    "category": category or "Umum",
                    "cost_price": int(cost_price),
                    "sell_price": int(sell_price),
                    "stock": int(stock_value),
                }
            )
            seen_skus.add(raw_sku)
        except (ValueError, TypeError, OverflowError):
            errors.append(
                f"Baris {row_number} ({name}): Harga dan jumlah stok harus bilangan bulat non-negatif."
            )

    return valid_items, errors


def export_sales_report_excel(
    transactions: List[Dict[str, Any]],
    start_date: str,
    end_date: str,
    filepath: str,
) -> str:
    total_tx = len(transactions)
    total_omzet = sum(float(t["total_amount"]) for t in transactions)
    total_cost = sum(float(t["total_cost"]) for t in transactions)
    total_discount = sum(float(t["discount_amount"]) for t in transactions)
    total_profit = sum(float(t["profit"]) for t in transactions)

    payment_totals: Dict[str, float] = {}
    for t in transactions:
        method = t["payment_method"]
        payment_totals[method] = payment_totals.get(method, 0.0) + float(t["total_amount"])

    summary_rows = [
        {"Keterangan": "Periode Laporan", "Nilai": f"{start_date} s/d {end_date}"},
        {"Keterangan": "Jumlah Transaksi", "Nilai": total_tx},
        {"Keterangan": "Total Omzet Penjualan (Rp)", "Nilai": total_omzet},
        {"Keterangan": "Total Diskon Diberikan (Rp)", "Nilai": total_discount},
        {"Keterangan": "Total Modal / HPP (Rp)", "Nilai": total_cost},
        {"Keterangan": "Estimasi Laba Bersih (Rp)", "Nilai": total_profit},
        {"Keterangan": "", "Nilai": ""},
        {"Keterangan": "--- RINCIAN METODE PEMBAYARAN ---", "Nilai": ""},
    ]
    for method, amount in payment_totals.items():
        summary_rows.append({"Keterangan": f"Total Pembayaran {method} (Rp)", "Nilai": amount})

    df_summary = pd.DataFrame(summary_rows)

    tx_rows = [
        {
            "No_Nota": t["invoice_no"],
            "Tanggal_Waktu": t["transaction_date"],
            "Kasir": t["cashier_name"],
            "Subtotal": t["subtotal"],
            "Diskon": t["discount_amount"],
            "Total_Bayar": t["total_amount"],
            "Total_HPP": t["total_cost"],
            "Laba_Bersih": t["profit"],
            "Metode_Bayar": t["payment_method"],
            "Uang_Diterima": t["amount_paid"],
            "Kembalian": t["change_amount"],
        }
        for t in transactions
    ]
    df_tx = pd.DataFrame(tx_rows)

    item_rows: List[Dict[str, Any]] = []
    for t in transactions:
        for item in t.get("items", []):
            item_rows.append(
                {
                    "No_Nota": t["invoice_no"],
                    "Tanggal_Waktu": t["transaction_date"],
                    "SKU": item["sku"],
                    "Nama_Produk": item["product_name"],
                    "Qty": item["qty"],
                    "Harga_Modal_Satuan": item["cost_price"],
                    "Harga_Jual_Satuan": item["sell_price"],
                    "Subtotal_Penjualan": item["subtotal"],
                    "Laba_Item": (float(item["sell_price"]) - float(item["cost_price"]))
                    * int(item["qty"]),
                }
            )
    df_items = pd.DataFrame(item_rows)

    with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
        df_summary.to_excel(writer, index=False, sheet_name="Ringkasan_Laba_Rugi")
        df_tx.to_excel(writer, index=False, sheet_name="Detail_Transaksi")
        df_items.to_excel(writer, index=False, sheet_name="Rincian_Item_Terjual")

        header_fill = PatternFill(start_color="1B7339", end_color="1B7339", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        for sheet_name in writer.sheets:
            ws = writer.sheets[sheet_name]
            for col in ws.columns:
                max_len = 0
                col_letter = col[0].column_letter
                for row_idx, cell in enumerate(col, start=1):
                    if row_idx == 1:
                        cell.fill = header_fill
                        cell.font = header_font
                        cell.alignment = Alignment(horizontal="center")
                    val_str = str(cell.value or "")
                    if len(val_str) > max_len:
                        max_len = len(val_str)
                ws.column_dimensions[col_letter].width = min(max_len + 5, 40)

    return filepath