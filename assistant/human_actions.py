"""Short interaction pauses. Never use the typing helper for credentials."""
import random
import time

from .logger_util import Stop
from .selectors import SPECS


def micro_delay():
    time.sleep(random.uniform(0.05, 0.25))


def human_scroll(page):
    for dy in (32, -32):
        page.mouse.wheel(0, dy)
        time.sleep(0.025)


def human_type(loc, text, enabled):
    loc.fill("")
    if not enabled:
        loc.fill(text)
        return
    for char in text:
        loc.press_sequentially(char, delay=random.randint(40, 120))


def human_click(page, loc, enabled, *, fast=False):
    if loc.count() != 1 or not loc.is_visible() or not loc.is_enabled():
        raise Stop("Click target unavailable or ambiguous")
    if enabled:
        human_scroll(page)
        loc.hover(timeout=1500)
        micro_delay()
    # Bind to this element. A re-render must never retarget a click to Place Order.
    target = loc.element_handle(timeout=1000)
    label = target.evaluate("""e => {
        const b = e.closest('button,a,[role=button]') || e;
        return [b.innerText || '', b.getAttribute('aria-label') || '', b.value || ''];
    }""")
    if any(SPECS["final"].regex.fullmatch(t.strip()) for t in label):
        raise Stop("Place Order is reserved for the confirmation gate")
    if fast:
        target.click(trial=True, timeout=1000)
        if not target.is_visible() or not target.is_enabled():
            raise Stop("Fast click target changed")
        target.click(force=True, no_wait_after=True, timeout=1000)
    else:
        target.click(timeout=2500)
