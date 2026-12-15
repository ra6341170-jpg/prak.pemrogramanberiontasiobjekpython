"""
main.py -- Gramedia Desktop App
"""
import os, re as _re, sqlite3, sys
from dataclasses import dataclass
from typing import NamedTuple

import customtkinter as ctk
from PIL import Image
from database import DatabaseManager

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

BG="#F7F9FC";WHITE="#FFFFFF";BORDER="#E2E8F0";BRAND="#1A56DB";BRAND_DARK="#143FAD"
BRAND_NAV="#003F88";BRAND_LIGHT="#EBF2FF";CHIP_BG="#F0F4FA"
TEXT_H="#0F172A";TEXT_B="#334155";TEXT_M="#64748B"
SUCCESS="#15803D";DANGER="#DC2626";DANGER_BG="#FEF2F2"
GOLD="#D97706";DISC_RED="#E53E3E";GREEN_PILL="#DCFCE7";GREEN_TEXT="#15803D"
FS1=10;FS2=11;FS3=12;FS4=13;FS5=14;FS6=15;FS7=16;FS8=18;FS9=20;FS10=24
R4=4;R8=8;R12=12;RPILL=50

_ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
_GRAMEDIA_LOGO = os.path.join(_ASSETS, "logo-gramedia.png")
_PRODUCT_IMAGES = {
    "Tas Ransel Gramedia Premium":        "tas-ransel.jpg",
    "Dompet Kulit Mini":                  "dompet-kulit-mini.jpg",
    "Tas Selempang Canvas":               "tas-selempang-kanvas.jpg",
    "Tintin: Petualangan di Tanah Farao": "tintin-parao.png",
    "Tintin: Rahasia Pulau Hitam":        "tintin-pulau hitam.jpg",
    "Tintin: Di Tibet":                   "tintin-di-tibet.jpg",
    "Tintin: Kepiting Berkuku Besi":      "tintin-kepiting-berkuku-besi.jpg",
    "Pensil Mekanik Pilot 0.5mm":         "pensiil-mekanik-pilot.jpg",
    "Set Pulpen Gel Zebra":               "pulpen-zebra-gel.jpg",
    "Lego Mini Set Gramedia":             "lego-mini.png",
    "Gundam Model Kit RX-78":             "gundam-model-kit-rx78.avif",
    "Notebook Spiral A5 Gramedia":        "notebook-spiral-a5.jpg",
}
_IMG_CACHE = {}

def _crop_resize(raw, w, h):
    rw, rh = raw.size
    tr = w/h; ir = rw/rh
    if ir > tr:
        nw=int(rh*tr); l=(rw-nw)//2; raw=raw.crop((l,0,l+nw,rh))
    elif ir < tr:
        nh=int(rw/tr); t=(rh-nh)//2; raw=raw.crop((0,t,rw,t+nh))
    return raw.resize((w,h), Image.LANCZOS)

def _solid_img(color, w, h):
    return ctk.CTkImage(Image.new("RGB",(w,h),color), size=(w,h))

def _gramedia_logo(size):
    if not os.path.isfile(_GRAMEDIA_LOGO):
        return None
    with Image.open(_GRAMEDIA_LOGO) as source:
        logo=source.convert("RGBA")
    logo.thumbnail((size,size),Image.Resampling.LANCZOS)
    return ctk.CTkImage(light_image=logo,size=(size,size))

def _product_img(product, w, h):
    name=product.get("name",""); filename=_PRODUCT_IMAGES.get(name)
    key=(filename or name, w, h)
    if key in _IMG_CACHE: return _IMG_CACHE[key]
    if filename:
        path=os.path.join(_ASSETS,filename)
        if os.path.isfile(path):
            try:
                raw=Image.open(path).convert("RGB")
                raw=_crop_resize(raw,w,h)
                ci=ctk.CTkImage(light_image=raw,size=(w,h))
                _IMG_CACHE[key]=ci; return ci
            except: pass
    fb=_solid_img(product.get("placeholder_color","#CCCCCC"),w,h)
    _IMG_CACHE[key]=fb; return fb

def rp(n):
    return "Rp"+f"{n:,}".replace(",",".")

def _btn(parent, text, cmd, *, filled=True, h=36, w=None, fs=FS4, **kw):
    base = dict(fg_color=BRAND,hover_color=BRAND_DARK,text_color=WHITE,
                font=ctk.CTkFont(size=fs,weight="bold"),corner_radius=R8) if filled else            dict(fg_color="transparent",hover_color=BRAND_LIGHT,text_color=BRAND,
                border_color=BRAND,border_width=1,font=ctk.CTkFont(size=fs),corner_radius=R8)
    if w: base["width"]=w
    return ctk.CTkButton(parent,text=text,command=cmd,height=h,**base,**kw)

def _lbl(parent, text, *, size=FS4, bold=False, color=TEXT_B, **kw):
    return ctk.CTkLabel(parent,text=text,
        font=ctk.CTkFont(size=size,weight="bold" if bold else "normal"),
        text_color=color,**kw)

def _card(parent, **kw):
    return ctk.CTkFrame(parent,fg_color=WHITE,corner_radius=R12,
        border_width=1,border_color=BORDER,**kw)

def _sep(parent, row, col=0, colspan=1, padx=16, pady=4):
    ctk.CTkFrame(parent,fg_color=BORDER,height=1,corner_radius=0).grid(
        row=row,column=col,columnspan=colspan,sticky="ew",padx=padx,pady=pady)

def _is_valid_email(e):
    import re
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$",e))

@dataclass
class CartItem:
    product_id:int; name:str; unit_price:int
    original_price:int; qty:int; stock:int

@dataclass
class CartTotals:
    subtotal_original:int; total_discount:int
    subtotal_discounted:int; shipping_cost:int; total_payment:int

class ValidationResult(NamedTuple):
    is_valid:bool; errors:list

def compute_cart_totals(items, shipping_cost):
    sd=sum(i.unit_price*i.qty for i in items)
    so=sum(i.original_price*i.qty for i in items)
    return CartTotals(so,so-sd,sd,shipping_cost,sd+shipping_cost)

def compute_line_total(item): return item.unit_price*item.qty

def validate_checkout_fields(name, addr):
    e=[]
    if not name.strip(): e.append("Nama pembeli tidak boleh kosong.")
    if not addr.strip(): e.append("Alamat pengiriman tidak boleh kosong.")
    return ValidationResult(not e, e)

def cart_badge_count(cart): return sum(i.qty for i in cart)

def apply_cart_op(cart, op):
    a,pid=op.get("action"),op.get("product_id")
    if a=="add":
        for it in cart:
            if it.product_id==pid: it.qty+=op.get("qty",1); return
        cart.append(CartItem(pid,op["name"],op["unit_price"],op["original_price"],op.get("qty",1),op["stock"]))
    elif a=="remove":
        for idx,it in enumerate(cart):
            if it.product_id==pid: cart.pop(idx); return
    elif a=="update":
        q=op.get("qty",0)
        for idx,it in enumerate(cart):
            if it.product_id==pid:
                if q<=0: cart.pop(idx)
                else: it.qty=q; return

def apply_qty_click(qty, click, stock):
    if click=="inc": return min(qty+1,stock)
    if click=="dec": return max(qty-1,1)
    return qty


