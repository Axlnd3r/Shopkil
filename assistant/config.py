"""Validated configuration. Explicit flags win over environment, .env, JSON."""
import argparse
import json
import math
import os
from dataclasses import dataclass, fields
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

HOME = "https://shopee.co.id/"
STRATEGIES = ("reload_then_buy", "buy_now_click", "no_reload_click",
              "cart_checkout", "cart_preloaded")
PAYMENTS = ("shopeepay", "cod", "bank_transfer", "saved_card")


@dataclass
class Settings:
    PRODUCT_URL: str = ""
    FLASH_SALE_MODE: bool = False
    FLASH_SALE_TIME: str = ""
    STRATEGY: str = "reload_then_buy"
    PAYMENT_METHOD: str = ""
    VOUCHER_CODE: str = ""
    QUANTITY: int = 1
    VARIANT_KEYWORD: str = ""
    CHECK_INTERVAL_MIN: float = 30.0
    CHECK_INTERVAL_MAX: float = 60.0
    PREFLIGHT_MINUTES: float = 10.0
    AUTO_CONFIRM: bool = False
    VERIFY_TIMEOUT_SECONDS: int = 120
    VERIFY_RESUME_MODE: str = "auto"
    VERIFY_SUCCESS_SELECTOR: str = ""
    VERIFY_SUCCESS_TEXT: str = ""
    BROWSER_PROFILE_DIR: str = "./browser_profile"
    LOG_DIR: str = "./logs"
    STEALTH_ENABLED: bool = True
    FAST_CLICK: bool = False
    DETECT_AUTO_UPDATE: bool = True
    KEEPALIVE_MINUTES: float = 10.0
    CANARY_ENABLED: bool = False
    CANARY_INTERVAL_MS: int = 700
    SHOPEEPAY_CHECK_BALANCE: bool = True
    STEALTHCHECK_URL: str = "https://bot.sannysoft.com"
    FLASH_PRICE_IDR: int = 0

    @property
    def payment(self):
        return self.PAYMENT_METHOD or ("shopeepay" if self.FLASH_SALE_MODE else "cod")

    def target(self):
        try:
            value = datetime.fromisoformat(self.FLASH_SALE_TIME)
        except ValueError as exc:
            raise ValueError("Set FLASH_SALE_TIME to ISO 8601 with +07:00") from exc
        if value.utcoffset() != timedelta(hours=7):
            raise ValueError("FLASH_SALE_TIME must include +07:00")
        return value


def shopee_url(url):
    parsed = urlsplit(url)
    return (parsed.scheme == "https" and parsed.netloc.lower() in
            ("shopee.co.id", "www.shopee.co.id"))


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Single-product Shopee checkout experiment")
    p.add_argument("command", choices=("login", "smoke", "selftest", "inspect",
                   "stealthcheck", "monitor", "checkout", "flashsale", "keepalive", "latency"))
    p.add_argument("--url")
    p.add_argument("--config", type=Path)
    p.add_argument("--dump-html-on-error", action=argparse.BooleanOptionalAction, default=True)
    for flag in ("flash-sale", "confirm-order", "auto-confirm", "dry-run", "headless",
                 "no-stealth", "no-reload", "fast-click", "canary"):
        p.add_argument("--" + flag, action="store_true")
    return p.parse_args(argv)


def settings(args):
    cfg = Settings()
    if args.command != "selftest":
        path = args.config or Path("config.json")
        data = json.loads(path.read_text(encoding="utf-8")) if args.config or path.exists() else {}
        if not isinstance(data, dict):
            raise ValueError("Configuration must be a JSON object")
        unknown = data.keys() - vars(cfg).keys()
        if unknown:
            raise ValueError(f"Unknown setting(s) {sorted(unknown)}")
        env = {**dotenv_values(".env", interpolate=False), **os.environ}
        for field in fields(cfg):
            key = field.name
            value = env.get(key, data.get(key, getattr(cfg, key)))
            if key in env and isinstance(value, str) and field.type != str:
                try:
                    value = json.loads(value.strip().lower())
                except ValueError as exc:
                    raise ValueError(f"Invalid environment setting {key}") from exc
            if field.type == float and type(value) is int:
                value = float(value)
            if type(value) is not field.type or (field.type == float and not math.isfinite(value)):
                raise ValueError(f"{key} must be {field.type.__name__}")
            setattr(cfg, key, value)
    if args.url is not None:
        cfg.PRODUCT_URL = args.url
    if args.no_reload:
        cfg.STRATEGY = "no_reload_click"
    if args.no_stealth:
        cfg.STEALTH_ENABLED = False
    cfg.FLASH_SALE_MODE |= args.flash_sale or args.command == "flashsale"
    cfg.AUTO_CONFIRM |= args.auto_confirm
    cfg.FAST_CLICK |= args.fast_click
    cfg.CANARY_ENABLED |= args.canary
    if cfg.STRATEGY not in STRATEGIES or cfg.payment not in PAYMENTS:
        raise ValueError("Unknown strategy or payment method")
    if cfg.VERIFY_RESUME_MODE not in ("auto", "state", "enter"):
        raise ValueError("Unknown verification resume mode")
    if not 0 < cfg.CHECK_INTERVAL_MIN <= cfg.CHECK_INTERVAL_MAX:
        raise ValueError("Intervals must have 0 < minimum <= maximum")
    if min(cfg.QUANTITY, cfg.CANARY_INTERVAL_MS, cfg.VERIFY_TIMEOUT_SECONDS,
           cfg.KEEPALIVE_MINUTES) <= 0 or min(cfg.PREFLIGHT_MINUTES, cfg.FLASH_PRICE_IDR) < 0:
        raise ValueError("Invalid quantity, price or timing setting")
    if not cfg.BROWSER_PROFILE_DIR.strip() or not cfg.LOG_DIR.strip():
        raise ValueError("Provide profile and log directories")
    if args.command in ("monitor", "checkout", "flashsale") or (
            args.command == "inspect" and cfg.PRODUCT_URL):
        if not shopee_url(cfg.PRODUCT_URL):
            raise ValueError("Set PRODUCT_URL or --url to an HTTPS shopee.co.id URL")
    if args.command in ("checkout", "flashsale") and cfg.FLASH_SALE_MODE:
        cfg.target()
        if cfg.STRATEGY == "cart_preloaded" and not cfg.FLASH_PRICE_IDR:
            raise ValueError("cart_preloaded requires FLASH_PRICE_IDR (unit price in rupiah)")
    return cfg


def order_allowed(cfg, args):
    return (args.command in ("checkout", "flashsale") and not args.dry_run
            and (args.confirm_order or (cfg.FLASH_SALE_MODE and cfg.AUTO_CONFIRM)))
