"""All live labels are hypotheses. Keep this module out of the stdlib selectors namespace."""
import re
from dataclasses import dataclass

from .logger_util import Stop


@dataclass(frozen=True)
class Selector:
    name: str
    role: str
    text: str
    css: str

    @property
    def regex(self):
        return re.compile(self.text, re.I)


# An empty role/text means only a structural selector is safe for that field.
SPECS = {
    s.name: s for s in (
        Selector("account", "link", r"^(Akun Saya|My Account|Profil Saya|My Profile)$", 'a[href*="/user/account"],[data-testid="account-menu"],.navbar__username'),  # TODO verify against live Shopee
        Selector("login", "link", r"^(Log In|Login|Masuk|Sign In)$", 'a[href*="/buyer/login"],input[type="password"]'),  # TODO verify against live Shopee
        Selector("title", "heading", "", 'h1,[data-testid="product-title"]'),  # TODO verify against live Shopee
        Selector("price", "", "", '[data-testid="product-price"],[itemprop="price"],.product-price'),  # TODO verify against live Shopee
        Selector("stock", "", r"^(Stok|Stock|Tersisa)\s*:?\s*\d+\b", '[data-testid="stock"],.product-stock'),  # TODO verify against live Shopee
        Selector("buy", "button", r"^(Beli Sekarang|Buy Now)$", 'button[data-testid="buy-now"],.btn-buy-now'),  # TODO verify against live Shopee
        Selector("add", "button", r"^(Masukkan Keranjang|Tambah ke Keranjang|Add to Cart)$", 'button[data-testid="add-to-cart"]'),  # TODO verify against live Shopee
        Selector("claim", "button", r"^(Klaim|Claim)$", 'button[data-testid="claim"]'),  # TODO verify against live Shopee
        Selector("popup", "dialog", r"(Download App|Unduh Aplikasi|Aktifkan Notifikasi|Enable Notifications|Voucher|Promosi)", '[data-testid="app-banner"],[data-testid="promo-popup"],[data-testid="notification-prompt"]'),  # TODO verify against live Shopee
        Selector("close", "button", r"^(Tutup|Close|Nanti saja|Not Now|×)$", 'button[aria-label="Close"],button[aria-label="Tutup"]'),  # TODO verify against live Shopee
        Selector("variants", "group", r"^(Variasi|Variant|Warna|Color|Ukuran|Size)$", '[data-testid="variants"],.product-variation-list'),  # TODO verify against live Shopee
        Selector("option", "radio", "", 'button,[role="radio"],.product-variation'),  # TODO verify against live Shopee
        Selector("qty", "spinbutton", r"^(Kuantitas|Jumlah|Quantity)$", 'input[data-testid="quantity"],input[aria-label="Quantity"],.shopee-input-quantity input'),  # TODO verify against live Shopee
        Selector("cart", "link", r"^(Keranjang( Belanja)?|Shopping Cart|Cart|Lihat Keranjang|View Cart)$", 'a[href="/cart"],a[href$="/cart/"]'),  # TODO verify against live Shopee
        Selector("added", "status", r"(ditambahkan ke keranjang|added to (your )?cart)", '[data-testid="added-to-cart"]'),  # TODO verify against live Shopee
        Selector("cart_row", "", "", '[data-testid="cart-item"],.cart-item'),  # TODO verify against live Shopee
        Selector("row_select", "checkbox", r"^(Pilih|Select)( item)?$", 'input[type="checkbox"],[role="checkbox"]'),  # TODO verify against live Shopee
        Selector("item_price", "", "", '[data-testid="unit-price"],.unit-price'),  # TODO verify against live Shopee
        Selector("item_qty", "", r"^(?:x|×|Jumlah\s*:?|Quantity\s*:?)\s*\d+$", '[data-testid="item-quantity"],.item-quantity'),  # TODO verify against live Shopee
        Selector("checkout", "button", r"^(Check ?out|Lanjut ke Checkout)(\s*\(\d+\))?$", 'button[data-testid="checkout"]'),  # TODO verify against live Shopee
        Selector("order_row", "", "", '[data-testid="checkout-item"],.checkout-product-ordered-list-item,.checkout-item'),  # TODO verify against live Shopee
        Selector("address", "", "", '[data-testid="saved-address"],.checkout-address-selection__selected-address,.address-default'),  # TODO verify against live Shopee
        Selector("shipping", "", "", '[data-testid="selected-shipping"],.shipping-option--selected,[data-testid="shipping"] [aria-checked="true"]'),  # TODO verify against live Shopee
        Selector("shipping_group", "group", r"^(Opsi Pengiriman|Shipping Options?)$", '[data-testid="shipping"]'),  # TODO verify against live Shopee
        Selector("shipping_option", "radio", r"Rp\s*[\d.]+|Free|Gratis", '[data-testid="shipping-option"]'),  # TODO verify against live Shopee
        Selector("shopeepay", "radio", r"^ShopeePay$", '[data-testid="shopeepay"]'),  # TODO verify against live Shopee
        Selector("cod", "radio", r"^(COD( \(Bayar di Tempat\))?|Bayar di Tempat|Cash on Delivery)$", '[data-testid="cod"]'),  # TODO verify against live Shopee
        Selector("bank_transfer", "radio", r"^(Transfer Bank|Bank Transfer)$", '[data-testid="bank-transfer"]'),  # TODO verify against live Shopee
        Selector("saved_card", "radio", r"^(Kartu Tersimpan|Saved Card)$", '[data-testid="saved-card"]'),  # TODO verify against live Shopee
        Selector("balance", "", r"^(Saldo|Balance)\s*:?\s*Rp\s*[\d.]+$", '[data-testid="balance"]'),  # TODO verify against live Shopee
        Selector("voucher", "textbox", r"^(Kode Voucher|Voucher Code)$", 'input[placeholder*="Voucher" i]'),  # TODO verify against live Shopee
        Selector("apply", "button", r"^(Gunakan|Pakai|Apply)$", 'button[data-testid="apply-voucher"]'),  # TODO verify against live Shopee
        Selector("voucher_ok", "status", r"(voucher (berhasil digunakan|applied))", '[data-testid="voucher-applied"]'),  # TODO verify against live Shopee
        Selector("final", "button", r"^(Buat Pesanan|Place Order)$", 'button[data-testid="place-order"]'),  # TODO verify against live Shopee
        Selector("pin", "dialog", r"(PIN ShopeePay|ShopeePay PIN|Masukkan PIN|Enter (your )?PIN)", '[data-testid="pin-sheet"],.shopeepay-pin'),  # TODO verify against live Shopee
        Selector("pin_input", "textbox", r"^PIN$", 'input[autocomplete="off"][inputmode="numeric"],input[name*="pin" i],input[type="password"][inputmode="numeric"]'),  # TODO verify against live Shopee
        Selector("challenge", "dialog", r"(\bOTP\b|Captcha|Kode Verifikasi|Verification Code|Geser untuk|Slide to Verify|Security Verification|Verifikasi Keamanan)", 'input[autocomplete="one-time-code"],iframe[src*="captcha" i],iframe[title*="verification" i],[data-testid="captcha"]'),  # TODO verify against live Shopee
        Selector("success", "status", r"(Pesanan (Berhasil|Dibuat)|Order (Placed|Confirmed)|Pembayaran Berhasil|Payment Successful)", '[data-testid="order-success"]'),  # TODO verify against live Shopee
        Selector("reference", "", r"^(?:No\.? Pesanan|Order (?:ID|Number))\s*[:#]?\s*[A-Z0-9-]{5,}$", '[data-testid="order-reference"]'),  # TODO verify against live Shopee
    )
}