class _AuthBase(ctk.CTkToplevel):
    _LWIDTH = 180
    def __init__(self, app, title, geo):
        super().__init__(app)
        self.app=app; self.title(title); self.geometry(geo)
        self.resizable(False,False); self.configure(fg_color=WHITE)
        self.grab_set(); self.lift(); self.focus_force()
        self.grid_columnconfigure(0,minsize=self._LWIDTH,weight=0)
        self.grid_columnconfigure(1,weight=1); self.grid_rowconfigure(0,weight=1)
        self._left_panel(); self._right_panel()
    def _left_panel(self):
        f=ctk.CTkFrame(self,fg_color=BRAND,corner_radius=0,width=self._LWIDTH)
        f.grid(row=0,column=0,sticky="nsew"); f.grid_propagate(False)
        inner=ctk.CTkFrame(f,fg_color="transparent")
        inner.place(relx=0.5,rely=0.42,anchor="center")
        self._logo_image=_gramedia_logo(72)
        if self._logo_image:
            ctk.CTkLabel(inner,image=self._logo_image,text="",fg_color="transparent",
                corner_radius=0,width=72,height=72).pack()
        else:
            ctk.CTkLabel(inner,text="G",font=ctk.CTkFont(size=52,weight="bold"),
                fg_color=WHITE,text_color=BRAND,corner_radius=16,width=72,height=72).pack()
        ctk.CTkLabel(inner,text="Gramedia.com",
            font=ctk.CTkFont(family="Arial",size=FS6,weight="bold"),
            text_color=WHITE).pack(pady=(10,2))
        _lbl(inner,"Toko Buku\nTerpercaya",size=FS2,color="#93C5FD",justify="center").pack()
    def _right_panel(self): raise NotImplementedError

class RegisterWindow(_AuthBase):
    def __init__(self,app): super().__init__(app,"Daftar Akun Baru","600x560")
    def _right_panel(self):
        f=ctk.CTkFrame(self,fg_color=WHITE,corner_radius=0)
        f.grid(row=0,column=1,sticky="nsew"); f.grid_columnconfigure(0,weight=1)
        _lbl(f,"Buat Akun Baru",size=FS9,bold=True,color=TEXT_H).grid(row=0,column=0,padx=36,pady=(36,2),sticky="w")
        sub=ctk.CTkFrame(f,fg_color="transparent")
        sub.grid(row=1,column=0,padx=36,pady=(0,20),sticky="w")
        _lbl(sub,"Sudah punya akun?",size=FS3,color=TEXT_M).grid(row=0,column=0)
        ctk.CTkButton(sub,text=" Masuk di sini",fg_color="transparent",hover_color=BRAND_LIGHT,
            text_color=BRAND,font=ctk.CTkFont(size=FS3,weight="bold"),
            width=0,height=20,command=self._go_login).grid(row=0,column=1)
        self._entries={}; self._errs={}
        FIELDS=[("Nama Lengkap","name","Nama lengkap kamu",False),
                ("Email","email","contoh@email.com",False),
                ("Password","password","Min. 8 karakter",True),
                ("Konfirmasi Password","confirm","Ulangi password",True)]
        r=2
        for lt,key,ph,pw in FIELDS:
            _lbl(f,lt,size=FS3,bold=True,color=TEXT_B).grid(row=r,column=0,padx=36,pady=(8,2),sticky="w"); r+=1
            e=ctk.CTkEntry(f,placeholder_text=ph,height=38,font=ctk.CTkFont(size=FS4),
                fg_color=CHIP_BG,border_color=BORDER,show="*" if pw else "")
            e.grid(row=r,column=0,padx=36,sticky="ew"); self._entries[key]=e; r+=1
            el=_lbl(f,"",size=FS1,color=DANGER,anchor="w")
            el.grid(row=r,column=0,padx=36,sticky="w"); self._errs[key]=el; r+=1
        _btn(f,"Daftar Sekarang",self._submit,h=42).grid(row=r,column=0,padx=36,pady=(16,30),sticky="ew")
    def _submit(self):
        for v in self._errs.values(): v.configure(text="")
        name=self._entries["name"].get().strip(); email=self._entries["email"].get().strip()
        pw=self._entries["password"].get(); cf=self._entries["confirm"].get()
        ok=True
        if not name: self._errs["name"].configure(text="Nama tidak boleh kosong."); ok=False
        if not _is_valid_email(email): self._errs["email"].configure(text="Format email tidak valid."); ok=False
        if len(pw)<8: self._errs["password"].configure(text="Minimal 8 karakter."); ok=False
        if pw!=cf: self._errs["confirm"].configure(text="Password tidak cocok."); ok=False
        if not ok: return
        try:
            self.app.set_current_user(self.app.db.register_user(name,email,pw)); self.destroy()
        except ValueError as e: self._errs["email"].configure(text=str(e))
    def _go_login(self): self.destroy(); LoginWindow(self.app)

class LoginWindow(_AuthBase):
    def __init__(self,app): super().__init__(app,"Masuk ke Akun","600x460")
    def _right_panel(self):
        f=ctk.CTkFrame(self,fg_color=WHITE,corner_radius=0)
        f.grid(row=0,column=1,sticky="nsew"); f.grid_columnconfigure(0,weight=1)
        _lbl(f,"Selamat Datang!",size=FS9,bold=True,color=TEXT_H).grid(row=0,column=0,padx=36,pady=(40,2),sticky="w")
        _lbl(f,"Masuk untuk melanjutkan belanja",size=FS3,color=TEXT_M).grid(row=1,column=0,padx=36,pady=(0,24),sticky="w")
        self._entries={}; self._errs={}
        for r,(lt,key,ph,pw) in enumerate([("Email","email","contoh@email.com",False),("Password","password","Password kamu",True)]):
            br=2+r*3
            _lbl(f,lt,size=FS3,bold=True,color=TEXT_B).grid(row=br,column=0,padx=36,pady=(8,2),sticky="w")
            e=ctk.CTkEntry(f,placeholder_text=ph,height=38,font=ctk.CTkFont(size=FS4),
                fg_color=CHIP_BG,border_color=BORDER,show="*" if pw else "")
            e.grid(row=br+1,column=0,padx=36,sticky="ew"); e.bind("<Return>",lambda ev:self._submit()); self._entries[key]=e
            el=_lbl(f,"",size=FS1,color=DANGER,anchor="w"); el.grid(row=br+2,column=0,padx=36,sticky="w"); self._errs[key]=el
        _btn(f,"Masuk",self._submit,h=42).grid(row=8,column=0,padx=36,pady=(20,12),sticky="ew")
        sub=ctk.CTkFrame(f,fg_color="transparent"); sub.grid(row=9,column=0,padx=36,sticky="w")
        _lbl(sub,"Belum punya akun?",size=FS3,color=TEXT_M).grid(row=0,column=0)
        ctk.CTkButton(sub,text=" Daftar di sini",fg_color="transparent",hover_color=BRAND_LIGHT,
            text_color=BRAND,font=ctk.CTkFont(size=FS3,weight="bold"),
            width=0,height=20,command=self._go_register).grid(row=0,column=1)
    def _submit(self):
        for v in self._errs.values(): v.configure(text="")
        email=self._entries["email"].get().strip(); pw=self._entries["password"].get()
        if not email: self._errs["email"].configure(text="Email tidak boleh kosong."); return
        if not pw: self._errs["password"].configure(text="Password tidak boleh kosong."); return
        user=self.app.db.authenticate_user(email,pw)
        if not user: self._errs["password"].configure(text="Email atau password salah."); return
        self.app.set_current_user(user); self.destroy()
    def _go_register(self): self.destroy(); RegisterWindow(self.app)


