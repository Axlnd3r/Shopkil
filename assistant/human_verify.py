"""Pause for human input in the browser. Never read PIN or OTP values."""
import os
import select
import sys
import time

from .logger_util import Stop, log
from .selectors import INSUFFICIENT, find, matches


def enter_pressed():
    if os.name == "nt":
        import msvcrt
        return msvcrt.kbhit() and msvcrt.getwch() in ("\r", "\n")
    try:
        return bool(select.select([sys.stdin], [], [], 0)[0] and sys.stdin.readline())
    except (OSError, ValueError):
        return False


def challenge(page):
    if find(page, "pin", many_ok=True):
        return "pin"
    if find(page, "challenge", many_ok=True):
        return "challenge"
    return None


def resume(page, kind, cfg, report):
    is_pin = kind == "pin"
    if is_pin:
        report.mark("pin_sheet_shown")
        fields = matches(page, "pin_input")
        if fields.count():
            log.warning("Native PIN input")
            fields.first.focus(timeout=1000)
        else:
            log.warning("Custom PIN sheet / six-dot keypad (no visible native input)")
        log.warning(">>> KETIK PIN SEKARANG <<<")
    else:
        log.warning(">>> COMPLETE CAPTCHA / OTP MANUALLY IN THE BROWSER <<<")

    mode = cfg.VERIFY_RESUME_MODE
    start = time.monotonic()
    deadline = start + cfg.VERIFY_TIMEOUT_SECONDS
    prompt = False
    entered = False
    while time.monotonic() < deadline:
        if INSUFFICIENT.search(page.locator("body").inner_text()):
            raise Stop("Saldo tidak cukup / insufficient balance")
        cleared = not find(page, kind, many_ok=True)
        if mode != "enter" and cleared:
            custom = cfg.VERIFY_SUCCESS_SELECTOR or cfg.VERIFY_SUCCESS_TEXT
            selector_ok = cfg.VERIFY_SUCCESS_SELECTOR and page.locator(
                cfg.VERIFY_SUCCESS_SELECTOR).first.is_visible()
            text_ok = cfg.VERIFY_SUCCESS_TEXT and page.get_by_text(
                cfg.VERIFY_SUCCESS_TEXT, exact=True).first.is_visible()
            if not custom or selector_ok or text_ok:
                break
        if mode == "enter" or (mode == "auto" and time.monotonic() - start >= 3):
            if not prompt:
                log.warning("Press Enter in this terminal after completing verification.")
                prompt = True
            entered = entered or enter_pressed()
            if entered and cleared:
                break
        time.sleep(0.2)
    else:
        raise Stop("Human verification timed out")
    if is_pin:
        report.mark("pin_done")
    log.info("Verification UI cleared. Checking the resulting page.")
