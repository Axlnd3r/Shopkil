"""Preflight, arming and strategy dispatch. The canary never requests a page."""
import time

from .checkout import add_to_cart, checkout, from_cart
from .config import HOME
from .logger_util import Stop, log
from .monitor import (choose, claim, detect, install_observer, observe, prepare,
                      read_observer, visibility)


def keepalive(ui, schedule):
    first = True
    while schedule.remaining() > 60:
        ui.goto(HOME if first else None)
        first = False
        log.info("Keepalive completed")
        time.sleep(max(0, min(ui.cfg.KEEPALIVE_MINUTES * 60, schedule.remaining() - 60)))
    log.info("Keepalive finished. Profile will be released.")


def flashsale(ui, args, schedule):
    cfg = ui.cfg
    strategy = cfg.STRATEGY
    prepare(ui)
    if cfg.DETECT_AUTO_UPDATE:
        install_observer(ui.page)
    claim(ui)
    if strategy == "cart_preloaded":
        choose(ui)
        add_to_cart(ui)
    elif strategy != "reload_then_buy":
        choose(ui)

    def tick():
        ui.guard()
        read_observer(ui)
        if cfg.CANARY_ENABLED:
            log.info("Local canary %s", detect(ui.page))

    interval = cfg.CANARY_INTERVAL_MS / 1000 if cfg.CANARY_ENABLED else 1.0
    schedule.wait_until(10, tick, interval)
    ui.page.bring_to_front()
    visibility(ui.page)
    ui.report.mark("armed_time")
    log.info("ARMED with %s", strategy)
    schedule.wait_until(0, tick, interval)
    ui.guard()
    read_observer(ui)
    if strategy == "cart_preloaded":
        from_cart(ui)
    else:
        if strategy == "reload_then_buy":
            ui.goto()
            if ui.require("title").inner_text().strip() != ui.product:
                raise Stop("Product changed after reload")
        choose(ui)
        deadline = time.monotonic() + cfg.VERIFY_TIMEOUT_SECONDS
        while True:
            ui.guard()
            state = detect(ui.page)
            read_observer(ui)
            if state == "AVAILABLE":
                observe(ui)
                break
            if state != "UPCOMING" or time.monotonic() >= deadline:
                raise Stop(f"Buy Now unavailable at sale time ({state})")
            time.sleep(0.15)
        if strategy == "cart_checkout":
            add_to_cart(ui)
            from_cart(ui)
        else:
            ui.advance("buy", "address")
    checkout(ui, args)
