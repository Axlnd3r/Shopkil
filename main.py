"""Shopee checkout UI experiment. Run python main.py --help."""
import sys
from pathlib import Path

from playwright.sync_api import Error

from assistant.checkout import add_to_cart, checkout, from_cart
from assistant.config import HOME, order_allowed, parse_args, settings
from assistant.flash_sale import flashsale, keepalive
from assistant.logger_util import Report, Stop, capture, configure, log
from assistant.login_helper import login, smoke
from assistant.monitor import choose, monitor
from assistant.stealth_profile import browser, stealthcheck
from assistant.time_sync import Schedule, latency
from assistant.ui import UI


def run(args, cfg, report):
    cmd = args.command
    if cmd == "latency":
        return latency(report)
    is_sale = cmd in ("checkout", "flashsale") and cfg.FLASH_SALE_MODE
    if cmd in ("checkout", "flashsale"):
        log.warning("Order submission %s", "AUTHORIZED" if order_allowed(cfg, args) else "DISABLED")
    if is_sale or cmd == "keepalive":
        schedule = Schedule(cfg, report)
        if is_sale:
            schedule.wait_until(max(10, cfg.PREFLIGHT_MINUTES * 60))
    with browser(cfg, args) as page:
        ui = UI(page, cfg, report, offline=cmd == "selftest")
        if cmd == "smoke":
            smoke(page)
        elif cmd == "login":
            login(page)
        elif cmd == "inspect":
            page.goto(cfg.PRODUCT_URL or HOME, wait_until="load")
            page.wait_for_timeout(1500)
            capture(page, cfg.LOG_DIR, "inspect")
        elif cmd == "stealthcheck":
            stealthcheck(page, cfg)
        elif cmd == "selftest":
            from assistant.selftest import selftest
            selftest(ui, args)
        elif cmd == "keepalive":
            keepalive(ui, schedule)
        elif is_sale:
            flashsale(ui, args, schedule)
        else:
            monitor(ui)
            if cmd == "checkout":
                choose(ui)
                add_to_cart(ui)
                from_cart(ui)
                checkout(ui, args)


def main(argv=None):
    args = parse_args(argv)
    try:
        cfg = settings(args)
        configure(Path(cfg.LOG_DIR))
    except (OSError, ValueError, OverflowError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    report = Report(cfg.LOG_DIR)
    try:
        run(args, cfg, report)
        return 0
    except KeyboardInterrupt:
        log.warning("Interrupted. Check order history before restarting.")
        return 130
    except (Stop, ValueError, OSError) as exc:
        log.error("%s", exc)
    except Error as exc:
        # Avoid Playwright call logs that may contain entered values or cookies.
        message = str(exc).splitlines()[0]
        log.error("Browser failure: %s. Check browser installation, profile lock and connectivity.",
                  message.split(" at https://")[0])
    except Exception as exc:
        log.error("Unexpected %s. Stopping without further clicks.", type(exc).__name__)
    finally:
        try:
            report.save()
        except OSError as exc:
            log.error("Could not write report: %s", exc)
    return 1


if __name__ == "__main__":
    sys.exit(main())
