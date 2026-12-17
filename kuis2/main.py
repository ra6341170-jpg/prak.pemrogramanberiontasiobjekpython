"""
main.py -- Gramedia Desktop App
"""
import json
import os
import sqlite3
import tkinter.messagebox as mb
from dataclasses import dataclass
from datetime import datetime
from typing import NamedTuple

import customtkinter as ctk
from PIL import Image
from database import DatabaseManager

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

# Palet warna konsisten (Background #F8F9FA, Card #FFFFFF, Biru Gramedia #0056A3)
BG = "#F8F9FA"
WHITE = "#FFFFFF"
BORDER = "#E2E8F0"
BORDER_STRONG = "#CBD5E1"
BRAND = "#0056A3"
BRAND_DARK = "#004482"
BRAND_NAV = "#003B73"
BRAND_LIGHT = "#E8F1FA"
CHIP_BG = "#F1F5F9"
TEXT_H = "#0F172A"
TEXT_B = "#334155"
TEXT_M = "#64748B"
SUCCESS = "#15803D"
DANGER = "#DC2626"
DANGER_BG = "#FEF2F2"
GOLD = "#F59E0B"
DISC_RED = "#E53E3E"
GREEN_PILL = "#DCFCE7"
GREEN_TEXT = "#15803D"
DISABLED_BG = "#94A3B8"

FS1, FS2, FS3, FS4, FS5, FS6, FS7, FS8, FS9, FS10 = 10, 11, 12, 13, 14, 15, 16, 18, 22, 24
R4, R8, R12, RPILL = 4, 8, 12, 50

_ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
_GRAMEDIA_LOGO = os.path.join(_ASSETS, "logo-gramedia.png")
_PRODUCT_IMAGES = {
    "Tas Ransel Gramedia Premium": "tas-ransel.jpg",
    "Dompet Kulit Mini": "dompet-kulit-mini.jpg",
    "Tas Selempang Canvas": "tas-selempang-kanvas.jpg",
    "Tintin: Petualangan di Tanah Farao": "tintin-parao.png",
    "Tintin: Rahasia Pulau Hitam": "tintin-pulau hitam.jpg",
    "Tintin: Di Tibet": "tintin-di-tibet.jpg",
    "Tintin: Kepiting Berkuku Besi": "tintin-kepiting-berkuku-besi.jpg",
    "Pensil Mekanik Pilot 0.5mm": "pensiil-mekanik-pilot.jpg",
    "Set Pulpen Gel Zebra": "pulpen-zebra-gel.jpg",
    "Lego Mini Set Gramedia": "lego-mini.png",
    "Gundam Model Kit RX-78": "gundam-model-kit-rx78.png",
    "Notebook Spiral A5 Gramedia": "notebook-spiral-a5.jpg",
    "Buku Catatan Spiral A5 Polos": "notebook-spiral-a5.jpg",
    "Lego Classic Mini Brick Box": "lego-mini.png",
}
_IMG_CACHE = {}


def _solid_img(color, w, h):
    return ctk.CTkImage(Image.new("RGB", (w, h), color), size=(w, h))


def _gramedia_logo(size):
    if not os.path.isfile(_GRAMEDIA_LOGO):
        return None
    with Image.open(_GRAMEDIA_LOGO) as source:
        logo = source.convert("RGBA")
    logo.thumbnail((size * 2, size * 2), Image.Resampling.LANCZOS)
    return ctk.CTkImage(light_image=logo, size=(size, size))


def _product_img(product, max_w, max_h):
    """Load product image preserving aspect ratio at crisp resolution."""
    name = product.get("name", "")
    filename = _PRODUCT_IMAGES.get(name)
    key = (filename or name, max_w, max_h)
    if key in _IMG_CACHE:
        return _IMG_CACHE[key]
    if filename:
        path = os.path.join(_ASSETS, filename)
        if os.path.isfile(path):
            try:
                with Image.open(path) as src:
                    raw = src.convert("RGBA" if src.mode in ("RGBA", "LA", "P") else "RGB")
                rw, rh = raw.size
                ratio = min(max_w / rw, max_h / rh)
                disp_w = max(1, int(round(rw * ratio)))
                disp_h = max(1, int(round(rh * ratio)))
                # Render 2x backing resolution when source permits for sharp HiDPI output
                scale_w = min(rw, disp_w * 2) if rw >= disp_w * 2 else max(disp_w, rw)
                scale_h = min(rh, disp_h * 2) if rh >= disp_h * 2 else max(disp_h, rh)
                hi_res = raw.resize((scale_w, scale_h), Image.Resampling.LANCZOS)
                ci = ctk.CTkImage(light_image=hi_res, size=(disp_w, disp_h))
                _IMG_CACHE[key] = ci
                return ci
            except Exception:
                pass
    fb = _solid_img(product.get("placeholder_color", "#CCCCCC"), max_w, max_h)
    _IMG_CACHE[key] = fb
    return fb


def rp(n):
    return "Rp" + f"{n:,}".replace(",", ".")


def _btn(parent, text, cmd, *, filled=True, h=38, w=None, fs=FS4, **kw):
    base = (
        dict(
            fg_color=BRAND,
            hover_color=BRAND_DARK,
            text_color=WHITE,
            font=ctk.CTkFont(size=fs, weight="bold"),
            corner_radius=R8,
        )
        if filled
        else dict(
            fg_color=WHITE,
            hover_color=BRAND_LIGHT,
            text_color=BRAND,
            border_color=BRAND,
            border_width=1,
            font=ctk.CTkFont(size=fs, weight="bold"),
            corner_radius=R8,
        )
    )
    if w is not None:
        base["width"] = w
    base.update(kw)
    return ctk.CTkButton(parent, text=text, command=cmd, height=h, **base)


def _lbl(parent, text, *, size=FS4, bold=False, overstrike=False, color=TEXT_B, **kw):
    return ctk.CTkLabel(
        parent,
        text=text,
        font=ctk.CTkFont(
            size=size,
            weight="bold" if bold else "normal",
            overstrike=overstrike,
        ),
        text_color=color,
        **kw,
    )


def _card(parent, **kw):
    opts = dict(
        fg_color=WHITE,
        corner_radius=R12,
        border_width=1,
        border_color=BORDER,
    )
    opts.update(kw)
    return ctk.CTkFrame(parent, **opts)


def _sep(parent, row, col=0, colspan=1, padx=16, pady=4):
    ctk.CTkFrame(parent, fg_color=BORDER, height=1, corner_radius=0).grid(
        row=row, column=col, columnspan=colspan, sticky="ew", padx=padx, pady=pady
    )


def _has_discount(product):
    disc = product.get("discount_percent", 0) or 0
    op = product.get("original_price", 0) or 0
    dp = product.get("discounted_price", 0) or 0
    return disc > 0 and dp < op


@dataclass
class CartItem:
    product_id: int
    name: str
    unit_price: int
    original_price: int
    qty: int
    stock: int


@dataclass
class CartTotals:
    subtotal_original: int
    total_discount: int
    subtotal_discounted: int
    shipping_cost: int
    total_payment: int


class ValidationResult(NamedTuple):
    is_valid: bool
    errors: list


def compute_cart_totals(items, shipping_cost):
    sd = sum(i.unit_price * i.qty for i in items)
    so = sum(i.original_price * i.qty for i in items)
    return CartTotals(so, so - sd, sd, shipping_cost, sd + shipping_cost)


def compute_line_total(item):
    return item.unit_price * item.qty


def validate_checkout_fields(name, addr, phone, city, postal_code):
    errors = []
    if not name.strip():
        errors.append("Nama pembeli tidak boleh kosong.")
    elif len(name.strip()) < 3:
        errors.append("Nama pembeli minimal 3 karakter.")
    if not addr.strip():
        errors.append("Alamat pengiriman tidak boleh kosong.")
    elif len(addr.strip()) < 10:
        errors.append("Alamat pengiriman minimal 10 karakter.")
    digits = "".join(ch for ch in phone if ch.isdigit())
    allowed_phone = set("0123456789+- ()")
    if not phone.strip():
        errors.append("Nomor telepon wajib diisi.")
    elif any(ch not in allowed_phone for ch in phone.strip()):
        errors.append("Nomor telepon hanya boleh berisi angka.")
    elif len(digits) < 10 or len(digits) > 15:
        errors.append("Nomor telepon harus minimal 10 digit angka.")
    if not city.strip():
        errors.append("Kota/kabupaten wajib diisi.")
    if postal_code.strip() and (
        not postal_code.strip().isdigit() or len(postal_code.strip()) != 5
    ):
        errors.append("Kode pos harus 5 digit.")
    return ValidationResult(not errors, errors)


def cart_badge_count(cart):
    return sum(i.qty for i in cart)


def apply_cart_op(cart, op):
    action, pid = op.get("action"), op.get("product_id")
    if action == "add":
        for it in cart:
            if it.product_id == pid:
                it.qty += op.get("qty", 1)
                return
        cart.append(
            CartItem(
                pid,
                op["name"],
                op["unit_price"],
                op["original_price"],
                op.get("qty", 1),
                op["stock"],
            )
        )
    elif action == "remove":
        for idx, it in enumerate(cart):
            if it.product_id == pid:
                cart.pop(idx)
                return
    elif action == "update":
        q = op.get("qty", 0)
        for idx, it in enumerate(cart):
            if it.product_id == pid:
                if q <= 0:
                    cart.pop(idx)
                else:
                    it.qty = q
                return


def apply_qty_click(qty, click, stock):
    if click == "inc":
        return min(qty + 1, stock)
    if click == "dec":
        return max(qty - 1, 1)
    return qty