class OrderHistoryWindow(ctk.CTkToplevel):
    def __init__(self,app):
        super().__init__(app); self.app=app
        self.title("Riwayat Pesanan"); self.geometry("640x600")
        self.resizable(False,True); self.configure(fg_color=BG)
        self.grab_set(); self.lift(); self.focus_force(); self._build()
    def _build(self):
        self.grid_columnconfigure(0,weight=1); self.grid_rowconfigure(0,weight=0); self.grid_rowconfigure(1,weight=1)
        hdr=ctk.CTkFrame(self,fg_color=WHITE,corner_radius=0,height=60)
        hdr.grid(row=0,column=0,sticky="ew"); hdr.grid_propagate(False); hdr.grid_columnconfigure(0,weight=1)
        _lbl(hdr,"Riwayat Pesanan",size=FS7,bold=True,color=TEXT_H).grid(padx=24,pady=0,sticky="w")
        body=ctk.CTkScrollableFrame(self,fg_color=BG)
        body.grid(row=1,column=0,sticky="nsew"); body.grid_columnconfigure(0,weight=1)
        orders=self.app.db.get_orders()
        if not orders:
            _lbl(body,"Belum ada pesanan.\nMulai belanja sekarang!",size=FS5,color=TEXT_M,justify="center").grid(pady=60); return
        for i,o in enumerate(orders): self._row(body,i,o)
    def _row(self,parent,row,o):
        from datetime import datetime
        try: ts=datetime.fromisoformat(o["created_at"]).strftime("%d %b %Y, %H:%M")
        except: ts=o.get("created_at","")
        c=_card(parent); c.grid(row=row,column=0,sticky="ew",padx=20,pady=(12 if row==0 else 4,4)); c.grid_columnconfigure(1,weight=1)
        ctk.CTkLabel(c,text=" Selesai ",fg_color=GREEN_PILL,text_color=GREEN_TEXT,corner_radius=RPILL,
            font=ctk.CTkFont(size=FS2,weight="bold")).grid(row=0,column=0,padx=(16,8),pady=(14,4),sticky="w")
        _lbl(c,f"Order #{o['id']}  *  {ts}",size=FS2,color=TEXT_M).grid(row=0,column=1,padx=4,pady=(14,4),sticky="w")
        _lbl(c,o.get("buyer_name",""),size=FS5,bold=True,color=TEXT_H).grid(row=1,column=0,columnspan=2,padx=16,pady=(0,2),sticky="w")
        _lbl(c,f"{o.get('payment_method','')}  -  {o.get('courier','')}",size=FS3,color=TEXT_M).grid(row=2,column=0,columnspan=2,padx=16,pady=(0,8),sticky="w")
        _sep(c,3,colspan=2,padx=16,pady=0)
        footer=ctk.CTkFrame(c,fg_color="transparent"); footer.grid(row=4,column=0,columnspan=2,padx=16,pady=(8,14),sticky="ew"); footer.grid_columnconfigure(0,weight=1)
        _lbl(footer,rp(o.get("total_payment",0)),size=FS7,bold=True,color=BRAND).grid(row=0,column=0,sticky="w")
        _btn(footer,"Lihat Detail ->",lambda x=o:InvoiceWindow(self.app,x),filled=False,h=32,w=120,fs=FS3).grid(row=0,column=1,sticky="e")

class InvoiceWindow(ctk.CTkToplevel):
    def __init__(self,app,order):
        super().__init__(app); self.app=app; self.order=order
        self.title(f"Invoice #{order.get('id','')}"); self.geometry("580x700")
        self.resizable(False,True); self.configure(fg_color=BG)
        self.grab_set(); self.lift(); self.focus_force(); self._build()
    def _build(self):
        import json
        from datetime import datetime
        self.grid_columnconfigure(0,weight=1); self.grid_rowconfigure(0,weight=0); self.grid_rowconfigure(1,weight=1); self.grid_rowconfigure(2,weight=0)
        hdr=ctk.CTkFrame(self,fg_color=BRAND,corner_radius=0,height=80)
        hdr.grid(row=0,column=0,sticky="ew"); hdr.grid_propagate(False); hdr.grid_columnconfigure(0,weight=1); hdr.grid_rowconfigure((0,1),weight=1)
        _lbl(hdr,"Pembayaran Berhasil!",size=FS7,bold=True,color=WHITE).grid(row=0,column=0,padx=24,pady=(12,0),sticky="sw")
        _lbl(hdr,f"Invoice #{self.order.get('id','')}  -  Terima kasih telah berbelanja",size=FS3,color="#93C5FD").grid(row=1,column=0,padx=24,pady=(0,12),sticky="nw")
        scroll=ctk.CTkScrollableFrame(self,fg_color=BG); scroll.grid(row=1,column=0,sticky="nsew"); scroll.grid_columnconfigure(0,weight=1)
        try: ts=datetime.fromisoformat(self.order["created_at"]).strftime("%d %B %Y, %H:%M")
        except: ts=self.order.get("created_at","")
        self._info_section(scroll,0,[("Nama Pembeli",self.order.get("buyer_name","")),("Alamat",self.order.get("address","")),("Jasa Kirim",self.order.get("courier","")),("Metode Bayar",self.order.get("payment_method","")),("Tanggal",ts)])
        _lbl(scroll,"ITEM DIBELI",size=FS2,bold=True,color=TEXT_M).grid(row=1,column=0,padx=20,pady=(16,4),sticky="w")
        c=_card(scroll); c.grid(row=2,column=0,sticky="ew",padx=16); c.grid_columnconfigure(1,weight=1)
        try: items=json.loads(self.order.get("items_json","[]"))
        except: items=[]
        for i,it in enumerate(items):
            lt=it.get("unit_price",0)*it.get("qty",0)
            _lbl(c,f"{it.get('name','')}  x{it.get('qty',0)}",size=FS4,color=TEXT_B,anchor="w").grid(row=i,column=0,padx=16,pady=(10 if i==0 else 3,3 if i<len(items)-1 else 10),sticky="w")
            _lbl(c,rp(lt),size=FS4,bold=True,color=TEXT_H).grid(row=i,column=1,padx=16,sticky="e")
        _lbl(scroll,"RINCIAN PEMBAYARAN",size=FS2,bold=True,color=TEXT_M).grid(row=3,column=0,padx=20,pady=(14,4),sticky="w")
        tc=_card(scroll); tc.grid(row=4,column=0,sticky="ew",padx=16,pady=(0,20)); tc.grid_columnconfigure(1,weight=1)
        shipping=self.order.get("shipping_cost",0); disc=self.order.get("total_discount",0); total=self.order.get("total_payment",0)
        sub_disc=total-shipping; sub_orig=sub_disc+disc
        for i,(l,v,col) in enumerate([("Subtotal",rp(sub_orig),TEXT_M),("Hemat Diskon",f"- {rp(disc)}",SUCCESS),("Ongkos Kirim",rp(shipping),TEXT_M)]):
            _lbl(tc,l,size=FS4,color=TEXT_M).grid(row=i,column=0,padx=16,pady=(10 if i==0 else 3,3),sticky="w")
            _lbl(tc,v,size=FS4,bold=True,color=col).grid(row=i,column=1,padx=16,sticky="e")
        _sep(tc,3,colspan=2,padx=16,pady=4)
        _lbl(tc,"Total Bayar",size=FS5,bold=True,color=TEXT_H).grid(row=4,column=0,padx=16,pady=(4,16),sticky="w")
        _lbl(tc,rp(total),size=FS8,bold=True,color=BRAND).grid(row=4,column=1,padx=16,pady=(4,16),sticky="e")
        _btn(self,"Kembali Belanja",self._close,h=46).grid(row=2,column=0,padx=16,pady=(0,16),sticky="ew")
    def _info_section(self,parent,row,items):
        _lbl(parent,"DETAIL PENGIRIMAN",size=FS2,bold=True,color=TEXT_M).grid(row=row,column=0,padx=20,pady=(16,4),sticky="w")
        c=_card(parent); c.grid(row=row+1,column=0,sticky="ew",padx=16); c.grid_columnconfigure(1,weight=1)
        for i,(l,v) in enumerate(items):
            _lbl(c,l,size=FS3,color=TEXT_M).grid(row=i,column=0,padx=16,pady=(10 if i==0 else 3,3 if i<len(items)-1 else 10),sticky="w")
            _lbl(c,v,size=FS3,bold=True,color=TEXT_H,wraplength=300,anchor="w").grid(row=i,column=1,padx=16,sticky="w")
    def _close(self):
        self.destroy(); self.app.lift()
        if hasattr(self.app,"homepage"): self.app.homepage.lift()
        if hasattr(self.app,"refresh_products"): self.app.refresh_products()


