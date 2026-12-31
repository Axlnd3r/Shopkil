"""Bounded page transitions, common interrupts and selector failure handling."""
import random
import time
from urllib.parse import urlsplit

from playwright.sync_api import Error

from .config import shopee_url
from .human_actions import human_click
from .human_verify import challenge, resume
from .logger_util import Stop, log
from .selectors import (BLOCKED, BUSY, INSUFFICIENT, POSITION, QUEUE, SPECS,
                        find)

LOGIN_STOP = "LOGIN_REQUIRED. Run python main.py login and try again."


class UI:
    def __init__(self, page, cfg, report, *, offline=False):
        self.page = page
        self.cfg = cfg
        self.report = report
        self.offline = offline
        self.submitted = False
        self.product = None
        self.variant = None

    def check_origin(self):
        url = self.page.url
        if self.offline and url.startswith("file://"):
            return
        if self.offline or not shopee_url(url):
            raise Stop("Unexpected page origin. No checkout actions allowed.")

    def goto(self, url=None):
        if url:
            self.page.goto(url, wait_until="domcontentloaded")
        else:
            self.guard()
            self.page.reload(wait_until="domcontentloaded")
        self.guard()

    def body(self):
        return self.page.locator("body").inner_text(timeout=3000)

    def guard(self, *, retry_prompt=False):
        """No navigation while queued. Explicit retry prompts are handled by advance()."""
        deadline = time.monotonic() + self.cfg.VERIFY_TIMEOUT_SECONDS
        while True:
            self.check_origin()
            text = self.body()
            if INSUFFICIENT.search(text):
                raise Stop("Saldo tidak cukup / insufficient balance")
            kind = challenge(self.page)
            if kind:
                resume(self.page, kind, self.cfg, self.report)
                continue
            path = urlsplit(self.page.url).path
            if "/buyer/login" in path or find(self.page, "login", many_ok=True):
                raise Stop(LOGIN_STOP)
            if BLOCKED.search(text):
                raise Stop("Access blocked by anti-bot or site restriction")
            if retry_prompt and BUSY.search(text) and not QUEUE.search(
                    text.replace("Server sibuk", "").replace("server sibuk", "")):
                return text
            if not QUEUE.search(text):
                return text
            if time.monotonic() >= deadline:
                raise Stop("Queue timeout. No reload or resubmission.")
            pos = POSITION.search(text)
            log.info("QUEUE position %s", pos.group(1) if pos else "unknown")
            time.sleep(random.uniform(1, 2))

    def require(self, name, root=None, *, enabled=False, attempts=4):
        for i in range(attempts):
            self.guard()
            loc = find(root or self.page, name)
            if loc and (not enabled or loc.is_enabled()):
                return loc
            if i + 1 < attempts:
                time.sleep(0.20 * (i + 1))
        raise Stop(f"SELECTOR_NOT_FOUND: {name}" if not loc else f"Disabled control: {name}")

    def click(self, loc, *, critical=False):
        self.guard()
        if self.submitted:
            raise Stop("No more automated clicks after submission")
        human_click(self.page, loc, self.cfg.STEALTH_ENABLED,
                    fast=critical and self.cfg.FAST_CLICK)

    def dismiss(self, target):
        popup = find(self.page, "popup")
        if not popup:
            return
        try:
            target.click(trial=True, timeout=400)
        except Error:
            close = self.require("close", popup)
            self.click(close)
            log.info("Dismissed blocking prompt")

    def advance(self, name, destination):
        """Only replay navigation clicks with an explicit rejection and no order evidence."""
        for attempt in range(4):
            button = self.require(name, enabled=True)
            self.dismiss(button)
            self.click(button, critical=True)
            if name == "buy":
                self.report.mark("buy_now_clicked")
            deadline = time.monotonic() + 12
            while True:
                text = self.guard(retry_prompt=True)
                if find(self.page, destination):
                    return
                if self.submitted or find(self.page, "success", many_ok=True) or find(
                        self.page, "reference", many_ok=True):
                    raise Stop("Order status changed. Verify manually before continuing.")
                if BUSY.search(text) and find(self.page, name):
                    if attempt == 3:
                        raise Stop("Busy after three retries")
                    time.sleep(random.uniform(0.3, 0.6))
                    if find(self.page, destination):
                        return
                    if find(self.page, "success", many_ok=True) or find(
                            self.page, "reference", many_ok=True):
                        raise Stop("Order already visible. Aborting retry.")
                    log.info("Rejected %s, retry %d/3", name, attempt + 1)
                    break
                if time.monotonic() >= deadline:
                    raise Stop(f"SELECTOR_NOT_FOUND: {destination}")
                time.sleep(0.15)
