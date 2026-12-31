"""Persistent headed Chrome profile. No authentication data is exported."""
import json
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import Error, sync_playwright

from .logger_util import Stop, capture, log

PROFILE_ARGS = [
    "--start-maximized", "--no-first-run", "--no-default-browser-check",
    "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows",
]


def launch(pw, directory, cfg, headless):
    options = dict(headless=headless, locale="id-ID", timezone_id="Asia/Jakarta",
                   viewport={"width": 1366, "height": 768}, device_scale_factor=1)
    if cfg.STEALTH_ENABLED:
        options["args"] = list(PROFILE_ARGS)
        if not headless:
            options["args"].append("--disable-blink-features=AutomationControlled")
            options["ignore_default_args"] = ["--enable-automation"]
        try:
            return pw.chromium.launch_persistent_context(directory, channel="chrome", **options)
        except Error as exc:
            if "not found" not in str(exc).lower() and "doesn't exist" not in str(exc).lower():
                raise
            log.info("Chrome unavailable, using Playwright Chromium")
    return pw.chromium.launch_persistent_context(directory, **options)


def optional_profile(context):
    try:
        from playwright_stealth import Stealth
    except ImportError:
        log.info("Optional playwright-stealth v2 unavailable, skipping")
        return
    # Keep native platform, hardware, user agent and graphics values.
    profile = Stealth(navigator_languages_override=("id-ID", "id"),
                      navigator_platform=False, navigator_user_agent=False,
                      navigator_hardware_concurrency=False, webgl_vendor=False)
    profile.apply_stealth_sync(context)


@contextmanager
def browser(cfg, args):
    isolated = args.command in ("selftest", "stealthcheck", "smoke")
    headless = args.command in ("selftest", "smoke") or (args.headless and args.command != "login")
    with TemporaryDirectory(prefix="shopee-test-") as tmp, sync_playwright() as pw:
        directory = tmp if isolated else str(Path(cfg.BROWSER_PROFILE_DIR).resolve())
        context = launch(pw, directory, cfg, headless)
        try:
            context.set_default_timeout(2500)
            context.set_default_navigation_timeout(30000)
            if args.command == "selftest":
                context.set_offline(True)
            if cfg.STEALTH_ENABLED and not headless:
                optional_profile(context)
            page = context.pages[0] if context.pages else context.new_page()
            try:
                yield page
            except (Exception, KeyboardInterrupt):
                capture(page, cfg.LOG_DIR, dump=args.dump_html_on_error,
                        sensitive=args.command == "login")
                raise
        finally:
            context.close()


def stealthcheck(page, cfg):
    if urlsplit(cfg.STEALTHCHECK_URL).scheme != "https":
        raise Stop("STEALTHCHECK_URL must use HTTPS")
    page.goto(cfg.STEALTHCHECK_URL, wait_until="domcontentloaded")
    result = page.evaluate("""() => ({
        webdriver: navigator.webdriver, userAgent: navigator.userAgent,
        platform: navigator.platform, languages: navigator.languages,
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        screen: [screen.width,screen.height]
    })""")
    print(json.dumps(result, indent=2))
    capture(page, cfg.LOG_DIR, "stealthcheck", dump=False)