class CheckoutFormWindow(ctk.CTkToplevel):
    SHIP={"Reguler (Rp15.000)":15000,"Instan (Rp30.000)":30000}
    PAY=["QRIS","Virtual Account Bank","COD"]
    def __init__(self,app):
        super().__init__(app); self.app=app; self.title("Checkout"); self.geometry("720x760")
        self.resizable(False,True); self.configure(fg_color=BG)
        self.grab_set(); self.lift(); self.focus_force()
        self._ship_var=ctk.StringVar(value=list(self.SHIP.keys())[0]); self._pay_var=ctk.StringVar(value=self.PAY[0])
        self._errs={}; self._build()
    def _build(self):
        self.grid_columnconfigure(0,weight=1); self.grid_rowconfigure(0,weight=0); self.grid_rowconfigure(1,weight=1); self.grid_rowconfigure(2,weight=0)
        hdr=ctk.CTkFrame(self,fg_color=WHITE,corner_radius=0,height=60); hdr.grid(row=0,column=0,sticky="ew"); hdr.grid_propagate(False); hdr.grid_columnconfigure(0,weight=1)
        _lbl(hdr,"Checkout",size=FS7,bold=True,color=TEXT_H).grid(padx=24,pady=0,sticky="w")
        body=ctk.CTkFrame(self,fg_color="transparent"); body.grid(row=1,column=0,sticky="nsew")
        body.grid_columnconfigure(0,weight=3); body.grid_columnconfigure(1,weight=2); body.grid_rowconfigure(0,weight=1)
        form=ctk.CTkScrollableFrame(body,fg_color=BG); form.grid(row=0,column=0,sticky="nsew",padx=(12,6),pady=12); form.grid_columnconfigure(0,weight=1)
        self._build_form(form)
        right=ctk.CTkFrame(body,fg_color="transparent"); right.grid(row=0,column=1,sticky="nsew",padx=(6,12),pady=12); right.grid_columnconfigure(0,weight=1)
        self._sum_outer=right; self._render_summary()
        _btn(self,"Bayar Sekarang ->",self._pay,h=48,fs=FS5).grid(row=2,column=0,padx=16,pady=(4,16),sticky="ew")
    def _field(self,parent,row,label,key,ph,multi=False):
        _lbl(parent,label,size=FS3,bold=True,color=TEXT_B).grid(row=row,column=0,padx=4,pady=(10,2),sticky="w")
        if multi:
            w=ctk.CTkTextbox(parent,height=72,font=ctk.CTkFont(size=FS4),fg_color=CHIP_BG,border_color=BORDER,border_width=1)
        else:
            w=ctk.CTkEntry(parent,placeholder_text=ph,height=36,font=ctk.CTkFont(size=FS4),fg_color=CHIP_BG,border_color=BORDER)
        w.grid(row=row+1,column=0,padx=4,sticky="ew")
        err=_lbl(parent,"",size=FS1,color=DANGER,anchor="w"); err.grid(row=row+2,column=0,padx=4,sticky="w"); self._errs[key]=err
        return w,row+3
    def _build_form(self,f):
        def sec(r,t): ctk.CTkLabel(f,text=t,font=ctk.CTkFont(size=FS2,weight="bold"),text_color=TEXT_M).grid(row=r,column=0,padx=4,pady=(14,4),sticky="w")
        r=0; sec(r,"INFORMASI PENGIRIMAN"); r+=1
        self._name_e,r=self._field(f,r,"Nama Penerima","name","Nama lengkap...")
        self._addr_e,r=self._field(f,r,"Alamat Lengkap","address","",multi=True)
        sec(r,"JASA PENGIRIMAN"); r+=1
        for label in self.SHIP:
            rb=ctk.CTkFrame(f,fg_color=WHITE,corner_radius=R8,border_width=1,border_color=BORDER)
            rb.grid(row=r,column=0,padx=4,pady=3,sticky="ew"); rb.grid_columnconfigure(1,weight=1)
            ctk.CTkRadioButton(rb,text=label,variable=self._ship_var,value=label,command=self._on_ship_change,
                fg_color=BRAND,font=ctk.CTkFont(size=FS4,weight="bold"),text_color=TEXT_H).grid(row=0,column=0,padx=14,pady=12); r+=1
        sec(r,"METODE PEMBAYARAN"); r+=1
        icons={"QRIS":"QRIS","Virtual Account Bank":"Bank","COD":"COD"}
        for m in self.PAY:
            rb=ctk.CTkFrame(f,fg_color=WHITE,corner_radius=R8,border_width=1,border_color=BORDER)
            rb.grid(row=r,column=0,padx=4,pady=3,sticky="ew")
            ctk.CTkLabel(rb,text=icons.get(m,m),font=ctk.CTkFont(size=FS3,weight="bold"),text_color=BRAND,width=50).grid(row=0,column=0,padx=14,pady=12)
            ctk.CTkRadioButton(rb,text=m,variable=self._pay_var,value=m,fg_color=BRAND,font=ctk.CTkFont(size=FS4),text_color=TEXT_H).grid(row=0,column=1,padx=4,pady=12,sticky="w"); r+=1
    def _ship_cost(self): return self.SHIP.get(self._ship_var.get(),15000)
    def _render_summary(self):
        for w in self._sum_outer.winfo_children(): w.destroy()
        ctk.CTkLabel(self._sum_outer,text="RINGKASAN",font=ctk.CTkFont(size=FS2,weight="bold"),text_color=TEXT_M).grid(row=0,column=0,padx=4,pady=(14,4),sticky="w")
        c=_card(self._sum_outer); c.grid(row=1,column=0,sticky="ew",padx=4); c.grid_columnconfigure(1,weight=1)
        totals=compute_cart_totals(self.app.cart,self._ship_cost()); r=0
        for it in self.app.cart:
            nm=(it.name[:20]+"...") if len(it.name)>20 else it.name
            _lbl(c,f"{nm}  x{it.qty}",size=FS3,color=TEXT_B,wraplength=130,anchor="w").grid(row=r,column=0,padx=14,pady=(10 if r==0 else 2,2),sticky="w")
            _lbl(c,rp(it.unit_price*it.qty),size=FS3,bold=True,color=TEXT_H).grid(row=r,column=1,padx=14,sticky="e"); r+=1
        _sep(c,r,colspan=2,padx=12); r+=1
        for l,v,col in [("Subtotal",rp(totals.subtotal_discounted),TEXT_M),("Hemat",f"- {rp(totals.total_discount)}",SUCCESS),("Ongkir",rp(totals.shipping_cost),TEXT_M)]:
            _lbl(c,l,size=FS3,color=TEXT_M).grid(row=r,column=0,padx=14,pady=2,sticky="w")
            _lbl(c,v,size=FS3,bold=True,color=col).grid(row=r,column=1,padx=14,sticky="e"); r+=1
        _sep(c,r,colspan=2,padx=12); r+=1
        _lbl(c,"Total Bayar",size=FS5,bold=True,color=TEXT_H).grid(row=r,column=0,padx=14,pady=(4,16),sticky="w")
        _lbl(c,rp(totals.total_payment),size=FS7,bold=True,color=BRAND).grid(row=r,column=1,padx=14,pady=(4,16),sticky="e")
    def _on_ship_change(self): self._render_summary()
    def _pay(self):
        import tkinter.messagebox as mb,json
        from datetime import datetime
        name=self._name_e.get().strip(); addr=self._addr_e.get("1.0","end").strip()
        self._errs["name"].configure(text=""); self._errs["address"].configure(text="")
        res=validate_checkout_fields(name,addr)
        if not res.is_valid:
            for e in res.errors:
                if "nama" in e.lower(): self._errs["name"].configure(text=e)
                else: self._errs["address"].configure(text=e)
            return
        for it in self.app.cart:
            p=self.app.db.get_product_by_id(it.product_id)
            if not p or p["stock"]<it.qty: mb.showerror("Stok Habis",f"Stok '{it.name}' tidak mencukupi.",parent=self); return
        sc=self._ship_cost(); totals=compute_cart_totals(self.app.cart,sc)
        idata=[{"product_id":i.product_id,"name":i.name,"unit_price":i.unit_price,"original_price":i.original_price,"qty":i.qty} for i in self.app.cart]
        order={"buyer_name":name,"address":addr,"courier":self._ship_var.get().split(" (")[0],"payment_method":self._pay_var.get(),
               "shipping_cost":sc,"total_discount":totals.total_discount,"total_payment":totals.total_payment,
               "created_at":datetime.now().isoformat(sep=" ",timespec="seconds"),"items_json":json.dumps(idata,ensure_ascii=False)}
        su=[(i.product_id,i.qty) for i in self.app.cart]
        try: oid=self.app.db.checkout_transaction(order,su)
        except sqlite3.Error: mb.showerror("Gagal","Terjadi kesalahan database.",parent=self); return
        saved=next((o for o in self.app.db.get_orders() if o["id"]==oid),None)
        self.app.clear_cart(); self.destroy()
        if saved: InvoiceWindow(self.app,saved)