QUEUE = re.compile(r"\b(?:antre[an]+|antrian|waiting room|queue|server sibuk|server busy)\b", re.I)
POSITION = re.compile(r"(?:posisi|position|antrian|queue)\D{0,25}(\d[\d.,]*)", re.I)
BUSY = re.compile(r"(?:server sibuk|server busy|coba lagi|try again)", re.I)
SOLD = re.compile(r"\b(?:stok habis|habis terjual|out of stock|sold out|(?:stock|stok)\s*:?\s*0\b)", re.I)
UPCOMING = re.compile(r"(?:akan dimulai|mulai dalam|segera hadir|starts in|coming soon|upcoming)", re.I)
INSUFFICIENT = re.compile(r"(?:saldo (?:shopeepay )?tidak cukup|insufficient balance)", re.I)
BLOCKED = re.compile(r"(?:access denied|akses ditolak|unusual traffic|aktivitas tidak biasa|robot check|captcha|security verification|verifikasi keamanan)", re.I)
FORBIDDEN_PAY = re.compile(r"SPayLater|ShopeePayLater|Cicilan|Kartu Kredit", re.I)


def matches(root, name):
    spec = SPECS[name]
    candidates = []
    if spec.role and spec.text:
        candidates.append(root.get_by_role(spec.role, name=spec.regex))
    if spec.text:
        candidates.append(root.get_by_text(spec.regex))
    candidates.append(root.locator(spec.css))
    for candidate in candidates:
        visible = candidate.filter(visible=True)
        if visible.count():
            return visible
    return visible


def find(root, name, *, many_ok=False):
    loc = matches(root, name)
    count = loc.count()
    if count > 1 and not many_ok:
        raise Stop(f"AMBIGUOUS_SELECTOR: {name} ({count})")
    return loc.first if count else None


def selected(loc):
    return loc.evaluate("""e => {
        const parent = e.closest('label,[role=radio],[role=checkbox],button') || e;
        return [e,parent].some(x => x.checked || x.matches(
          '[aria-checked=true],[aria-selected=true],[aria-pressed=true],.selected,.active,.product-variation--selected'
        ) || x.querySelector('input:checked'));
    }""")