class AuthModal(ctk.CTkToplevel):
    """Pop-up/modal Login & Daftar sederhana dengan tombol Masuk Cepat (Demo User)."""

    WIDTH = 440
    HEIGHT = 530

    def __init__(self, app, mode="login"):
        super().__init__(app)
        self.app = app
        self._mode = mode if mode in ("login", "register") else "login"
        self._show_pw = ctk.BooleanVar(value=False)

        self.title("Akun Gramedia.com")
        self.configure(fg_color=WHITE)
        self.resizable(False, False)
        self.transient(app)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._center_on_parent()
        self._build()
        self.grab_set()
        self.focus_force()

    def _center_on_parent(self):
        self.app.update_idletasks()
        px = self.app.winfo_rootx()
        py = self.app.winfo_rooty()
        pw = self.app.winfo_width()
        ph = self.app.winfo_height()
        x = px + max(0, (pw - self.WIDTH) // 2)
        y = py + max(0, (ph - self.HEIGHT) // 2)
        self.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+{y}")

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header logo + judul modal
        hdr = ctk.CTkFrame(self, fg_color=WHITE)
        hdr.grid(row=0, column=0, sticky="ew", padx=28, pady=(22, 12))
        hdr.grid_columnconfigure(1, weight=1)

        self._logo = _gramedia_logo(32)
        if self._logo:
            ctk.CTkLabel(hdr, image=self._logo, text="").grid(row=0, column=0, rowspan=2, padx=(0, 10))
        _lbl(hdr, "Gramedia.com", size=FS8, bold=True, color=BRAND).grid(row=0, column=1, sticky="w")
        _lbl(hdr, "Masuk atau daftar untuk mulai berbelanja", size=FS2, color=TEXT_M).grid(
            row=1, column=1, sticky="w"
        )

        # Tab switcher Masuk / Daftar
        tabs = ctk.CTkFrame(self, fg_color=CHIP_BG, corner_radius=R8, height=40)
        tabs.grid(row=1, column=0, sticky="ew", padx=28, pady=(0, 12))
        tabs.grid_columnconfigure((0, 1), weight=1)
        self._tab_login = ctk.CTkButton(
            tabs,
            text="Masuk",
            height=34,
            corner_radius=6,
            font=ctk.CTkFont(size=FS4, weight="bold"),
            command=lambda: self.set_mode("login"),
        )
        self._tab_login.grid(row=0, column=0, padx=3, pady=3, sticky="ew")

        self._tab_reg = ctk.CTkButton(
            tabs,
            text="Daftar",
            height=34,
            corner_radius=6,
            font=ctk.CTkFont(size=FS4, weight="bold"),
            command=lambda: self.set_mode("register"),
        )
        self._tab_reg.grid(row=0, column=1, padx=3, pady=3, sticky="ew")

        # Kontainer form dinamis
        self._form_wrap = ctk.CTkFrame(self, fg_color=WHITE)
        self._form_wrap.grid(row=2, column=0, sticky="nsew", padx=28)
        self._form_wrap.grid_columnconfigure(0, weight=1)

        # Footer: pemisah + tombol Masuk Cepat (Demo User)
        btm = ctk.CTkFrame(self, fg_color=WHITE)
        btm.grid(row=3, column=0, sticky="ew", padx=28, pady=(8, 22))
        btm.grid_columnconfigure((0, 2), weight=1)
        ctk.CTkFrame(btm, fg_color=BORDER, height=1).grid(row=0, column=0, sticky="ew", pady=8)
        _lbl(btm, "  atau  ", size=FS2, color=TEXT_M).grid(row=0, column=1)
        ctk.CTkFrame(btm, fg_color=BORDER, height=1).grid(row=0, column=2, sticky="ew", pady=8)

        _btn(
            btm,
            "Masuk Cepat (Demo User)",
            self._demo_login,
            filled=False,
            h=42,
            fs=FS4,
            fg_color=BRAND_LIGHT,
            hover_color="#DCE9F7",
            text_color=BRAND,
            border_color=BRAND,
        ).grid(row=1, column=0, columnspan=3, sticky="ew", pady=(4, 0))

        self.bind("<Escape>", lambda _e: self._on_close())
        self.set_mode(self._mode)

    def set_mode(self, mode):
        self._mode = mode
        is_login = mode == "login"
        self._tab_login.configure(
            fg_color=BRAND if is_login else "transparent",
            hover_color=BRAND_DARK if is_login else BRAND_LIGHT,
            text_color=WHITE if is_login else TEXT_B,
        )
        self._tab_reg.configure(
            fg_color=BRAND if not is_login else "transparent",
            hover_color=BRAND_DARK if not is_login else BRAND_LIGHT,
            text_color=WHITE if not is_login else TEXT_B,
        )
        self._render_form()

    def _render_form(self):
        for w in self._form_wrap.winfo_children():
            w.destroy()

        self._show_pw.set(False)
        self._entries = {}

        if self._mode == "login":
            fields = [
                ("identifier", "Email atau Username", "contoh@email.com atau nama Anda", False),
                ("password", "Kata Sandi", "Masukkan kata sandi", True),
            ]
            submit_text = "Masuk"
        else:
            fields = [
                ("name", "Nama / Username", "Nama lengkap atau username", False),
                ("email", "Email", "contoh@email.com", False),
                ("password", "Kata Sandi", "Buat kata sandi", True),
            ]
            submit_text = "Daftar Akun"

        row = 0
        for key, label_text, ph, secret in fields:
            _lbl(self._form_wrap, label_text, size=FS3, bold=True, color=TEXT_H).grid(
                row=row, column=0, sticky="w", pady=(6, 3)
            )
            row += 1
            entry = ctk.CTkEntry(
                self._form_wrap,
                placeholder_text=ph,
                height=40,
                corner_radius=R8,
                border_width=1,
                border_color=BORDER_STRONG,
                fg_color=BG,
                text_color=TEXT_H,
                font=ctk.CTkFont(size=FS4),
                show="●" if secret else "",
            )
            entry.grid(row=row, column=0, sticky="ew", pady=(0, 4))
            entry.bind("<Return>", lambda _e: self._submit())
            self._entries[key] = entry
            row += 1

        ctk.CTkCheckBox(
            self._form_wrap,
            text="Tampilkan kata sandi",
            variable=self._show_pw,
            command=self._toggle_pw,
            checkbox_width=18,
            checkbox_height=18,
            border_width=2,
            fg_color=BRAND,
            font=ctk.CTkFont(size=FS2),
            text_color=TEXT_M,
        ).grid(row=row, column=0, sticky="w", pady=(4, 6))
        row += 1

        self._err_lbl = _lbl(self._form_wrap, "", size=FS2, color=DANGER, anchor="w")
        self._err_lbl.grid(row=row, column=0, sticky="w", pady=(0, 6))
        row += 1

        _btn(self._form_wrap, submit_text, self._submit, h=44, fs=FS5).grid(
            row=row, column=0, sticky="ew", pady=(2, 4)
        )

        first_entry = next(iter(self._entries.values()), None)
        if first_entry is not None:
            self.after(60, first_entry.focus_set)

    def _toggle_pw(self):
        pw_entry = self._entries.get("password")
        if pw_entry is not None:
            pw_entry.configure(show="" if self._show_pw.get() else "●")

    def _submit(self):
        self._err_lbl.configure(text="")
        if self._mode == "login":
            ident = self._entries["identifier"].get().strip()
            pw = self._entries["password"].get()
            if not ident or not pw:
                self._err_lbl.configure(text="Email/username dan kata sandi wajib diisi.")
                return
            user = self.app.db.authenticate_user(ident, pw)
            if not user:
                self._err_lbl.configure(text="Email/username atau kata sandi salah.")
                return
            self._complete(user)
        else:
            name = self._entries["name"].get().strip()
            email = self._entries["email"].get().strip()
            pw = self._entries["password"].get()
            if not name:
                self._err_lbl.configure(text="Nama atau username tidak boleh kosong.")
                return
            if not email or "@" not in email:
                self._err_lbl.configure(text="Masukkan alamat email yang valid.")
                return
            if not pw:
                self._err_lbl.configure(text="Kata sandi tidak boleh kosong.")
                return
            try:
                user = self.app.db.register_user(name, email, pw)
            except ValueError as err:
                self._err_lbl.configure(text=str(err))
                return
            self._complete(user)

    def _demo_login(self):
        user = self.app.db.get_or_create_demo_user()
        self._complete(user)

    def _complete(self, user):
        self.app._auth_modal = None
        self.destroy()
        self.app.finish_auth(user)

    def _on_close(self):
        self.app._auth_modal = None
        self.app._after_login = None
        self.destroy()


class OrderHistoryPage(ctk.CTkFrame):
    MAX_W = 860

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=BG, corner_radius=0)
        self.app = app
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)

        hdr = _card(self, corner_radius=R12)
        hdr.grid(row=0, column=0, sticky="ew", padx=4, pady=(0, 10))
        hdr.grid_columnconfigure(0, weight=1)
        _lbl(hdr, "Riwayat Pesanan", size=FS7, bold=True, color=TEXT_H).grid(
            row=0, column=0, padx=20, pady=16, sticky="w"
        )

        body = ctk.CTkScrollableFrame(self, fg_color=BG)
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=1)

        user_id = self.app.current_user["id"] if self.app.current_user else None
        orders = self.app.db.get_orders(user_id=user_id)
        if not orders:
            empty_card = _card(body)
            empty_card.grid(row=0, column=0, sticky="ew", padx=4, pady=12)
            _lbl(
                empty_card,
                "Belum ada pesanan untuk akun ini.\nMulai belanja sekarang!",
                size=FS5,
                color=TEXT_M,
                justify="center",
            ).pack(pady=48)
            return
        for i, o in enumerate(orders):
            self._row(body, i, o)

    def _row(self, parent, row, o):
        try:
            ts = datetime.fromisoformat(o["created_at"]).strftime("%d %b %Y, %H:%M")
        except Exception:
            ts = o.get("created_at", "")
        c = _card(parent)
        c.grid(row=row, column=0, sticky="ew", padx=4, pady=(4 if row == 0 else 6, 6))
        c.grid_columnconfigure(1, weight=1)

        status = (o.get("status") or "Selesai").strip()
        is_cancelled = status.lower() == "dibatalkan"
        ctk.CTkLabel(
            c,
            text=f"  {status}  ",
            fg_color=DANGER_BG if is_cancelled else GREEN_PILL,
            text_color=DANGER if is_cancelled else GREEN_TEXT,
            corner_radius=RPILL,
            font=ctk.CTkFont(size=FS2, weight="bold"),
        ).grid(row=0, column=0, padx=(18, 10), pady=(16, 4), sticky="w")
        _lbl(c, f"Order #{o['id']}  •  {ts}", size=FS2, color=TEXT_M).grid(
            row=0, column=1, padx=4, pady=(16, 4), sticky="w"
        )
        _lbl(c, o.get("buyer_name", ""), size=FS5, bold=True, color=TEXT_H).grid(
            row=1, column=0, columnspan=2, padx=18, pady=(2, 2), sticky="w"
        )
        phone = (o.get("phone") or "").strip()
        city = (o.get("city") or "").strip()
        postal = (o.get("postal_code") or "").strip()
        addr = (o.get("address") or "").strip()
        area = " ".join(part for part in (city, postal) if part)
        full_addr = f"{addr}, {area}" if addr and area else (addr or area)
        ship_parts = [p for p in (phone, full_addr) if p]
        if ship_parts:
            _lbl(
                c,
                "  •  ".join(ship_parts),
                size=FS2,
                color=TEXT_B,
                wraplength=680,
                anchor="w",
                justify="left",
            ).grid(row=2, column=0, columnspan=2, padx=18, pady=(0, 4), sticky="w")
        _lbl(
            c,
            f"{o.get('payment_method', '')}  •  {o.get('courier', '')}",
            size=FS3,
            color=TEXT_M,
        ).grid(row=3, column=0, columnspan=2, padx=18, pady=(0, 10), sticky="w")
        _sep(c, 4, colspan=2, padx=18, pady=0)

        footer = ctk.CTkFrame(c, fg_color="transparent")
        footer.grid(row=5, column=0, columnspan=2, padx=18, pady=(10, 16), sticky="ew")
        footer.grid_columnconfigure(0, weight=1)
        _lbl(footer, rp(o.get("total_payment", 0)), size=FS7, bold=True, color=BRAND).grid(
            row=0, column=0, sticky="w"
        )
        _btn(
            footer,
            "Lihat Detail  →",
            lambda x=o: self.app.show_page(InvoicePage, x),
            filled=False,
            h=34,
            w=136,
            fs=FS3,
        ).grid(row=0, column=1, sticky="e")