class CartWindow(ctk.CTkToplevel):
    def __init__(self,app):
        super().__init__(app); self.app=app; self.title("Keranjang Belanja"); self.geometry("560x660")
        self.resizable(False,True); self.configure(fg_color=BG)
        self.grab_set(); self.lift(); self.focus_force(); self._build()
    def _build(self):
        self.grid_columnconfigure(0,weight=1); self.grid_rowconfigure(0,weight=0); self.grid_rowconfigure(1,weight=1); self.grid_rowconfigure(2,weight=0)
        hdr=ctk.CTkFrame(self,fg_color=WHITE,corner_radius=0,height=60); hdr.grid(row=0,column=0,sticky="ew"); hdr.grid_propagate(False); hdr.grid_columnconfigure(0,weight=1)
        _lbl(hdr,"Keranjang Belanja",size=FS7,bold=True,color=TEXT_H).grid(padx=24,pady=0,sticky="w")
        self._scroll=ctk.CTkScrollableFrame(self,fg_color=BG); self._scroll.grid(row=1,column=0,sticky="nsew"); self._scroll.grid_columnconfigure(0,weight=1)
        footer=ctk.CTkFrame(self,fg_color=WHITE,corner_radius=0,border_width=1,border_color=BORDER); footer.grid(row=2,column=0,sticky="ew"); footer.grid_columnconfigure(0,weight=1)
        self._totals_f=ctk.CTkFrame(footer,fg_color="transparent"); self._totals_f.grid(row=0,column=0,sticky="ew",padx=20,pady=(14,8)); self._totals_f.grid_columnconfigure(1,weight=1)
        self._checkout_btn=_btn(footer,"Lanjut Checkout ->",self._checkout,h=46,fs=FS5); self._checkout_btn.grid(row=1,column=0,padx=16,pady=(0,16),sticky="ew")
        self._refresh()
    def _refresh(self):
        for w in self._scroll.winfo_children(): w.destroy()
        cart=self.app.cart
        if not cart:
            _lbl(self._scroll,"Keranjang masih kosong.\nYuk, mulai belanja!",size=FS5,color=TEXT_M,justify="center").grid(pady=60)
            self._checkout_btn.configure(state="disabled")
        else:
            self._checkout_btn.configure(state="normal")
            for i,item in enumerate(cart): self._item_row(i,item)
        self._render_totals()
    def _item_row(self,row,item):
        c=_card(self._scroll); c.grid(row=row,column=0,sticky="ew",padx=20,pady=(12 if row==0 else 4,4)); c.grid_columnconfigure(0,weight=1)
        top=ctk.CTkFrame(c,fg_color="transparent"); top.grid(row=0,column=0,sticky="ew",padx=14,pady=(14,2)); top.grid_columnconfigure(0,weight=1)
        _lbl(top,item.name,size=FS4,bold=True,color=TEXT_H,wraplength=350,anchor="w",justify="left").grid(row=0,column=0,sticky="w")
        ctk.CTkButton(top,text="X",width=28,height=28,fg_color=CHIP_BG,hover_color=DANGER_BG,text_color=TEXT_M,corner_radius=R8,font=ctk.CTkFont(size=FS3),command=lambda p=item.product_id:self._remove(p)).grid(row=0,column=1)
        _lbl(c,f"{rp(item.unit_price)} / item",size=FS3,color=TEXT_M).grid(row=1,column=0,padx=14,pady=(0,8),sticky="w")
        ctk.CTkFrame(c,fg_color=BORDER,height=1,corner_radius=0).grid(row=2,column=0,sticky="ew")
        btm=ctk.CTkFrame(c,fg_color="transparent"); btm.grid(row=3,column=0,sticky="ew",padx=14,pady=(10,12)); btm.grid_columnconfigure(0,weight=1)
        _lbl(btm,rp(item.unit_price*item.qty),size=FS7,bold=True,color=BRAND).grid(row=0,column=0,sticky="w")
        step=ctk.CTkFrame(btm,fg_color=CHIP_BG,corner_radius=RPILL); step.grid(row=0,column=1,sticky="e")
        ctk.CTkButton(step,text="-",width=34,height=34,fg_color="transparent",hover_color=BRAND_LIGHT,text_color=TEXT_H,font=ctk.CTkFont(size=FS7),corner_radius=RPILL,command=lambda p=item.product_id:self._qty(p,-1)).grid(row=0,column=0)
        _lbl(step,str(item.qty),size=FS5,bold=True,color=TEXT_H,width=36).grid(row=0,column=1,padx=4)
        ctk.CTkButton(step,text="+",width=34,height=34,fg_color="transparent",hover_color=BRAND_LIGHT,text_color=TEXT_H,font=ctk.CTkFont(size=FS7),corner_radius=RPILL,command=lambda p=item.product_id:self._qty(p,+1)).grid(row=0,column=2)
    def _render_totals(self):
        for w in self._totals_f.winfo_children(): w.destroy()
        t=self.app.get_cart_total()
        for i,(l,v,col) in enumerate([("Subtotal (harga asli)",rp(t.subtotal_original),TEXT_M),("Total Hemat",f"- {rp(t.total_discount)}",SUCCESS),("Total (sebelum ongkir)",rp(t.total_payment),TEXT_H)]):
            _lbl(self._totals_f,l,size=FS3,color=TEXT_M).grid(row=i,column=0,pady=1,sticky="w")
            _lbl(self._totals_f,v,size=FS3,bold=True,color=col).grid(row=i,column=1,pady=1,sticky="e")
    def _remove(self,pid): self.app.remove_from_cart(pid); self._refresh()
    def _qty(self,pid,delta): self.app.update_cart_qty(pid,delta); self._refresh()
    def _checkout(self): self.destroy(); CheckoutFormWindow(self.app)

