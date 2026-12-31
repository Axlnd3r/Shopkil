"""Verify the order summary and keep the single irreversible action in one place."""
import re
import time

from .config import order_allowed
from .human_actions import human_type
from .logger_util import Stop, log
from .selectors import FORBIDDEN_PAY, SPECS, find, matches, selected


def rupiah(text):
    prices = re.findall(r"\bRp\.?\s*(\d{1,3}(?:\.\d{3})+|\d+)(?![\d.,])", text, re.I)
    if len(prices) != 1:
        raise Stop("Unit price unreadable or ambiguous")
    return int(prices[0].replace(".", ""))


def normalized(text):
    return " ".join(text.casefold().split())


def verify_item(ui, row_name):
    # One row only, even if another cart item looks unchecked.
    row = ui.require(row_name)
    labels = {normalized(line) for line in row.inner_text().splitlines()}
    if not ui.product or normalized(ui.product) not in labels:
        raise Stop("Product does not match the configured product page")
    if any(normalized(v) not in normalized(row.inner_text()) for v in ui.variant or []):
        raise Stop("Variant does not match")
    qty = find(row, "qty")
    if qty:
        number = qty.input_value()
    else:
        number = ui.require("item_qty", row).inner_text()
    if re.findall(r"\d+", number) != [str(ui.cfg.QUANTITY)]:
        raise Stop("Unexpected cart or order quantity")
    if ui.cfg.FLASH_SALE_MODE and ui.cfg.FLASH_PRICE_IDR:
        actual = rupiah(ui.require("item_price", row).inner_text())
        if actual != ui.cfg.FLASH_PRICE_IDR:
            raise Stop(f"Flash price mismatch: expected {ui.cfg.FLASH_PRICE_IDR}, saw {actual}")
    return row


def add_to_cart(ui):
    # Do not replay add-to-cart on an ambiguous response.
    ui.click(ui.require("add", enabled=True), critical=True)
    ui.require("added")
    log.info("Cart addition acknowledged")


def from_cart(ui):
    ui.advance("cart", "cart_row")
    row = verify_item(ui, "cart_row")
    box = ui.require("row_select", row)
    if not selected(box):
        ui.click(box)
        if not selected(box):
            raise Stop("Cart selection could not be confirmed")
    verify_item(ui, "cart_row")
    ui.advance("checkout", "address")


def shipping(ui):
    current = find(ui.page, "shipping")
    if not current:
        group = ui.require("shipping_group")
        options = []
        for option in matches(group, "shipping_option").all():
            if not option.is_enabled():
                continue
            label = option.inner_text()
            cost = 0 if re.search(r"\b(?:gratis|free)\b", label, re.I) else rupiah(label)
            options.append((cost, option))
        if not options:
            raise Stop("SELECTOR_NOT_FOUND: shipping_option")
        ui.click(min(options, key=lambda pair: pair[0])[1])
        current = ui.require("shipping")
    label = current.inner_text().strip()
    if not label:
        raise Stop("No shipping selection confirmed")
    log.info("Shipping selected %s", label)
    ui.report.mark("shipping_selected")
    return label


def payment(ui, *, choose=False):
    name = ui.cfg.payment
    loc = ui.require(name, enabled=True)
    # Inspect the whole clickable label, including any enclosing payment tile.
    label = loc.evaluate("""e => {
        const tile = e.closest('button,label,[role=radio],[role=button]') || e;
        return (tile.innerText || tile.getAttribute('aria-label') || '').trim();
    }""")
    if not SPECS[name].regex.fullmatch(label) or (name == "shopeepay" and FORBIDDEN_PAY.search(label)):
        raise Stop("Payment label mismatch")
    if choose and not selected(loc):
        ui.click(loc)
        ui.guard()
    if not selected(loc):
        raise Stop("Payment method selection could not be confirmed")
    ui.report.mark("payment_selected")


def balance(ui):
    if ui.cfg.payment == "shopeepay" and ui.cfg.SHOPEEPAY_CHECK_BALANCE:
        try:
            loc = find(ui.page, "balance")
            amount = rupiah(loc.inner_text(timeout=400)) if loc else None
            log.info("Visible ShopeePay balance %s", amount if amount is not None else "unreadable")
        except Exception:
            log.info("ShopeePay balance unreadable")


def final_button(ui):
    control = ui.require("final", enabled=True)
    label = control.inner_text().strip()
    if not SPECS["final"].regex.fullmatch(label):
        raise Stop("Unexpected Place Order label")
    if not control.evaluate("e => e.matches('button,[role=button]')"):
        raise Stop("Place Order is not an unambiguous button")
    return control


def submit(ui, args):
    if not order_allowed(ui.cfg, args):
        log.info("SAFE STOP before Place Order. No submission.")
        return
    if ui.submitted or ui.offline or ui.report.data["final_clicked"]:
        raise Stop("Submission forbidden in this state")
    ui.check_origin()
    if find(ui.page, "success", many_ok=True) or find(ui.page, "reference", many_ok=True):
        raise Stop("Order already visible")
    target = final_button(ui).element_handle(timeout=1000)
    ui.submitted = True
    ui.report.mark("final_clicked")  # Timestamp the single attempt, even on a lost response.
    target.click(timeout=3000)
    deadline = time.monotonic() + 15
    while True:
        ui.guard()
        reference = find(ui.page, "reference")
        if reference:
            ui.report.data["order_reference_if_visible"] = reference.inner_text().strip()
            log.info("Order reference visible")
            return
        if find(ui.page, "success", many_ok=True):
            log.info("Order confirmation visible")
            return
        if time.monotonic() >= deadline:
            raise Stop("Order outcome unknown. Check your purchase history. Never retry blindly.")
        time.sleep(0.2)


def checkout(ui, args):
    ui.report.mark("checkout_started")
    verify_item(ui, "order_row")
    address = ui.require("address").inner_text().strip()
    if not address or re.search(r"tambah alamat|add address", address, re.I):
        raise Stop("No saved address confirmed")
    log.info("Saved shipping address present")
    delivery = shipping(ui)
    payment(ui, choose=True)
    if ui.cfg.VOUCHER_CODE:
        field = ui.require("voucher", enabled=True)
        human_type(field, ui.cfg.VOUCHER_CODE, ui.cfg.STEALTH_ENABLED)
        ui.click(ui.require("apply", enabled=True))
        ui.require("voucher_ok")
    balance(ui)
    final_button(ui)
    verify_item(ui, "order_row")
    if (ui.require("address").inner_text().strip() != address or
            ui.require("shipping").inner_text().strip() != delivery):
        raise Stop("Shipping details changed during checkout")
    payment(ui)
    ui.report.mark("final_button_ready")
    submit(ui, args)