class InvoicePage(ctk.CTkFrame):
    MAX_W = 760

    def __init__(self, parent, app, order):
        super().__init__(parent, fg_color=BG, corner_radius=0)
        self.app = app
        self.order = order
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)

        status = (self.order.get("status") or "Selesai").strip()
        is_cancelled = status.lower() == "dibatalkan"
        hdr_color = DANGER if is_cancelled else BRAND
        hdr_title = "Pesanan Dibatalkan" if is_cancelled else "Pembayaran Berhasil!"
        hdr_sub = (
            f"Invoice #{self.order.get('id', '')}  •  Pesanan telah dibatalkan & stok dikembalikan"
            if is_cancelled
            else f"Invoice #{self.order.get('id', '')}  •  Terima kasih telah berbelanja di Gramedia.com"
        )

        hdr = ctk.CTkFrame(self, fg_color=hdr_color, corner_radius=R12, height=84)
        hdr.grid(row=0, column=0, sticky="ew", padx=4, pady=(0, 8))
        hdr.grid_propagate(False)
        hdr.grid_columnconfigure(0, weight=1)
        hdr.grid_rowconfigure((0, 1), weight=1)
        _lbl(hdr, hdr_title, size=FS7, bold=True, color=WHITE).grid(
            row=0, column=0, padx=24, pady=(12, 0), sticky="sw"
        )
        _lbl(
            hdr,
            hdr_sub,
            size=FS3,
            color="#FEE2E2" if is_cancelled else "#DBEAFE",
        ).grid(row=1, column=0, padx=24, pady=(0, 12), sticky="nw")

        scroll = ctk.CTkScrollableFrame(self, fg_color=BG)
        scroll.grid(row=1, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)
        try:
            ts = datetime.fromisoformat(self.order["created_at"]).strftime("%d %B %Y, %H:%M")
        except Exception:
            ts = self.order.get("created_at", "")
        phone = (self.order.get("phone") or "").strip()
        city = (self.order.get("city") or "").strip()
        postal = (self.order.get("postal_code") or "").strip()
        addr = (self.order.get("address") or "").strip()
        area = " ".join(part for part in (city, postal) if part)
        full_addr = f"{addr}, {area}" if addr and area else (addr or area)
        self._info_section(
            scroll,
            0,
            [
                ("Nama Pembeli", self.order.get("buyer_name", "")),
                ("Nomor Telepon", phone or "-"),
                ("Alamat Lengkap", full_addr or "-"),
                ("Jasa Kirim", self.order.get("courier", "")),
                ("Metode Bayar", self.order.get("payment_method", "")),
                ("Tanggal", ts),
            ],
        )
        _lbl(scroll, "ITEM DIBELI", size=FS2, bold=True, color=TEXT_M).grid(
            row=2, column=0, padx=8, pady=(16, 4), sticky="w"
        )
        c = _card(scroll)
        c.grid(row=3, column=0, sticky="ew", padx=4)
        c.grid_columnconfigure(0, weight=1)
        try:
            items = json.loads(self.order.get("items_json", "[]"))
        except Exception:
            items = []
        for i, it in enumerate(items):
            lt = it.get("unit_price", 0) * it.get("qty", 0)
            _lbl(
                c,
                f"{it.get('name', '')}  x{it.get('qty', 0)}",
                size=FS4,
                color=TEXT_B,
                wraplength=420,
                anchor="w",
                justify="left",
            ).grid(
                row=i,
                column=0,
                padx=18,
                pady=(12 if i == 0 else 4, 4 if i < len(items) - 1 else 12),
                sticky="w",
            )
            _lbl(c, rp(lt), size=FS4, bold=True, color=TEXT_H).grid(
                row=i, column=1, padx=18, sticky="e"
            )

        _lbl(scroll, "RINCIAN PEMBAYARAN", size=FS2, bold=True, color=TEXT_M).grid(
            row=4, column=0, padx=8, pady=(14, 4), sticky="w"
        )
        tc = _card(scroll)
        tc.grid(row=5, column=0, sticky="ew", padx=4, pady=(0, 16))
        tc.grid_columnconfigure(1, weight=1)
        shipping = self.order.get("shipping_cost", 0)
        disc = self.order.get("total_discount", 0)
        total = self.order.get("total_payment", 0)
        sub_disc = total - shipping
        sub_orig = sub_disc + disc
        for i, (label_text, val_text, col) in enumerate(
            [
                ("Subtotal", rp(sub_orig), TEXT_M),
                ("Hemat Diskon", f"- {rp(disc)}", SUCCESS),
                ("Ongkos Kirim", rp(shipping), TEXT_M),
            ]
        ):
            _lbl(tc, label_text, size=FS4, color=TEXT_M).grid(
                row=i, column=0, padx=18, pady=(12 if i == 0 else 3, 3), sticky="w"
            )
            _lbl(tc, val_text, size=FS4, bold=True, color=col).grid(
                row=i, column=1, padx=18, sticky="e"
            )
        _sep(tc, 3, colspan=2, padx=18, pady=6)
        _lbl(tc, "Total Bayar", size=FS5, bold=True, color=TEXT_H).grid(
            row=4, column=0, padx=18, pady=(4, 16), sticky="w"
        )
        _lbl(tc, rp(total), size=FS8, bold=True, color=BRAND).grid(
            row=4, column=1, padx=18, pady=(4, 16), sticky="e"
        )

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=2, column=0, padx=4, pady=(8, 12), sticky="ew")
        col_count = 2 if is_cancelled else 3
        actions.grid_columnconfigure(tuple(range(col_count)), weight=1)
        col_idx = 0
        if not is_cancelled:
            _btn(
                actions,
                "Batalkan Pesanan",
                self._cancel_order,
                filled=False,
                h=44,
                fg_color=DANGER_BG,
                hover_color="#FEE2E2",
                text_color=DANGER,
                border_color=DANGER,
            ).grid(row=0, column=col_idx, padx=(0, 6), sticky="ew")
            col_idx += 1
        _btn(actions, "Lihat Riwayat Pesanan", self.app.open_order_history, filled=False, h=44).grid(
            row=0, column=col_idx, padx=(0 if col_idx == 0 else 4, 6), sticky="ew"
        )
        col_idx += 1
        _btn(actions, "Kembali Belanja", self._close, h=44).grid(
            row=0, column=col_idx, padx=(6, 0), sticky="ew"
        )

    def _info_section(self, parent, row, items):
        _lbl(parent, "DETAIL PENGIRIMAN", size=FS2, bold=True, color=TEXT_M).grid(
            row=row, column=0, padx=8, pady=(8, 4), sticky="w"
        )
        c = _card(parent)
        c.grid(row=row + 1, column=0, sticky="ew", padx=4)
        c.grid_columnconfigure(1, weight=1)
        for i, (label_text, val_text) in enumerate(items):
            _lbl(c, label_text, size=FS3, color=TEXT_M).grid(
                row=i,
                column=0,
                padx=18,
                pady=(12 if i == 0 else 4, 4 if i < len(items) - 1 else 12),
                sticky="w",
            )
            _lbl(
                c,
                val_text,
                size=FS3,
                bold=True,
                color=TEXT_H,
                wraplength=420,
                anchor="w",
                justify="left",
            ).grid(row=i, column=1, padx=18, sticky="w")

    def _cancel_order(self):
        oid = self.order.get("id")
        if oid is None:
            return
        if not mb.askyesno(
            "Batalkan Pesanan",
            f"Batalkan pesanan #{oid} dan kembalikan stok produk?",
            parent=self,
        ):
            return
        try:
            self.app.db.cancel_order_transaction(oid)
        except sqlite3.Error as err:
            mb.showerror("Gagal Membatalkan", str(err), parent=self)
            return
        updated = self.app.db.get_order_by_id(oid)
        self.app.toast(f"Pesanan #{oid} dibatalkan")
        if updated:
            self.app.show_page(InvoicePage, updated)
        else:
            self.app.open_order_history()

    def _close(self):
        self.app.go_home()