class ProductDetailModal(ctk.CTkToplevel):
    def __init__(self,app,product):
        super().__init__(app); self.app=app; self.product=product
        self._qty=1; self._stock=product.get("stock",1)
        self.title(product.get("name","Detail")); self.geometry("520x700")
        self.resizable(False,True); self.configure(fg_color=WHITE)
        self.grab_set(); self.lift(); self.focus_force(); self._build()
    def _build(self):
        self.grid_columnconfigure(0,weight=1); self.grid_rowconfigure(0,weight=1)
        sc=ctk.CTkScrollableFrame(self,fg_color=WHITE); sc.grid(row=0,column=0,sticky="nsew"); sc.grid_columnconfigure(0,weight=1)
        try:
            img=_product_img(self.product,520,200); ctk.CTkLabel(sc,image=img,text="").grid(row=0,column=0,sticky="ew")
        except: ctk.CTkFrame(sc,fg_color=self.product.get("placeholder_color","#CCCCCC"),height=200).grid(row=0,column=0,sticky="ew")
        body=ctk.CTkFrame(sc,fg_color=WHITE,corner_radius=0); body.grid(row=1,column=0,sticky="ew"); body.grid_columnconfigure(0,weight=1)
        r=0
        cat=self.product.get("category","")
        if cat:
            ctk.CTkLabel(body,text=f"  {cat}  ",fg_color=BRAND_LIGHT,text_color=BRAND,corner_radius=RPILL,font=ctk.CTkFont(size=FS2,weight="bold")).grid(row=r,column=0,padx=20,pady=(16,4),sticky="w"); r+=1
        _lbl(body,self.product.get("name",""),size=FS8,bold=True,color=TEXT_H,wraplength=460,justify="left",anchor="w").grid(row=r,column=0,padx=20,pady=(0,2),sticky="ew"); r+=1
        _lbl(body,self.product.get("author_brand",""),size=FS3,color=TEXT_M).grid(row=r,column=0,padx=20,pady=(0,10),sticky="w"); r+=1
        rating=self.product.get("rating",0); sold=self.product.get("total_sold",0)
        rw=ctk.CTkFrame(body,fg_color="transparent"); rw.grid(row=r,column=0,padx=20,pady=(0,12),sticky="w"); r+=1
        _lbl(rw,"*"*int(rating)+"-"*(5-int(rating)),size=FS5,color=GOLD).grid(row=0,column=0)
        _lbl(rw,f"  {rating}  -  {sold:,} terjual".replace(",","."),size=FS3,color=TEXT_M).grid(row=0,column=1)
        _sep(body,r,padx=20); r+=1
        disc=self.product.get("discount_percent",0); dprice=self.product.get("discounted_price",0); oprice=self.product.get("original_price",0)
        pw=ctk.CTkFrame(body,fg_color="transparent"); pw.grid(row=r,column=0,padx=20,pady=(12,4),sticky="w"); r+=1
        _lbl(pw,rp(dprice),size=FS10,bold=True,color=BRAND).grid(row=0,column=0)
        if disc>0:
            ctk.CTkLabel(pw,text=f"  -{disc}%  ",fg_color=DISC_RED,text_color=WHITE,corner_radius=R4,font=ctk.CTkFont(size=FS2,weight="bold")).grid(row=0,column=1,padx=8)
            _lbl(body,rp(oprice),size=FS3,color=TEXT_M).grid(row=r,column=0,padx=20,pady=(0,4),sticky="w"); r+=1
        _lbl(body,f"Stok tersedia: {self._stock} buah",size=FS3,color=TEXT_M).grid(row=r,column=0,padx=20,pady=(0,10),sticky="w"); r+=1
        _sep(body,r,padx=20); r+=1
        desc=self.product.get("description","")
        if desc: _lbl(body,desc,size=FS4,color=TEXT_B,wraplength=460,justify="left",anchor="w").grid(row=r,column=0,padx=20,pady=(12,16),sticky="ew"); r+=1
        qa=ctk.CTkFrame(body,fg_color="transparent"); qa.grid(row=r,column=0,sticky="ew",padx=20,pady=(4,20)); r+=1; qa.grid_columnconfigure(0,weight=1)
        step=ctk.CTkFrame(qa,fg_color=CHIP_BG,corner_radius=RPILL); step.grid(row=0,column=0,sticky="w")
        self._dec=ctk.CTkButton(step,text="-",width=38,height=38,fg_color="transparent",hover_color=BRAND_LIGHT,text_color=TEXT_H,font=ctk.CTkFont(size=FS7),corner_radius=RPILL,command=self._dec_fn); self._dec.grid(row=0,column=0)
        self._qlbl=_lbl(step,"1",size=FS5,bold=True,color=TEXT_H,width=44); self._qlbl.grid(row=0,column=1,padx=4)
        self._inc=ctk.CTkButton(step,text="+",width=38,height=38,fg_color="transparent",hover_color=BRAND_LIGHT,text_color=TEXT_H,font=ctk.CTkFont(size=FS7),corner_radius=RPILL,command=self._inc_fn); self._inc.grid(row=0,column=2)
        self._update_btns()
        _btn(qa,"Masukkan Keranjang",self._add,h=44,fs=FS5).grid(row=0,column=1,padx=(12,0),sticky="ew")
    def _dec_fn(self): self._qty=apply_qty_click(self._qty,"dec",self._stock); self._qlbl.configure(text=str(self._qty)); self._update_btns()
    def _inc_fn(self): self._qty=apply_qty_click(self._qty,"inc",self._stock); self._qlbl.configure(text=str(self._qty)); self._update_btns()
    def _update_btns(self): self._dec.configure(state="disabled" if self._qty<=1 else "normal"); self._inc.configure(state="disabled" if self._qty>=self._stock else "normal")
    def _add(self): self.app.add_to_cart(self.product,self._qty); self.destroy()


