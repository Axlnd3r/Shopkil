"""Product observation. Network polling and local DOM observations are separate."""
import random
import re
import time

from .logger_util import Stop, log
from .selectors import QUEUE, SOLD, SPECS, UPCOMING, find, matches, selected
from .ui import LOGIN_STOP


def classify(text, *, logged_out=False, enabled=False, disabled=False):
    if logged_out:
        return "LOGIN_REQUIRED"
    if QUEUE.search(text):
        return "QUEUE"
    if SOLD.search(text):
        return "OUT_OF_STOCK"
    if enabled:
        return "AVAILABLE"
    if disabled or UPCOMING.search(text):
        return "UPCOMING"
    return "UNKNOWN"


def detect(page):
    buy = find(page, "buy")
    return classify(page.locator("body").inner_text(),
                    logged_out=bool(find(page, "login", many_ok=True)),
                    enabled=bool(buy and buy.is_enabled()),
                    disabled=bool(buy and not buy.is_enabled()))


def observe(ui):
    ui.guard()
    state = detect(ui.page)
    if state == "LOGIN_REQUIRED":
        raise Stop(LOGIN_STOP)
    price = find(ui.page, "price")
    stock = find(ui.page, "stock")
    log.info("%s price=%s stock=%s buy=%s add=%s", state,
             price.inner_text() if price else "unreadable",
             stock.inner_text() if stock else "unreadable",
             bool(find(ui.page, "buy")), bool(find(ui.page, "add")))
    if state == "AVAILABLE":
        ui.report.mark("button_enabled")
        ui.report.mark("first_available_detected")
    return state


def prepare(ui):
    ui.goto(ui.cfg.PRODUCT_URL)
    for i in range(4):
        state = detect(ui.page)
        if state != "UNKNOWN" and find(ui.page, "account", many_ok=True):
            break
        if i < 3:
            time.sleep(0.4 * (i + 1))
            ui.guard()
    if not find(ui.page, "account", many_ok=True):
        raise Stop("SELECTOR_NOT_FOUND: account. Check session with python main.py login")
    if state == "UNKNOWN":
        raise Stop("UNKNOWN product page. Run inspect to check selectors.")
    title = ui.require("title").inner_text().strip()
    if not title or (ui.product and title != ui.product):
        raise Stop("Unexpected product title")
    ui.product = title
    ui.page.bring_to_front()
    visibility(ui.page)
    control = find(ui.page, "buy") or find(ui.page, "add")
    if control:
        ui.dismiss(control)
    ui.report.mark("page_ready")
    return observe(ui)


def visibility(page):
    if page.evaluate("document.visibilityState") != "visible":
        log.warning("document.visibilityState is hidden. Bring the tab to the foreground.")


def choose(ui):
    """Choose one unambiguous option per group and check the actual quantity."""
    ui.guard()
    keyword = ui.cfg.VARIANT_KEYWORD.casefold().strip()
    groups = matches(ui.page, "variants").all()
    if keyword and not groups:
        raise Stop("SELECTOR_NOT_FOUND: variants")
    picked = []
    keyword_found = False
    for group in groups:
        options = [o for o in matches(group, "option").all() if o.is_enabled()
                   and not o.evaluate("e => e.matches('.disabled,.product-variation--disabled')")]
        if not options:
            raise Stop("No enabled variant")
        candidates = [o for o in options if keyword and keyword in o.inner_text().casefold()]
        if len(candidates) > 1:
            raise Stop("Ambiguous VARIANT_KEYWORD")
        keyword_found |= bool(candidates)
        choice = candidates[0] if candidates else next((o for o in options if selected(o)), options[0])
        label = choice.inner_text().strip()
        if not selected(choice):
            ui.click(choice)
        if not selected(choice):
            raise Stop("Could not confirm selected variant")
        picked.append(label)
    if keyword and not keyword_found:
        raise Stop("No available matching variant")
    if ui.variant is not None and picked != ui.variant:
        raise Stop("Variant changed after preflight")
    ui.variant = picked
    qty = ui.require("qty")
    expected = str(ui.cfg.QUANTITY)
    if qty.input_value() != expected:
        qty.fill(expected)
        qty.blur()
        if qty.input_value() != expected:
            raise Stop("Quantity rejected")


def monitor(ui):
    state = prepare(ui)
    while state != "AVAILABLE":
        if state not in ("OUT_OF_STOCK", "UPCOMING"):
            raise Stop(f"Unexpected product state {state}")
        low, high = ui.cfg.CHECK_INTERVAL_MIN, ui.cfg.CHECK_INTERVAL_MAX
        delay = min(high, random.uniform(low, high) + random.uniform(0, 0.5))
        log.info("Next network check in %.2f s", delay)
        time.sleep(delay)
        ui.goto()
        state = observe(ui)
    return state


def claim(ui):
    for attempt in range(3):
        ui.guard()
        control = find(ui.page, "claim")
        if not control or not control.is_enabled():
            if attempt:
                log.info("Claim control disappeared or disabled")
            return
        ui.click(control)
        time.sleep(0.35)
        if not re.search("coba lagi|try again", ui.guard(), re.I):
            log.info("Claim clicked once, no explicit retry prompt")
            return
    raise Stop("Claim rejected after two retries")


def install_observer(page):
    page.evaluate(r"""pattern => {
        const label = new RegExp(pattern,'i');
        const enabled = () => {
            const buttons = [...document.querySelectorAll('button,[role=button]')]
                .filter(b => b.getClientRects().length &&
                    label.test((b.getAttribute('aria-label') || b.innerText).trim()));
            if (buttons.length !== 1) return null;
            return !buttons[0].matches(':disabled,[aria-disabled=true],.disabled');
        };
        let previous = enabled();
        window.__saleEnabledAt = null;
        new MutationObserver(() => {
            const current = enabled();
            if (previous === false && current === true && !window.__saleEnabledAt)
                window.__saleEnabledAt = Date.now();
            if (current !== null) previous = current;
        }).observe(document.documentElement, {
            attributes: true, childList: true, subtree: true, characterData: true
        });
    }""", SPECS["buy"].text)


def read_observer(ui):
    if not ui.cfg.DETECT_AUTO_UPDATE or ui.report.data["button_enabled_without_reload"]:
        return
    when = ui.page.evaluate("window.__saleEnabledAt")
    if when:
        ui.report.data["button_enabled_without_reload"] = True
        ui.report.mark("button_enabled", when / 1000)
        log.info("Buy Now enabled without reload")