class CheckoutPage(ctk.CTkFrame):
    MAX_W = 1040
    SHIP = {"Reguler (Rp15.000)": 15000, "Instan (Rp30.000)": 30000}
    SHIP_NAMES = {"Reguler (Rp15.000)": "Reguler", "Instan (Rp30.000)": "Instan"}
    PAY = ["QRIS", "Virtual Account Bank", "COD"]

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=BG, corner_radius=0)
        self.app = app
        self._is_processing_checkout = False
        self._ship_var = ctk.StringVar(value=list(self.SHIP.keys())[0])
        self._pay_var = ctk.StringVar(value=self.PAY[0])
        self._errs = {}
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)

        hdr = _card(self)
        hdr.grid(row=0, column=0, sticky="ew", padx=4, pady=(0, 8))
        hdr.grid_columnconfigure(0, weight=1)
        _lbl(hdr, "Checkout Pesanan", size=FS7, bold=True, color=TEXT_H).grid(
            row=0, column=0, padx=20, pady=16, sticky="w"
        )
        _btn(
            hdr,
            "←  Kembali ke Keranjang",
            self.app.open_cart,
            filled=False,
            h=32,
            w=172,
            fs=FS2,
        ).grid(row=0, column=1, padx=20, pady=14, sticky="e")

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=3, uniform="co")
        body.grid_columnconfigure(1, weight=2, uniform="co")
        body.grid_rowconfigure(0, weight=1)

        form = ctk.CTkScrollableFrame(body, fg_color=BG)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=4)
        form.grid_columnconfigure(0, weight=1)
        self._build_form(form)

        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=4)
        right.grid_columnconfigure(0, weight=1)
        self._sum_outer = right
        self._render_summary()

        self._pay_btn = _btn(self, "Bayar Sekarang  →", self._pay, h=48, fs=FS5)
        self._pay_btn.grid(
            row=2, column=0, padx=4, pady=(8, 12), sticky="ew"
        )

    def _field(self, parent, row, label, key, ph, multi=False):
        _lbl(parent, label, size=FS3, bold=True, color=TEXT_B).grid(
            row=row, column=0, padx=4, pady=(10, 3), sticky="w"
        )
        if multi:
            w = ctk.CTkTextbox(
                parent,
                height=76,
                font=ctk.CTkFont(size=FS4),
                fg_color=WHITE,
                border_color=BORDER_STRONG,
                border_width=1,
            )
        else:
            w = ctk.CTkEntry(
                parent,
                placeholder_text=ph,
                height=38,
                font=ctk.CTkFont(size=FS4),
                fg_color=WHITE,
                border_color=BORDER_STRONG,
            )
        w.grid(row=row + 1, column=0, padx=4, sticky="ew")
        err = _lbl(parent, "", size=FS1, color=DANGER, anchor="w")
        err.grid(row=row + 2, column=0, padx=4, sticky="w")
        self._errs[key] = err
        return w, row + 3

    def _build_form(self, f):
        def sec(r, t):
            ctk.CTkLabel(
                f,
                text=t,
                font=ctk.CTkFont(size=FS2, weight="bold"),
                text_color=TEXT_M,
            ).grid(row=r, column=0, padx=4, pady=(12, 4), sticky="w")

        r = 0
        sec(r, "INFORMASI PENGIRIMAN")
        r += 1
        self._name_e, r = self._field(f, r, "Nama Penerima", "name", "Nama lengkap...")
        if self.app.current_user and self.app.current_user.get("name"):
            self._name_e.insert(0, self.app.current_user["name"])

        self._addr_e, r = self._field(f, r, "Alamat Lengkap", "address", "", multi=True)
        self._phone_e, r = self._field(f, r, "Nomor Telepon", "phone", "Contoh: 081234567890")
        self._city_e, r = self._field(f, r, "Kota / Kabupaten", "city", "Contoh: Jakarta")
        self._postal_e, r = self._field(f, r, "Kode Pos", "postal", "5 digit")
        sec(r, "JASA PENGIRIMAN")
        r += 1
        for label in self.SHIP:
            rb = _card(f, corner_radius=R8)
            rb.grid(row=r, column=0, padx=4, pady=3, sticky="ew")
            rb.grid_columnconfigure(0, weight=1)
            ctk.CTkRadioButton(
                rb,
                text=label,
                variable=self._ship_var,
                value=label,
                command=self._on_ship_change,
                fg_color=BRAND,
                font=ctk.CTkFont(size=FS4, weight="bold"),
                text_color=TEXT_H,
            ).grid(row=0, column=0, padx=14, pady=12, sticky="w")
            r += 1

        sec(r, "METODE PEMBAYARAN")
        r += 1
        icons = {"QRIS": "QRIS", "Virtual Account Bank": "Bank", "COD": "COD"}
        for m in self.PAY:
            rb = _card(f, corner_radius=R8)
            rb.grid(row=r, column=0, padx=4, pady=3, sticky="ew")
            ctk.CTkLabel(
                rb,
                text=icons.get(m, m),
                font=ctk.CTkFont(size=FS3, weight="bold"),
                text_color=BRAND,
                width=50,
            ).grid(row=0, column=0, padx=14, pady=12)
            ctk.CTkRadioButton(
                rb,
                text=m,
                variable=self._pay_var,
                value=m,
                fg_color=BRAND,
                font=ctk.CTkFont(size=FS4),
                text_color=TEXT_H,
            ).grid(row=0, column=1, padx=4, pady=12, sticky="w")
            r += 1

    def _ship_cost(self):
        return self.SHIP.get(self._ship_var.get(), 15000)

    def _render_summary(self):
        for w in self._sum_outer.winfo_children():
            w.destroy()
        ctk.CTkLabel(
            self._sum_outer,
            text="RINGKASAN BELANJA",
            font=ctk.CTkFont(size=FS2, weight="bold"),
            text_color=TEXT_M,
        ).grid(row=0, column=0, padx=4, pady=(12, 4), sticky="w")
        c = _card(self._sum_outer)
        c.grid(row=1, column=0, sticky="ew", padx=4)
        c.grid_columnconfigure(0, weight=1)
        totals = compute_cart_totals(self.app.cart, self._ship_cost())
        r = 0
        if not self.app.cart:
            _lbl(
                c,
                "Keranjang kosong / stok habis.",
                size=FS3,
                color=TEXT_M,
                anchor="w",
            ).grid(row=r, column=0, columnspan=2, padx=16, pady=14, sticky="w")
            r += 1
        for it in self.app.cart:
            _lbl(
                c,
                f"{it.name}  x{it.qty}",
                size=FS3,
                color=TEXT_B,
                wraplength=200,
                anchor="w",
                justify="left",
            ).grid(row=r, column=0, padx=16, pady=(12 if r == 0 else 4, 4), sticky="w")
            _lbl(c, rp(it.unit_price * it.qty), size=FS3, bold=True, color=TEXT_H).grid(
                row=r, column=1, padx=16, sticky="e"
            )
            r += 1
        _sep(c, r, colspan=2, padx=14)
        r += 1
        for label_text, val_text, col in [
            ("Subtotal", rp(totals.subtotal_original), TEXT_M),
            ("Hemat", f"- {rp(totals.total_discount)}", SUCCESS),
            ("Ongkir", rp(totals.shipping_cost), TEXT_M),
        ]:
            _lbl(c, label_text, size=FS3, color=TEXT_M).grid(
                row=r, column=0, padx=16, pady=3, sticky="w"
            )
            _lbl(c, val_text, size=FS3, bold=True, color=col).grid(
                row=r, column=1, padx=16, sticky="e"
            )
            r += 1
        _sep(c, r, colspan=2, padx=14)
        r += 1
        _lbl(c, "Total Bayar", size=FS5, bold=True, color=TEXT_H).grid(
            row=r, column=0, padx=16, pady=(4, 16), sticky="w"
        )
        _lbl(c, rp(totals.total_payment), size=FS7, bold=True, color=BRAND).grid(
            row=r, column=1, padx=16, pady=(4, 16), sticky="e"
        )

    def _on_ship_change(self):
        self._render_summary()

    def _set_processing(self, active: bool):
        self._is_processing_checkout = active
        if hasattr(self, "_pay_btn") and self._pay_btn.winfo_exists():
            if active:
                self._pay_btn.configure(
                    state="disabled", text="Memproses...", fg_color=DISABLED_BG
                )
            else:
                self._pay_btn.configure(
                    state="normal", text="Bayar Sekarang  →", fg_color=BRAND
                )

    def _pay(self):
        if self._is_processing_checkout:
            return
        self._set_processing(True)
        self.update_idletasks()
        navigated = False
        try:
            if not self.app.cart:
                mb.showinfo("Keranjang Kosong", "Tidak ada produk yang dapat dibeli.", parent=self)
                navigated = True
                self.app.show_page(CartPage)
                return

            name = self._name_e.get().strip()
            addr = self._addr_e.get("1.0", "end").strip()
            phone = self._phone_e.get().strip()
            city = self._city_e.get().strip()
            postal_code = self._postal_e.get().strip()
            for lbl in self._errs.values():
                lbl.configure(text="")

            res = validate_checkout_fields(name, addr, phone, city, postal_code)
            if not res.is_valid:
                for e in res.errors:
                    el = e.lower()
                    if "nama" in el:
                        self._errs["name"].configure(text=e)
                    elif "alamat" in el:
                        self._errs["address"].configure(text=e)
                    elif "telepon" in el:
                        self._errs["phone"].configure(text=e)
                    elif "kota" in el:
                        self._errs["city"].configure(text=e)
                    elif "kode pos" in el:
                        self._errs["postal"].configure(text=e)
                return

            for it in self.app.cart:
                p = self.app.db.get_product_by_id(it.product_id)
                if not p or p["stock"] < it.qty:
                    avail = p["stock"] if p else 0
                    mb.showerror(
                        "Stok Tidak Mencukupi",
                        f"Stok '{it.name}' tidak mencukupi (tersisa {avail}, diminta {it.qty}).\n"
                        "Keranjang dan ringkasan belanja akan diperbarui.",
                        parent=self,
                    )
                    self.app.sync_cart_with_database()
                    self._render_summary()
                    return

            sc = self._ship_cost()
            totals = compute_cart_totals(self.app.cart, sc)
            courier = self.SHIP_NAMES.get(self._ship_var.get(), self._ship_var.get())
            pay_method = self._pay_var.get()

            confirmed = mb.askyesno(
                "Konfirmasi Pembayaran",
                f"Pastikan detail pesanan Anda sudah benar:\n\n"
                f"Penerima: {name} ({phone})\n"
                f"Pengiriman: {courier}\n"
                f"Metode Pembayaran: {pay_method}\n"
                f"Total Pembayaran: {rp(totals.total_payment)}\n\n"
                f"Lanjutkan pembayaran sekarang?",
                parent=self,
            )
            if not confirmed:
                return

            idata = [
                {
                    "product_id": i.product_id,
                    "name": i.name,
                    "unit_price": i.unit_price,
                    "original_price": i.original_price,
                    "qty": i.qty,
                }
                for i in self.app.cart
            ]
            order = {
                "user_id": self.app.current_user["id"] if self.app.current_user else None,
                "buyer_name": name,
                "address": addr,
                "phone": phone,
                "city": city,
                "postal_code": postal_code,
                "courier": courier,
                "payment_method": pay_method,
                "shipping_cost": sc,
                "total_discount": totals.total_discount,
                "total_payment": totals.total_payment,
                "created_at": datetime.now().isoformat(sep=" ", timespec="seconds"),
                "items_json": json.dumps(idata, ensure_ascii=False),
            }
            su = [
                (i.product_id, i.qty, i.unit_price, i.original_price)
                for i in self.app.cart
            ]
            try:
                oid = self.app.db.checkout_transaction(order, su)
            except sqlite3.IntegrityError as err:
                mb.showerror("Gagal Checkout", str(err), parent=self)
                self.app.sync_cart_with_database()
                self._render_summary()
                return
            except sqlite3.Error:
                mb.showerror("Gagal Checkout", "Terjadi kesalahan database.", parent=self)
                self.app.sync_cart_with_database()
                self._render_summary()
                return

            saved = self.app.db.get_order_by_id(oid)
            self.app.clear_cart()
            navigated = True
            if saved:
                self.app.show_page(InvoicePage, saved)
            else:
                self.app.go_home()
        finally:
            if not navigated:
                self._set_processing(False)