class ProductCard(ctk.CTkFrame):
    IMG_W,IMG_H=230,160
    def __init__(self,parent,app,product,**kwargs):
        super().__init__(parent,fg_color=WHITE,corner_radius=R12,border_width=1,border_color=BORDER,**kwargs)
        self.app=app; self.product=product; self._build()
    def _build(self):
        self.grid_columnconfigure(0,weight=1)
        try:
            img=_product_img(self.product,self.IMG_W,self.IMG_H)
            ctk.CTkLabel(self,image=img,text="",corner_radius=R12).grid(row=0,column=0,sticky="ew")
        except: ctk.CTkFrame(self,fg_color=self.product.get("placeholder_color","#CCCCCC"),height=self.IMG_H,corner_radius=R12).grid(row=0,column=0,sticky="ew")
        disc=self.product.get("discount_percent",0)
        if disc>0: ctk.CTkLabel(self,text=f" -{disc}% ",fg_color=DISC_RED,text_color=WHITE,corner_radius=R4,font=ctk.CTkFont(size=FS2,weight="bold")).place(x=10,y=10)
        body=ctk.CTkFrame(self,fg_color="transparent"); body.grid(row=1,column=0,sticky="ew",padx=12,pady=(10,0)); body.grid_columnconfigure(0,weight=1)
        _lbl(body,self.product.get("author_brand",""),size=FS2,color=TEXT_M,anchor="w").grid(row=0,column=0,sticky="w")
        _lbl(body,self.product.get("name",""),size=FS3,bold=True,color=TEXT_H,wraplength=200,justify="left",anchor="w").grid(row=1,column=0,sticky="w",pady=(3,4))
        dp=self.product.get("discounted_price",0); op=self.product.get("original_price",0)
        _lbl(body,rp(dp),size=FS5,bold=True,color=BRAND,anchor="w").grid(row=2,column=0,sticky="w")
        if disc>0: _lbl(body,rp(op),size=FS2,color=TEXT_M,anchor="w").grid(row=3,column=0,sticky="w")
        rating=self.product.get("rating",0); sold=self.product.get("total_sold",0)
        _lbl(body,f"* {rating}  -  {sold:,} terjual".replace(",","."),size=FS2,color=TEXT_M,anchor="w").grid(row=4,column=0,sticky="w",pady=(4,0))
        btns=ctk.CTkFrame(self,fg_color="transparent"); btns.grid(row=2,column=0,sticky="ew",padx=10,pady=(8,10)); btns.grid_columnconfigure((0,1),weight=1)
        _btn(btns,"Detail",self._detail,filled=False,h=32,fs=FS3).grid(row=0,column=0,padx=(0,4),sticky="ew")
        _btn(btns,"+ Keranjang",self._add,h=32,fs=FS3).grid(row=0,column=1,padx=(4,0),sticky="ew")
    def _add(self): self.app.add_to_cart(self.product,1)
    def _detail(self):
        if hasattr(self.app,"open_product_detail"): self.app.open_product_detail(self.product)

class ProductGridFrame(ctk.CTkFrame):
    COLS=4
    def __init__(self,parent,app,**kwargs):
        super().__init__(parent,fg_color="transparent",**kwargs); self.app=app; self._cards=[]; self.refresh_products()
    def refresh_products(self,keyword="",category=""):
        for c in self._cards: c.destroy()
        self._cards.clear()
        for w in self.winfo_children(): w.destroy()
        db_cat=category if category and category!="Semua" else None
        products=self.app.db.get_products(category=db_cat)
        if keyword:
            kw=keyword.lower(); products=[p for p in products if kw in p["name"].lower() or kw in p["author_brand"].lower()]
        if self.app.active_filters.get("discounted_only",False):
            products=[p for p in products if p.get("discount_percent",0)>0]
        if not products:
            _lbl(self,"Tidak ada produk yang ditemukan.",size=FS5,color=TEXT_M).grid(row=0,column=0,columnspan=4,pady=60); return
        for i,p in enumerate(products):
            row,col=i//self.COLS,i%self.COLS; self.grid_columnconfigure(col,weight=1)
            card=ProductCard(self,self.app,p); card.grid(row=row,column=col,padx=8,pady=8,sticky="nsew"); self._cards.append(card)

class CategoryRowFrame(ctk.CTkFrame):
    CATS=["Semua","Buku Terlaris","Tas & Aksesoris","Alat Tulis","Mainan & Koleksi"]
    def __init__(self,parent,app,**kwargs):
        super().__init__(parent,fg_color=WHITE,corner_radius=R12,**kwargs); self.app=app; self._active="Semua"; self._btns={}; self._build()
    def _build(self):
        for col,cat in enumerate(self.CATS):
            active=cat==self._active
            b=ctk.CTkButton(self,text=cat,fg_color=BRAND if active else CHIP_BG,hover_color=BRAND_DARK if active else BRAND_LIGHT,
                text_color=WHITE if active else TEXT_B,corner_radius=RPILL,border_width=0,
                font=ctk.CTkFont(size=FS3,weight="bold" if active else "normal"),height=34,command=lambda c=cat:self._click(c))
            b.grid(row=0,column=col,padx=5,pady=10); self._btns[cat]=b
    def _click(self,cat):
        for c,b in self._btns.items():
            active=c==cat; b.configure(fg_color=BRAND if active else CHIP_BG,hover_color=BRAND_DARK if active else BRAND_LIGHT,
                text_color=WHITE if active else TEXT_B,font=ctk.CTkFont(size=FS3,weight="bold" if active else "normal"))
        self._active=cat
        if hasattr(self.app,"on_category_select"): self.app.on_category_select(cat)

class PromoBannerFrame(ctk.CTkFrame):
    def __init__(self,parent,app,**kwargs):
        super().__init__(parent,fg_color=BRAND,corner_radius=R12,height=200,**kwargs)
        self.app=app
        self.grid_propagate(False)
        self._build()
    def _build(self):
        self.grid_columnconfigure(0,weight=1); self.grid_rowconfigure(0,weight=1)
        left=ctk.CTkFrame(self,fg_color="transparent")
        left.place(relx=0,rely=0.5,anchor="w",x=32)
        ctk.CTkFrame(left,fg_color=WHITE,width=54,height=4,corner_radius=2).grid(row=0,sticky="w",pady=(0,10))
        _lbl(left,"Year End Sale",size=FS10,bold=True,color=WHITE).grid(row=1,sticky="w")
        _lbl(left,"Diskon hingga 60% untuk produk pilihan!",size=FS5,color=WHITE).grid(row=2,pady=(4,16),sticky="w")
        ctk.CTkButton(left,text="Lihat Semua Promo ->",fg_color=WHITE,hover_color="#E2E8F0",text_color=BRAND,
            font=ctk.CTkFont(size=FS3,weight="bold"),corner_radius=RPILL,height=38,command=self._shop).grid(row=3,sticky="w")
    def _shop(self):
        if hasattr(self.app,"on_category_select"): self.app.on_category_select("Semua")
        if hasattr(self.app,"active_filters"): self.app.active_filters["discounted_only"]=True; self.app.refresh_products()

class HomePageFrame(ctk.CTkScrollableFrame):
    def __init__(self,parent,app,**kwargs):
        super().__init__(parent,fg_color=BG,**kwargs); self.app=app; self.grid_columnconfigure(0,weight=1); self._build()
    def _build(self):
        self.banner=PromoBannerFrame(self,self.app); self.banner.grid(row=0,column=0,sticky="ew",padx=20,pady=(20,10))
        self.cat_row=CategoryRowFrame(self,self.app); self.cat_row.grid(row=1,column=0,sticky="ew",padx=20,pady=(0,8))
        ctk.CTkLabel(self,text="Semua Produk",font=ctk.CTkFont(size=FS7,weight="bold"),text_color=TEXT_H).grid(row=2,column=0,padx=22,pady=(6,4),sticky="w")
        self.product_grid=ProductGridFrame(self,self.app); self.product_grid.grid(row=3,column=0,sticky="nsew",padx=14,pady=(0,24))

class HeaderFrame(ctk.CTkFrame):
    CATS=["Semua","Buku Terlaris","Tas & Aksesoris","Alat Tulis","Mainan & Koleksi"]
    def __init__(self,parent,app,**kwargs):
        super().__init__(parent,fg_color=WHITE,corner_radius=0,**kwargs); self.app=app; self._build()
    def _build(self):
        self.grid_columnconfigure(2,weight=1)
        lg=ctk.CTkFrame(self,fg_color="transparent"); lg.grid(row=0,column=0,padx=(20,8),pady=12)
        self._logo_image=_gramedia_logo(36)
        if self._logo_image:
            ctk.CTkLabel(lg,image=self._logo_image,text="").grid(row=0,column=0)
        else:
            ctk.CTkLabel(lg,text="G",font=ctk.CTkFont(size=FS7,weight="bold"),fg_color=BRAND,text_color=WHITE,corner_radius=R8,width=36,height=36).grid(row=0,column=0)
        ctk.CTkLabel(lg,text="Gramedia.com",font=ctk.CTkFont(family="Arial",size=17,weight="bold"),
            text_color=BRAND_NAV).grid(row=0,column=1,padx=(8,0))
        self._cat_btn=ctk.CTkOptionMenu(self,values=self.CATS,command=lambda c:self.app.on_category_select(c) if hasattr(self.app,"on_category_select") else None,
            fg_color=CHIP_BG,button_color=CHIP_BG,button_hover_color=BRAND_LIGHT,text_color=TEXT_B,dropdown_text_color=TEXT_H,
            font=ctk.CTkFont(size=FS3),width=130,height=36,corner_radius=R8)
        self._cat_btn.set("Kategori"); self._cat_btn.grid(row=0,column=1,padx=6,pady=12)
        sf=ctk.CTkFrame(self,fg_color=CHIP_BG,corner_radius=RPILL); sf.grid(row=0,column=2,padx=8,pady=12,sticky="ew"); sf.grid_columnconfigure(0,weight=1)
        self._search=ctk.CTkEntry(sf,placeholder_text="Cari produk, judul, penulis...",font=ctk.CTkFont(size=FS3),height=36,fg_color="transparent",border_width=0,text_color=TEXT_H)
        self._search.grid(row=0,column=0,sticky="ew",padx=(14,4)); self._search.bind("<Return>",lambda e:self._do_search())
        ctk.CTkButton(sf,text="Cari",width=60,height=28,fg_color=BRAND,hover_color=BRAND_DARK,text_color=WHITE,font=ctk.CTkFont(size=FS3,weight="bold"),corner_radius=RPILL,command=self._do_search).grid(row=0,column=1,padx=4)
        self._cart_btn=ctk.CTkButton(self,text="Keranjang  0",fg_color=BRAND,hover_color=BRAND_DARK,text_color=WHITE,font=ctk.CTkFont(size=FS3,weight="bold"),corner_radius=R8,width=110,height=36,command=lambda:self.app.open_cart() if hasattr(self.app,"open_cart") else None)
        self._cart_btn.grid(row=0,column=3,padx=4,pady=12)
        ctk.CTkButton(self,text="Pesanan",fg_color="transparent",hover_color=BRAND_LIGHT,text_color=TEXT_B,font=ctk.CTkFont(size=FS3),corner_radius=R8,width=72,height=36,command=lambda:self.app.open_order_history() if hasattr(self.app,"open_order_history") else None).grid(row=0,column=4,padx=4,pady=12)
        self._auth=ctk.CTkFrame(self,fg_color="transparent"); self._auth.grid(row=0,column=5,padx=(4,20),pady=12); self._render_auth()
    def _render_auth(self):
        for w in self._auth.winfo_children(): w.destroy()
        user=getattr(self.app,"current_user",None)
        if user is None:
            _btn(self._auth,"Masuk",lambda:self.app.open_login(),filled=False,h=36,w=76).grid(row=0,column=0,padx=(0,6))
            _btn(self._auth,"Daftar",lambda:self.app.open_register(),h=36,w=76).grid(row=0,column=1)
        else:
            short=user["name"].split()[0]
            _lbl(self._auth,f"Halo, {short}",size=FS3,bold=True,color=BRAND_NAV).grid(row=0,column=0,padx=(0,8))
            ctk.CTkButton(self._auth,text="Keluar",fg_color=DANGER_BG,hover_color="#FEE2E2",text_color=DANGER,font=ctk.CTkFont(size=FS3,weight="bold"),corner_radius=R8,width=72,height=32,command=lambda:self.app.logout()).grid(row=0,column=1)
    def update_cart_badge(self,n): self._cart_btn.configure(text=f"Keranjang  {n}")
    def _do_search(self):
        kw=self._search.get()
        if hasattr(self.app,"on_search"): self.app.on_search(kw)

class GramediaApp(ctk.CTk):
    def __init__(self):
        super().__init__(); self.title("Gramedia - Toko Buku Online"); self.geometry("1200x800"); self.minsize(1000,640); self.configure(fg_color=BG)
        self.db=DatabaseManager(); self.cart=[]; self.active_filters={"keyword":"","category":"","discounted_only":False}; self.current_user=None
        self.db.init_db(); self.db.init_users_table(); self._build_ui()
    def _build_ui(self):
        self.grid_columnconfigure(0,weight=1)
        self.grid_rowconfigure(0,weight=0); self.grid_rowconfigure(1,weight=0); self.grid_rowconfigure(2,weight=0); self.grid_rowconfigure(3,weight=1)
        ctk.CTkFrame(self,fg_color=BRAND,height=3,corner_radius=0).grid(row=0,column=0,sticky="ew")
        self.header=HeaderFrame(self,self); self.header.grid(row=1,column=0,sticky="ew")
        ctk.CTkFrame(self,fg_color=BORDER,height=1,corner_radius=0).grid(row=2,column=0,sticky="ew")
        self.homepage=HomePageFrame(self,self); self.homepage.grid(row=3,column=0,sticky="nsew")
        self.refresh_products()
    def _refresh_badge(self):
        n=cart_badge_count(self.cart)
        if hasattr(self,"header"): self.header.update_cart_badge(n)
    def add_to_cart(self,p,qty=1):
        for it in self.cart:
            if it.product_id==p["id"]:
                it.qty=min(it.qty+qty,p["stock"])
                self._refresh_badge()
                return
        qty=min(max(qty,1),p["stock"])
        if qty>0:
            self.cart.append(CartItem(p["id"],p["name"],p["discounted_price"],p["original_price"],qty,p["stock"]))
        self._refresh_badge()
    def remove_from_cart(self,pid): self.cart=[i for i in self.cart if i.product_id!=pid]; self._refresh_badge()
    def update_cart_qty(self,pid,delta):
        for it in self.cart:
            if it.product_id==pid:
                it.qty=min(it.qty+delta,it.stock)
                if it.qty<=0: self.cart.remove(it)
                self._refresh_badge(); return
    def clear_cart(self): self.cart.clear(); self._refresh_badge()
    def get_cart_total(self): return compute_cart_totals(self.cart,0)
    def _refresh_cart_badge(self): self._refresh_badge()
    def on_search(self,kw): self.active_filters["keyword"]=kw; self.active_filters["discounted_only"]=False; self.refresh_products()
    def on_category_select(self,cat): self.active_filters["category"]="" if cat in ("Semua","Kategori") else cat; self.active_filters["discounted_only"]=False; self.refresh_products()
    def refresh_products(self):
        if hasattr(self,"homepage"): self.homepage.product_grid.refresh_products(keyword=self.active_filters.get("keyword",""),category=self.active_filters.get("category",""))
    def open_cart(self): CartWindow(self)
    def open_product_detail(self,p): ProductDetailModal(self,p)
    def open_order_history(self):
        if not self.current_user:
            import tkinter.messagebox as mb
            if mb.askyesno("Login Diperlukan","Riwayat pesanan hanya tersedia setelah login.\nMau masuk sekarang?"): LoginWindow(self)
            return
        OrderHistoryWindow(self)
    def open_login(self): LoginWindow(self)
    def open_register(self): RegisterWindow(self)
    def set_current_user(self,user): self.current_user=user; self.header._render_auth() if hasattr(self,"header") else None
    def logout(self): self.set_current_user(None)

if __name__ == "__main__":
    app=GramediaApp(); app.mainloop()