class CartPage(ctk.CTkFrame):
    MAX_W = 860

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=BG, corner_radius=0)
        self.app = app
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)

        hdr = _card(self)
        hdr.grid(row=0, column=0, sticky="ew", padx=4, pady=(0, 8))
        hdr.grid_columnconfigure(0, weight=1)
        _lbl(hdr, "Keranjang Belanja", size=FS7, bold=True, color=TEXT_H).grid(
            row=0, column=0, padx=20, pady=16, sticky="w"
        )

        self._scroll = ctk.CTkScrollableFrame(self, fg_color=BG)
        self._scroll.grid(row=1, column=0, sticky="nsew")
        self._scroll.grid_columnconfigure(0, weight=1)

        footer = _card(self)
        footer.grid(row=2, column=0, sticky="ew", padx=4, pady=(8, 4))
        footer.grid_columnconfigure(0, weight=1)
        self._totals_f = ctk.CTkFrame(footer, fg_color="transparent")
        self._totals_f.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 10))
        self._totals_f.grid_columnconfigure(1, weight=1)
        self._checkout_btn = _btn(
            footer, "Lanjut Checkout  →", self._checkout, h=46, fs=FS5
        )
        self._checkout_btn.grid(row=1, column=0, padx=18, pady=(0, 16), sticky="ew")
        self._refresh()

    def _refresh(self):
        for w in self._scroll.winfo_children():
            w.destroy()
        cart = self.app.cart
        if not cart:
            empty_card = _card(self._scroll)
            empty_card.grid(row=0, column=0, sticky="ew", padx=4, pady=12)
            _lbl(
                empty_card,
                "Keranjang masih kosong.\nYuk, mulai belanja!",
                size=FS5,
                color=TEXT_M,
                justify="center",
            ).pack(pady=48)
            self._checkout_btn.configure(state="disabled", fg_color=DISABLED_BG)
        else:
            self._checkout_btn.configure(state="normal", fg_color=BRAND)
            for i, item in enumerate(cart):
                self._item_row(i, item)
        self._render_totals()

    def _item_row(self, row, item):
        c = _card(self._scroll)
        c.grid(row=row, column=0, sticky="ew", padx=4, pady=(4 if row == 0 else 6, 6))
        c.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(c, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 2))
        top.grid_columnconfigure(0, weight=1)
        _lbl(
            top,
            item.name,
            size=FS4,
            bold=True,
            color=TEXT_H,
            wraplength=520,
            anchor="w",
            justify="left",
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(
            top,
            text="✕",
            width=30,
            height=30,
            fg_color=CHIP_BG,
            hover_color=DANGER_BG,
            text_color=TEXT_M,
            corner_radius=R8,
            font=ctk.CTkFont(size=FS3, weight="bold"),
            command=lambda p=item.product_id: self._remove(p),
        ).grid(row=0, column=1)

        _lbl(c, f"{rp(item.unit_price)} / item", size=FS3, color=TEXT_M).grid(
            row=1, column=0, padx=16, pady=(0, 10), sticky="w"
        )
        _sep(c, 2, padx=16, pady=0)

        btm = ctk.CTkFrame(c, fg_color="transparent")
        btm.grid(row=3, column=0, sticky="ew", padx=16, pady=(10, 14))
        btm.grid_columnconfigure(0, weight=1)
        _lbl(btm, rp(item.unit_price * item.qty), size=FS7, bold=True, color=BRAND).grid(
            row=0, column=0, sticky="w"
        )

        step = ctk.CTkFrame(
            btm, fg_color=WHITE, corner_radius=R8, border_width=1, border_color=BORDER_STRONG
        )
        step.grid(row=0, column=1, sticky="e")
        ctk.CTkButton(
            step,
            text="-",
            width=34,
            height=34,
            fg_color="transparent",
            hover_color=BRAND_LIGHT,
            text_color=TEXT_H,
            font=ctk.CTkFont(size=FS7, weight="bold"),
            corner_radius=6,
            command=lambda p=item.product_id: self._qty(p, -1),
        ).grid(row=0, column=0, padx=2, pady=2)
        _lbl(step, str(item.qty), size=FS5, bold=True, color=TEXT_H, width=38).grid(
            row=0, column=1, padx=2
        )
        at_max = item.qty >= item.stock
        ctk.CTkButton(
            step,
            text="+",
            width=34,
            height=34,
            fg_color="transparent",
            hover_color=BRAND_LIGHT,
            text_color=DISABLED_BG if at_max else TEXT_H,
            font=ctk.CTkFont(size=FS7, weight="bold"),
            corner_radius=6,
            state="disabled" if at_max else "normal",
            command=lambda p=item.product_id: self._qty(p, +1),
        ).grid(row=0, column=2, padx=2, pady=2)

    def _render_totals(self):
        for w in self._totals_f.winfo_children():
            w.destroy()
        t = self.app.get_cart_total()
        for i, (label_text, val_text, col) in enumerate(
            [
                ("Subtotal (harga asli)", rp(t.subtotal_original), TEXT_M),
                ("Total Hemat", f"- {rp(t.total_discount)}", SUCCESS),
                ("Total (sebelum ongkir)", rp(t.total_payment), TEXT_H),
            ]
        ):
            _lbl(self._totals_f, label_text, size=FS3, color=TEXT_M).grid(
                row=i, column=0, pady=2, sticky="w"
            )
            _lbl(self._totals_f, val_text, size=FS3 if i < 2 else FS5, bold=True, color=col).grid(
                row=i, column=1, pady=2, sticky="e"
            )

    def _remove(self, pid):
        self.app.remove_from_cart(pid)
        self._refresh()

    def _qty(self, pid, delta):
        self.app.update_cart_qty(pid, delta)
        self._refresh()

    def _checkout(self):
        self.app.show_page(CheckoutPage)


class ProductDetailPage(ctk.CTkFrame):
    """Halaman Detail Produk 2-kolom (40% gambar proporsional / 60% info, spesifikasi, action bar)."""

    MAX_W = 1120

    def __init__(self, parent, app, product):
        super().__init__(parent, fg_color=BG, corner_radius=0)
        self.app = app
        self.product = product
        self._stock = max(0, product.get("stock", 0))
        self._qty = 1 if self._stock > 0 else 0
        self._wrap_targets = []
        self._resize_job = None
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=2, uniform="detail_cols")  # 40% Kolom Kiri
        self.grid_columnconfigure(1, weight=3, uniform="detail_cols")  # 60% Kolom Kanan
        self.grid_rowconfigure(0, weight=1)

        # ---------- KOLOM KIRI (40%): Card putih gambar proporsional
        left_card = _card(self)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12), pady=4)
        left_card.grid_columnconfigure(0, weight=1)
        left_card.grid_rowconfigure(0, weight=1)

        img_wrap = ctk.CTkFrame(left_card, fg_color=WHITE, corner_radius=R8)
        img_wrap.grid(row=0, column=0, sticky="nsew", padx=24, pady=24)
        img_wrap.grid_columnconfigure(0, weight=1)
        img_wrap.grid_rowconfigure(0, weight=1)

        try:
            img = _product_img(self.product, 360, 420)
            ctk.CTkLabel(img_wrap, image=img, text="", fg_color=WHITE).grid(
                row=0, column=0, sticky="nsew"
            )
        except Exception:
            ctk.CTkFrame(
                img_wrap,
                fg_color=self.product.get("placeholder_color", "#CCCCCC"),
                height=320,
                corner_radius=R8,
            ).grid(row=0, column=0, sticky="ew")

        _sep(left_card, 1, padx=20, pady=0)
        assurance = ctk.CTkFrame(left_card, fg_color="transparent")
        assurance.grid(row=2, column=0, sticky="ew", padx=20, pady=12)
        _lbl(
            assurance,
            "✓  Produk 100% Original Gramedia  •  Pengiriman Aman",
            size=FS2,
            color=TEXT_M,
            anchor="center",
        ).pack(fill="x")

        # ---------- KOLOM KANAN (60%): Card putih detail lengkap + action bar
        right_card = _card(self)
        right_card.grid(row=0, column=1, sticky="nsew", padx=(12, 0), pady=4)
        right_card.grid_columnconfigure(0, weight=1)
        right_card.grid_rowconfigure(0, weight=1)
        right_card.grid_rowconfigure(1, weight=0)
        right_card.grid_rowconfigure(2, weight=0)

        sc = ctk.CTkScrollableFrame(
            right_card,
            fg_color=WHITE,
            corner_radius=R12,
            scrollbar_button_color="#CBD5E1",
            scrollbar_button_hover_color=TEXT_M,
        )
        sc.grid(row=0, column=0, sticky="nsew", padx=8, pady=(8, 0))
        sc.grid_columnconfigure(0, weight=1)
        self._right_scroll = sc
        sc.bind("<Configure>", self._schedule_wrap_update)

        r = 0
        cat = self.product.get("category", "")
        if cat:
            crumb = ctk.CTkFrame(sc, fg_color="transparent")
            crumb.grid(row=r, column=0, padx=18, pady=(12, 8), sticky="w")
            _lbl(crumb, "Beranda  ›  ", size=FS2, color=TEXT_M).grid(row=0, column=0)
            ctk.CTkLabel(
                crumb,
                text=f"  {cat}  ",
                fg_color=BRAND_LIGHT,
                text_color=BRAND,
                corner_radius=RPILL,
                height=26,
                font=ctk.CTkFont(size=FS2, weight="bold"),
            ).grid(row=0, column=1)
            r += 1

        # Penulis / Brand tepat di atas judul
        brand_name = self.product.get("author_brand", "")
        if brand_name:
            _lbl(sc, brand_name, size=FS5, color=TEXT_M, anchor="w").grid(
                row=r, column=0, padx=18, pady=(0, 4), sticky="w"
            )
            r += 1

        # Judul Produk besar (22pt bold) dengan word-wrap penuh agar tidak terpotong
        title_lbl = _lbl(
            sc,
            self.product.get("name", ""),
            size=FS9,
            bold=True,
            color=TEXT_H,
            wraplength=520,
            justify="left",
            anchor="w",
        )
        title_lbl.grid(row=r, column=0, padx=18, pady=(0, 8), sticky="ew")
        self._wrap_targets.append(title_lbl)
        r += 1

        # Baris Rating & Jumlah Terjual
        rating = self.product.get("rating", 0)
        sold = self.product.get("total_sold", 0)
        full_stars = int(round(rating))
        stars_str = "★" * full_stars + "☆" * max(0, 5 - full_stars)
        rw = ctk.CTkFrame(sc, fg_color="transparent")
        rw.grid(row=r, column=0, padx=18, pady=(0, 12), sticky="w")
        r += 1
        _lbl(rw, stars_str, size=FS5, color=GOLD).grid(row=0, column=0)
        _lbl(
            rw,
            f"  {rating}   •   {sold:,} terjual".replace(",", "."),
            size=FS3,
            color=TEXT_M,
        ).grid(row=0, column=1)

        # Area Harga dinamis & rapi
        disc = self.product.get("discount_percent", 0) or 0
        dprice = self.product.get("discounted_price", 0) or 0
        oprice = self.product.get("original_price", 0) or 0
        has_disc = _has_discount(self.product)

        price_box = ctk.CTkFrame(sc, fg_color="transparent")
        price_box.grid(row=r, column=0, padx=18, pady=(2, 14), sticky="w")
        r += 1

        price_row = ctk.CTkFrame(price_box, fg_color="transparent")
        price_row.grid(row=0, column=0, sticky="w")
        _lbl(price_row, rp(dprice), size=FS10, bold=True, color=BRAND).grid(row=0, column=0)
        if has_disc:
            ctk.CTkLabel(
                price_row,
                text=f"  -{disc}%  ",
                fg_color=DISC_RED,
                text_color=WHITE,
                corner_radius=R4,
                height=24,
                font=ctk.CTkFont(size=FS2, weight="bold"),
            ).grid(row=0, column=1, padx=(12, 0))
            _lbl(
                price_box,
                rp(oprice),
                size=FS4,
                overstrike=True,
                color=TEXT_M,
                anchor="w",
            ).grid(row=1, column=0, pady=(4, 0), sticky="w")

        # Garis pemisah tipis
        _sep(sc, r, padx=18, pady=4)
        r += 1

        # Section Deskripsi Produk
        _lbl(sc, "Deskripsi Produk", size=FS5, bold=True, color=TEXT_H, anchor="w").grid(
            row=r, column=0, padx=18, pady=(12, 6), sticky="w"
        )
        r += 1
        desc = self.product.get("description", "") or "Tidak ada deskripsi tersedia."
        desc_lbl = _lbl(
            sc,
            desc,
            size=FS4,
            color=TEXT_B,
            wraplength=520,
            justify="left",
            anchor="w",
        )
        desc_lbl.grid(row=r, column=0, padx=18, pady=(0, 16), sticky="ew")
        self._wrap_targets.append(desc_lbl)
        r += 1

        # Section Detail Spesifikasi
        _lbl(sc, "Detail Spesifikasi", size=FS5, bold=True, color=TEXT_H, anchor="w").grid(
            row=r, column=0, padx=18, pady=(4, 8), sticky="w"
        )
        r += 1

        spec_card = ctk.CTkFrame(
            sc, fg_color=BG, corner_radius=R8, border_width=1, border_color=BORDER
        )
        spec_card.grid(row=r, column=0, padx=18, pady=(0, 18), sticky="ew")
        spec_card.grid_columnconfigure(0, weight=0, minsize=140)
        spec_card.grid_columnconfigure(1, weight=1)
        r += 1

        stock_text = f"{self._stock} buah tersedia" if self._stock > 0 else "Stok habis"
        stock_color = SUCCESS if self._stock > 0 else DANGER
        specs = [
            ("Stok", stock_text, stock_color),
            ("Penerbit / Brand", brand_name or "-", TEXT_H),
            ("Kategori", cat or "-", TEXT_H),
        ]
        for idx, (k, val, val_color) in enumerate(specs):
            top_pad = 12 if idx == 0 else 6
            btm_pad = 12 if idx == len(specs) - 1 else 6
            _lbl(spec_card, k, size=FS3, color=TEXT_M, anchor="w").grid(
                row=idx, column=0, padx=(14, 12), pady=(top_pad, btm_pad), sticky="w"
            )
            _lbl(spec_card, val, size=FS3, bold=True, color=val_color, anchor="w").grid(
                row=idx, column=1, padx=(0, 14), pady=(top_pad, btm_pad), sticky="w"
            )

        # ---------- ACTION BAR DI BAGIAN BAWAH
        _sep(right_card, 1, padx=0, pady=0)
        action_bar = ctk.CTkFrame(right_card, fg_color=WHITE, corner_radius=0)
        action_bar.grid(row=2, column=0, sticky="ew", padx=22, pady=16)
        action_bar.grid_columnconfigure(1, weight=1)
        action_bar.grid_columnconfigure(2, weight=0)

        step = ctk.CTkFrame(
            action_bar,
            fg_color=WHITE,
            corner_radius=R8,
            border_width=1,
            border_color=BORDER_STRONG,
        )
        step.grid(row=0, column=0, sticky="w")
        self._dec = ctk.CTkButton(
            step,
            text="-",
            width=38,
            height=40,
            fg_color="transparent",
            hover_color=BRAND_LIGHT,
            text_color=TEXT_H,
            font=ctk.CTkFont(size=FS7, weight="bold"),
            corner_radius=6,
            command=self._dec_fn,
        )
        self._dec.grid(row=0, column=0, padx=2, pady=2)
        self._qlbl = _lbl(step, str(self._qty), size=FS5, bold=True, color=TEXT_H, width=42)
        self._qlbl.grid(row=0, column=1, padx=2)
        self._inc = ctk.CTkButton(
            step,
            text="+",
            width=38,
            height=40,
            fg_color="transparent",
            hover_color=BRAND_LIGHT,
            text_color=TEXT_H,
            font=ctk.CTkFont(size=FS7, weight="bold"),
            corner_radius=6,
            command=self._inc_fn,
        )
        self._inc.grid(row=0, column=2, padx=2, pady=2)
        self._update_btns()

        if self._stock > 0:
            _btn(
                action_bar,
                "  + Masukkan Keranjang  ",
                self._add,
                h=44,
                fs=FS4,
            ).grid(row=0, column=1, padx=(14, 10), sticky="ew")
            _btn(
                action_bar,
                "  Beli Sekarang  ",
                self._buy_now,
                filled=False,
                h=44,
                w=148,
                fs=FS4,
            ).grid(row=0, column=2, sticky="e")
        else:
            _btn(
                action_bar,
                "  Stok Habis  ",
                self._add,
                h=44,
                fs=FS4,
                state="disabled",
                fg_color=DISABLED_BG,
            ).grid(row=0, column=1, columnspan=2, padx=(14, 0), sticky="ew")

    def _schedule_wrap_update(self, event=None):
        if self._resize_job:
            self.after_cancel(self._resize_job)
        width = event.width if event else self._right_scroll.winfo_width()
        self._resize_job = self.after(30, lambda w=width: self._apply_wrap(w))

    def _apply_wrap(self, width):
        self._resize_job = None
        if width <= 80:
            return
        wrap_w = max(240, width - 56)
        for lbl in self._wrap_targets:
            if lbl.winfo_exists():
                lbl.configure(wraplength=wrap_w)

    def _dec_fn(self):
        self._qty = apply_qty_click(self._qty, "dec", self._stock)
        self._qlbl.configure(text=str(self._qty))
        self._update_btns()

    def _inc_fn(self):
        self._qty = apply_qty_click(self._qty, "inc", self._stock)
        self._qlbl.configure(text=str(self._qty))
        self._update_btns()

    def _update_btns(self):
        if self._stock <= 0:
            self._dec.configure(state="disabled")
            self._inc.configure(state="disabled")
            return
        self._dec.configure(state="disabled" if self._qty <= 1 else "normal")
        self._inc.configure(state="disabled" if self._qty >= self._stock else "normal")

    def _add(self):
        if self._stock > 0 and self._qty > 0:
            self.app.add_to_cart(self.product, self._qty)

    def _buy_now(self):
        if self._stock > 0 and self._qty > 0:
            self.app.buy_now(self.product, self._qty)


class ProductCard(ctk.CTkFrame):
    IMG_W, IMG_H = 210, 156

    def __init__(self, parent, app, product, **kwargs):
        super().__init__(
            parent,
            fg_color=WHITE,
            corner_radius=R12,
            border_width=1,
            border_color=BORDER,
            **kwargs,
        )
        self.app = app
        self.product = product
        self._build()
        self.bind("<Enter>", lambda _e: self.configure(border_color=BRAND))
        self.bind("<Leave>", lambda _e: self.configure(border_color=BORDER))

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        img_box = ctk.CTkFrame(self, fg_color=WHITE, height=self.IMG_H + 16, corner_radius=R12)
        img_box.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 0))
        img_box.grid_propagate(False)
        img_box.grid_columnconfigure(0, weight=1)
        img_box.grid_rowconfigure(0, weight=1)

        try:
            img = _product_img(self.product, self.IMG_W, self.IMG_H)
            img_lbl = ctk.CTkLabel(img_box, image=img, text="", fg_color=WHITE, cursor="hand2")
            img_lbl.grid(row=0, column=0)
            img_lbl.bind("<Button-1>", lambda _e: self._detail())
        except Exception:
            ctk.CTkFrame(
                img_box,
                fg_color=self.product.get("placeholder_color", "#CCCCCC"),
                height=self.IMG_H,
                corner_radius=R8,
            ).grid(row=0, column=0, sticky="ew")

        disc = self.product.get("discount_percent", 0) or 0
        if _has_discount(self.product):
            ctk.CTkLabel(
                self,
                text=f" -{disc}% ",
                fg_color=DISC_RED,
                text_color=WHITE,
                corner_radius=R4,
                height=22,
                font=ctk.CTkFont(size=FS2, weight="bold"),
            ).place(x=12, y=12)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="new", padx=14, pady=(8, 0))
        body.grid_columnconfigure(0, weight=1)
        _lbl(body, self.product.get("author_brand", ""), size=FS2, color=TEXT_M, anchor="w").grid(
            row=0, column=0, sticky="w"
        )
        name_lbl = _lbl(
            body,
            self.product.get("name", ""),
            size=FS3,
            bold=True,
            color=TEXT_H,
            wraplength=200,
            justify="left",
            anchor="w",
            cursor="hand2",
        )
        name_lbl.grid(row=1, column=0, sticky="w", pady=(3, 6))
        name_lbl.bind("<Button-1>", lambda _e: self._detail())

        dp = self.product.get("discounted_price", 0)
        op = self.product.get("original_price", 0)
        _lbl(body, rp(dp), size=FS5, bold=True, color=BRAND, anchor="w").grid(
            row=2, column=0, sticky="w"
        )
        if _has_discount(self.product):
            _lbl(body, rp(op), size=FS2, overstrike=True, color=TEXT_M, anchor="w").grid(
                row=3, column=0, sticky="w"
            )

        rating = self.product.get("rating", 0)
        sold = self.product.get("total_sold", 0)
        _lbl(
            body,
            f"★ {rating}  •  {sold:,} terjual".replace(",", "."),
            size=FS2,
            color=TEXT_M,
            anchor="w",
        ).grid(row=4, column=0, sticky="w", pady=(6, 0))

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.grid(row=2, column=0, sticky="ew", padx=12, pady=(12, 12))
        btns.grid_columnconfigure((0, 1), weight=1)
        _btn(btns, "Detail", self._detail, filled=False, h=34, fs=FS3).grid(
            row=0, column=0, padx=(0, 4), sticky="ew"
        )

        stock = self.product.get("stock", 0)
        if stock > 0:
            _btn(btns, "+ Keranjang", self._add, h=34, fs=FS3).grid(
                row=0, column=1, padx=(4, 0), sticky="ew"
            )
        else:
            _btn(
                btns,
                "Stok Habis",
                self._add,
                h=34,
                fs=FS3,
                state="disabled",
                fg_color=DISABLED_BG,
            ).grid(row=0, column=1, padx=(4, 0), sticky="ew")

    def _add(self):
        if self.product.get("stock", 0) > 0:
            self.app.add_to_cart(self.product, 1)

    def _detail(self):
        if hasattr(self.app, "open_product_detail"):
            self.app.open_product_detail(self.product)


class ProductGridFrame(ctk.CTkFrame):
    COLS = 4

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.app = app
        self._cards = []
        self.refresh_products()

    def refresh_products(self, keyword="", category=""):
        for c in self._cards:
            c.destroy()
        self._cards.clear()
        for w in self.winfo_children():
            w.destroy()

        db_cat = category if category and category != "Semua" else None
        products = self.app.db.get_products(category=db_cat)
        if keyword:
            kw = keyword.lower()
            products = [
                p
                for p in products
                if kw in p["name"].lower() or kw in p["author_brand"].lower()
            ]
        if self.app.active_filters.get("discounted_only", False):
            products = [p for p in products if _has_discount(p)]

        if not products:
            _lbl(self, "Tidak ada produk yang ditemukan.", size=FS5, color=TEXT_M).grid(
                row=0, column=0, columnspan=4, pady=60
            )
            return

        for col in range(self.COLS):
            self.grid_columnconfigure(col, weight=1, uniform="grid_col")

        for i, p in enumerate(products):
            row, col = i // self.COLS, i % self.COLS
            card = ProductCard(self, self.app, p)
            card.grid(row=row, column=col, padx=8, pady=8, sticky="nsew")
            self._cards.append(card)


class CategoryRowFrame(ctk.CTkFrame):
    CATS = ["Semua", "Buku Terlaris", "Tas & Aksesoris", "Alat Tulis", "Mainan & Koleksi"]

    def __init__(self, parent, app, **kwargs):
        super().__init__(
            parent,
            fg_color=WHITE,
            corner_radius=R12,
            border_width=1,
            border_color=BORDER,
            **kwargs,
        )
        self.app = app
        self._active = "Semua"
        self._btns = {}
        self._build()

    def _build(self):
        for col, cat in enumerate(self.CATS):
            active = cat == self._active
            b = ctk.CTkButton(
                self,
                text=cat,
                fg_color=BRAND if active else CHIP_BG,
                hover_color=BRAND_DARK if active else BRAND_LIGHT,
                text_color=WHITE if active else TEXT_B,
                corner_radius=RPILL,
                border_width=0,
                font=ctk.CTkFont(size=FS3, weight="bold" if active else "normal"),
                height=34,
                command=lambda c=cat: self._click(c),
            )
            b.grid(row=0, column=col, padx=(12 if col == 0 else 5, 5), pady=10)
            self._btns[cat] = b

    def set_active(self, cat):
        for c, b in self._btns.items():
            active = c == cat
            b.configure(
                fg_color=BRAND if active else CHIP_BG,
                hover_color=BRAND_DARK if active else BRAND_LIGHT,
                text_color=WHITE if active else TEXT_B,
                font=ctk.CTkFont(size=FS3, weight="bold" if active else "normal"),
            )
        self._active = cat

    def _click(self, cat):
        self.set_active(cat)
        if hasattr(self.app, "on_category_select"):
            self.app.on_category_select(cat)


class PromoBannerFrame(ctk.CTkFrame):
    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, fg_color=BRAND, corner_radius=R12, height=190, **kwargs)
        self.app = app
        self.grid_propagate(False)
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.place(relx=0, rely=0.5, anchor="w", x=36)
        ctk.CTkFrame(left, fg_color=WHITE, width=54, height=4, corner_radius=2).grid(
            row=0, sticky="w", pady=(0, 10)
        )
        _lbl(left, "Year End Sale", size=FS10, bold=True, color=WHITE).grid(row=1, sticky="w")
        _lbl(left, "Diskon hingga 60% untuk produk pilihan!", size=FS5, color="#E8F1FA").grid(
            row=2, pady=(4, 16), sticky="w"
        )
        ctk.CTkButton(
            left,
            text="Lihat Semua Promo  →",
            fg_color=WHITE,
            hover_color="#E2E8F0",
            text_color=BRAND,
            font=ctk.CTkFont(size=FS3, weight="bold"),
            corner_radius=RPILL,
            height=38,
            command=self._shop,
        ).grid(row=3, sticky="w")

    def _shop(self):
        if hasattr(self.app, "homepage"):
            self.app.homepage.cat_row.set_active("Semua")
        if hasattr(self.app, "active_filters"):
            self.app.active_filters["category"] = ""
            self.app.active_filters["keyword"] = ""
            self.app.header.clear_search()
            self.app.active_filters["discounted_only"] = True
            self.app.refresh_products()


class HomePageFrame(ctk.CTkScrollableFrame):
    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, fg_color=BG, **kwargs)
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self._build()

    def _build(self):
        self.banner = PromoBannerFrame(self, self.app)
        self.banner.grid(row=0, column=0, sticky="ew", padx=20, pady=(18, 10))
        self.cat_row = CategoryRowFrame(self, self.app)
        self.cat_row.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 10))

        sec_hdr = ctk.CTkFrame(self, fg_color="transparent")
        sec_hdr.grid(row=2, column=0, sticky="ew", padx=22, pady=(6, 4))
        sec_hdr.grid_columnconfigure(0, weight=1)
        self.section_lbl = ctk.CTkLabel(
            sec_hdr,
            text="Semua Produk",
            font=ctk.CTkFont(size=FS7, weight="bold"),
            text_color=TEXT_H,
        )
        self.section_lbl.grid(row=0, column=0, sticky="w")
        self.reset_filter_btn = _btn(
            sec_hdr,
            "Reset Filter",
            self.app.reset_filters,
            filled=False,
            h=28,
            w=104,
            fs=FS2,
        )

        self.product_grid = ProductGridFrame(self, self.app)
        self.product_grid.grid(row=3, column=0, sticky="nsew", padx=14, pady=(0, 24))


class HeaderFrame(ctk.CTkFrame):
    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, fg_color=WHITE, corner_radius=0, **kwargs)
        self.app = app
        self._build()

    def _build(self):
        self.grid_columnconfigure(1, weight=1)

        lg = ctk.CTkFrame(self, fg_color="transparent", cursor="hand2")
        lg.grid(row=0, column=0, padx=(20, 12), pady=12)
        self.after(100, lambda: self._bind_home(lg))
        self._logo_image = _gramedia_logo(36)
        if self._logo_image:
            ctk.CTkLabel(lg, image=self._logo_image, text="", cursor="hand2").grid(row=0, column=0)
        else:
            ctk.CTkLabel(
                lg,
                text="G",
                font=ctk.CTkFont(size=FS7, weight="bold"),
                fg_color=BRAND,
                text_color=WHITE,
                corner_radius=R8,
                width=36,
                height=36,
                cursor="hand2",
            ).grid(row=0, column=0)
        ctk.CTkLabel(
            lg,
            text="Gramedia.com",
            font=ctk.CTkFont(family="Arial", size=17, weight="bold"),
            text_color=BRAND,
            cursor="hand2",
        ).grid(row=0, column=1, padx=(8, 0))

        sf = ctk.CTkFrame(
            self,
            fg_color=CHIP_BG,
            corner_radius=RPILL,
            border_width=1,
            border_color=BORDER,
        )
        sf.grid(row=0, column=1, padx=8, pady=12, sticky="ew")
        sf.grid_columnconfigure(0, weight=1)
        self._search = ctk.CTkEntry(
            sf,
            placeholder_text="Cari produk, judul, penulis...",
            font=ctk.CTkFont(size=FS3),
            height=36,
            fg_color="transparent",
            border_width=0,
            text_color=TEXT_H,
        )
        self._search.grid(row=0, column=0, sticky="ew", padx=(14, 4))
        self._search.bind("<Return>", lambda _e: self._do_search())
        ctk.CTkButton(
            sf,
            text="Cari",
            width=66,
            height=28,
            fg_color=BRAND,
            hover_color=BRAND_DARK,
            text_color=WHITE,
            font=ctk.CTkFont(size=FS3, weight="bold"),
            corner_radius=RPILL,
            command=self._do_search,
        ).grid(row=0, column=1, padx=4)

        self._cart_btn = ctk.CTkButton(
            self,
            text="Keranjang  0",
            fg_color=BRAND,
            hover_color=BRAND_DARK,
            text_color=WHITE,
            font=ctk.CTkFont(size=FS3, weight="bold"),
            corner_radius=R8,
            width=116,
            height=36,
            command=lambda: self.app.open_cart() if hasattr(self.app, "open_cart") else None,
        )
        self._cart_btn.grid(row=0, column=2, padx=4, pady=12)

        ctk.CTkButton(
            self,
            text="Pesanan",
            fg_color="transparent",
            hover_color=BRAND_LIGHT,
            text_color=TEXT_B,
            font=ctk.CTkFont(size=FS3, weight="bold"),
            corner_radius=R8,
            width=76,
            height=36,
            command=lambda: self.app.open_order_history()
            if hasattr(self.app, "open_order_history")
            else None,
        ).grid(row=0, column=3, padx=4, pady=12)

        self._auth = ctk.CTkFrame(self, fg_color="transparent")
        self._auth.grid(row=0, column=4, padx=(4, 20), pady=12)
        self._render_auth()

    def _render_auth(self):
        for w in self._auth.winfo_children():
            w.destroy()
        user = getattr(self.app, "current_user", None)
        if user is None:
            _btn(self._auth, "Masuk", lambda: self.app.open_login(), filled=False, h=36, w=78).grid(
                row=0, column=0, padx=(0, 6)
            )
            _btn(self._auth, "Daftar", lambda: self.app.open_register(), h=36, w=78).grid(
                row=0, column=1
            )
        else:
            short = user["name"].split()[0]
            _lbl(self._auth, f"Halo, {short}", size=FS3, bold=True, color=BRAND_NAV).grid(
                row=0, column=0, padx=(0, 8)
            )
            ctk.CTkButton(
                self._auth,
                text="Keluar",
                fg_color=DANGER_BG,
                hover_color="#FEE2E2",
                text_color=DANGER,
                font=ctk.CTkFont(size=FS3, weight="bold"),
                corner_radius=R8,
                width=72,
                height=32,
                command=lambda: self.app.logout(),
            ).grid(row=0, column=1)

    def _bind_home(self, widget):
        for w in [widget, *widget.winfo_children()]:
            w.bind("<Button-1>", lambda _e: self.app.go_home())

    def clear_search(self):
        if self._search.get():
            self._search.delete(0, "end")

    def update_cart_badge(self, n):
        self._cart_btn.configure(text=f"Keranjang  {n}")

    def _do_search(self):
        kw = self._search.get()
        if hasattr(self.app, "on_search"):
            self.app.on_search(kw)


class GramediaApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Gramedia.com - Toko Buku Online")
        self.geometry("1200x800")
        self.minsize(1000, 660)
        self.configure(fg_color=BG)
        self.db = DatabaseManager()
        self.cart = []
        self.active_filters = {"keyword": "", "category": "", "discounted_only": False}
        self.current_user = None
        self.page = None
        self._after_login = None
        self._auth_modal = None
        self._toast = None
        self.db.init_db()
        self.db.init_users_table()
        self._build_ui()

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=0)
        self.grid_rowconfigure(2, weight=0)
        self.grid_rowconfigure(3, weight=1)
        self._topbar = ctk.CTkFrame(self, fg_color=BRAND, height=3, corner_radius=0)
        self._topbar.grid(row=0, column=0, sticky="ew")
        self.header = HeaderFrame(self, self)
        self.header.grid(row=1, column=0, sticky="ew")
        self._divider = ctk.CTkFrame(self, fg_color=BORDER, height=1, corner_radius=0)
        self._divider.grid(row=2, column=0, sticky="ew")
        self.homepage = HomePageFrame(self, self)
        self.homepage.grid(row=3, column=0, sticky="nsew")
        self.refresh_products()

    def show_page(self, cls, *args):
        if cls is CheckoutPage:
            self.sync_cart_with_database()
            if not self.cart:
                cls = CartPage
            elif not self.current_user:
                self.open_login(after_auth=CheckoutPage)
                return
        if cls is OrderHistoryPage and not self.current_user:
            self.open_login(after_auth=OrderHistoryPage)
            return

        old = self.page
        avail_w = max(920, (self.winfo_width() or 1200) - 48)
        content_w = min(cls.MAX_W, avail_w)

        page = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        page.grid(row=3, column=0, sticky="nsew")
        page.grid_columnconfigure((0, 2), weight=1)
        page.grid_columnconfigure(1, minsize=content_w)
        page.grid_rowconfigure(1, weight=1)
        _btn(
            page,
            "←  Kembali ke Beranda",
            self.go_home,
            filled=False,
            h=32,
            border_width=0,
            fg_color="transparent",
        ).grid(row=0, column=1, pady=(10, 6), sticky="w")
        page.content = cls(page, self, *args)
        page.content.grid(row=1, column=1, sticky="nsew", pady=(0, 16))

        self.homepage.grid_remove()
        self.page = page
        if old is not None:
            old.grid_remove()
            self.after(150, old.destroy)

    def go_home(self):
        old, self.page = self.page, None
        self._after_login = None
        self.homepage.grid()
        self.refresh_products()
        if old is not None:
            old.grid_remove()
            self.after(150, old.destroy)

    def _open_auth_modal(self, mode="login", after_auth=None):
        if after_auth is not None:
            self._after_login = after_auth
        if self._auth_modal is not None and self._auth_modal.winfo_exists():
            self._auth_modal.set_mode(mode)
            self._auth_modal.lift()
            self._auth_modal.focus_force()
            return
        self._auth_modal = AuthModal(self, mode=mode)

    def finish_auth(self, user):
        target, self._after_login = self._after_login, None
        self.set_current_user(user)
        self.toast(f"Selamat datang, {user['name']}!")
        if target:
            self.show_page(target)

    def toast(self, message):
        if self._toast is not None:
            self._toast.destroy()
        t = ctk.CTkLabel(
            self,
            text=f"   {message}   ",
            height=42,
            corner_radius=R8,
            fg_color=SUCCESS,
            text_color=WHITE,
            font=ctk.CTkFont(size=FS4, weight="bold"),
        )
        t.place(relx=0.5, rely=0.96, anchor="s")
        t.lift()
        self._toast = t

        def hide():
            if self._toast is t:
                self._toast = None
                t.destroy()

        self.after(1800, hide)

    def _refresh_badge(self):
        n = cart_badge_count(self.cart)
        if hasattr(self, "header"):
            self.header.update_cart_badge(n)

    def sync_cart_with_database(self):
        """Refresh cart items from the latest product stock and prices."""
        synced = []
        for item in self.cart:
            product = self.db.get_product_by_id(item.product_id)
            if product is None:
                continue
            stock = max(0, product["stock"])
            if stock <= 0:
                continue
            item.name = product["name"]
            item.unit_price = product["discounted_price"]
            item.original_price = product["original_price"]
            item.stock = stock
            item.qty = min(item.qty, stock)
            if item.qty > 0:
                synced.append(item)
        self.cart = synced
        self._refresh_badge()

    def add_to_cart(self, p, qty=1, show_toast=True):
        fresh = self.db.get_product_by_id(p["id"]) or p
        stock = fresh.get("stock", 0)
        if stock <= 0:
            return
        for it in self.cart:
            if it.product_id == fresh["id"]:
                it.stock = stock
                it.name = fresh["name"]
                it.unit_price = fresh["discounted_price"]
                it.original_price = fresh["original_price"]
                it.qty = min(it.qty, stock)
                if it.qty >= stock:
                    if show_toast:
                        self.toast("Jumlah di keranjang sudah mencapai stok")
                    return
                it.qty = min(it.qty + qty, stock)
                self._refresh_badge()
                if show_toast:
                    self.toast("Produk ditambahkan ke keranjang")
                return
        qty = min(max(qty, 1), stock)
        if qty > 0:
            self.cart.append(
                CartItem(
                    fresh["id"],
                    fresh["name"],
                    fresh["discounted_price"],
                    fresh["original_price"],
                    qty,
                    stock,
                )
            )
            if show_toast:
                self.toast("Produk ditambahkan ke keranjang")
        self._refresh_badge()

    def buy_now(self, p, qty=1):
        self.add_to_cart(p, qty=qty, show_toast=False)
        self.show_page(CheckoutPage)

    def remove_from_cart(self, pid):
        self.cart = [i for i in self.cart if i.product_id != pid]
        self._refresh_badge()

    def update_cart_qty(self, pid, delta):
        for it in self.cart:
            if it.product_id == pid:
                product = self.db.get_product_by_id(pid)
                if product is None:
                    self.cart.remove(it)
                    self._refresh_badge()
                    return
                it.stock = max(0, product["stock"])
                it.name = product["name"]
                it.unit_price = product["discounted_price"]
                it.original_price = product["original_price"]
                if it.stock <= 0:
                    self.cart.remove(it)
                    self._refresh_badge()
                    return
                it.qty = min(it.qty + delta, it.stock)
                if it.qty <= 0:
                    self.cart.remove(it)
                self._refresh_badge()
                return

    def clear_cart(self):
        self.cart.clear()
        self._refresh_badge()

    def get_cart_total(self):
        return compute_cart_totals(self.cart, 0)

    def reset_filters(self):
        self.active_filters = {"keyword": "", "category": "", "discounted_only": False}
        if hasattr(self, "header"):
            self.header.clear_search()
        if hasattr(self, "homepage"):
            self.homepage.cat_row.set_active("Semua")
        self.refresh_products()

    def on_search(self, kw):
        if self.page is not None:
            self.go_home()
        self.active_filters["keyword"] = kw
        self.active_filters["discounted_only"] = False
        self.refresh_products()

    def on_category_select(self, cat):
        self.active_filters["category"] = "" if cat in ("Semua", "Kategori") else cat
        self.active_filters["discounted_only"] = False
        self.refresh_products()

    def refresh_products(self):
        if not hasattr(self, "homepage"):
            return
        kw = self.active_filters.get("keyword", "").strip()
        cat = self.active_filters.get("category", "")
        disc_only = self.active_filters.get("discounted_only", False)

        if disc_only:
            title = "Promo Diskon Spesial"
        elif kw and cat:
            title = f"Hasil Pencarian '{kw}' di {cat}"
        elif kw:
            title = f"Hasil Pencarian: '{kw}'"
        elif cat:
            title = f"Kategori: {cat}"
        else:
            title = "Semua Produk"

        self.homepage.section_lbl.configure(text=title)
        if disc_only or kw or cat:
            self.homepage.reset_filter_btn.grid(row=0, column=1, sticky="e")
        else:
            self.homepage.reset_filter_btn.grid_remove()
        self.homepage.product_grid.refresh_products(keyword=kw, category=cat)

    def open_cart(self):
        self.sync_cart_with_database()
        self.show_page(CartPage)

    def open_product_detail(self, p):
        fresh = self.db.get_product_by_id(p["id"]) or p
        self.show_page(ProductDetailPage, fresh)

    def open_order_history(self):
        self.show_page(OrderHistoryPage)

    def open_login(self, after_auth=None):
        self._open_auth_modal("login", after_auth=after_auth)

    def open_register(self, after_auth=None):
        self._open_auth_modal("register", after_auth=after_auth)

    def set_current_user(self, user):
        self.current_user = user
        if hasattr(self, "header"):
            self.header._render_auth()

    def logout(self):
        self.clear_cart()
        self.set_current_user(None)
        self.go_home()


if __name__ == "__main__":
    app = GramediaApp()
    app.mainloop()
