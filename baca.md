MASTER PROMPT — Shopee Flash-Sale Checkout Assistant (Educational Prototype)
FINAL v2.3

ROLE:
You are a senior QA automation engineer specializing in browser automation,
e-commerce checkout flows, and timing-sensitive UI tests. Build a small,
well-documented PROTOTYPE "Shopee Flash-Sale Checkout Assistant" for my
personal EDUCATIONAL experiment, so I can observe how automated checkout
behaves during a flash sale and how anti-bot mechanisms react to it.

OBJECTIVE:
A Python + Playwright assistant for shopee.co.id using MY OWN personal
buyer account. Supports normal mode (monitor -> cart -> checkout) and
flash-sale mode (time sync -> Buy Now -> queue handling -> checkout),
stopping safely before the final order unless explicitly allowed.
Goal: improve my odds in a personal flash-sale experiment.
NOT bulk buying, NOT resale, NOT multi-account.

SCOPE & ETHICS:
- Educational/personal use only. One account, one product, one order.
- No credential harvesting, no OTP/CAPTCHA/PIN solving, no proxy rotation,
  no multi-account.
- Automate the public web UI only; no private/unofficial APIs.
- No fingerprint spoofing beyond a consistent realistic profile.
- Generous, human-like delays; never hammer the server; respect ToS where
  possible.

TECH STACK:
- Python 3.10+; Playwright (Chromium) SYNC API; persistent context
  (launch_persistent_context).
- argparse, json config, python-dotenv, logging, ntplib (optional),
  playwright-stealth (optional, import inside try/except).
- Prefer installed Google Chrome channel (channel="chrome"); fall back to
  bundled Chromium if unavailable.

CONFIG (config.json / .env; no secrets in code):
- PRODUCT_URL
- FLASH_SALE_MODE (true/false); FLASH_SALE_TIME (ISO 8601 with +07:00)
- STRATEGY: "reload_then_buy" | "buy_now_click" | "cart_checkout" |
  "no_reload_click" | "cart_preloaded"  (default "reload_then_buy")
- PAYMENT_METHOD: "shopeepay" (default in flash-sale mode) |
  "cod" (default in normal mode) | "bank_transfer" | "saved_card"
- VOUCHER_CODE, QUANTITY (default 1), VARIANT_KEYWORD
- CHECK_INTERVAL_MIN / CHECK_INTERVAL_MAX (normal monitor)
- PREFLIGHT_MINUTES (default 10)
- AUTO_CONFIRM (default false)
- VERIFY_TIMEOUT_SECONDS (default 120)
- VERIFY_RESUME_MODE: "enter" | "state" | "auto"
  (ShopeePay PIN -> "state"; OTP/CAPTCHA -> "enter")
- BROWSER_PROFILE_DIR (default ./browser_profile); LOG_DIR (default ./logs)
- STEALTH_ENABLED (default true); FAST_CLICK (default false);
  DETECT_AUTO_UPDATE (default true); KEEPALIVE_MINUTES (default 10)
- CANARY_ENABLED (default false); CANARY_INTERVAL_MS (default 700)
- SHOPEEPAY_CHECK_BALANCE (default true)

FEATURES:

1) LOGIN & SESSION
- Launch persistent context with BROWSER_PROFILE_DIR.
- I log in MANUALLY (phone/email/password/OTP typed by me).
- Never hardcode credentials. Never automate password or OTP entry.
- `python main.py login` opens Shopee, waits until I press Enter, closes,
  profile saved.
- Detect logged-out / session-expired -> stop with clear message telling me
  to re-run the login helper.

2) TIME SYNC
- time_sync.py: compute clock offset via NTP if available, else HTTP Date
  header from shopee.co.id. Display countdown; schedule armed state using
  the offset. Never trust the local clock blindly.

3) PREFLIGHT (T-minus PREFLIGHT_MINUTES)
- Open PRODUCT_URL, dismiss popups politely, verify login state, log
  price/stock/target buttons.
- Let the product page fully load and KEEP the browser open until T-0
  (do NOT launch the browser at T-0).
- If DETECT_AUTO_UPDATE: inject a read-only MutationObserver that logs
  when the Buy Now button changes disabled -> enabled without reload;
  record button_enabled_without_reload in timing_report.json.
- If a "Klaim" button is visible, click it (max 2 retries), log result.
- Call page.bring_to_front(); warn if document.visibilityState !== "visible".

4) NORMAL MONITOR
- Poll price/stock with randomized delays between CHECK_INTERVAL_MIN and
  CHECK_INTERVAL_MAX plus small jitter. Log timestamp, price, availability.
- Stop when purchasable. Never poll faster than the configured minimum.

5) FLASH-SALE MODE
- At T-10 s: enter armed state and log it.
- STRATEGY "reload_then_buy": reload product page around T-0, then click
  the enabled "Beli Sekarang"/"Buy Now".
- STRATEGY "buy_now_click": keep page open, click enabled Buy Now at the
  right moment.
- STRATEGY "no_reload_click" (or --no-reload): wait for button to become
  enabled without reloading, then click.
- STRATEGY "cart_checkout": add to cart, then proceed to checkout.
- STRATEGY "cart_preloaded": item added during preflight; at T-0 open cart,
  verify flash price, then checkout. Price mismatch -> abort + log.
- Detect and log page states: UPCOMING, AVAILABLE, OUT_OF_STOCK, QUEUE,
  LOGIN_REQUIRED, UNKNOWN.
- QUEUE: text like "antrian", "waiting room", "Anda sedang dalam antrian",
  "server sibuk" -> do NOT reload; poll every 1-2 s; log queue position if
  visible.
- "Server sibuk"/"coba lagi" -> retry click max 3 times with 300-600 ms
  gap; check order status before retrying to avoid double order.
- Variant: if VARIANT_KEYWORD set, pick the matching variant; else pick the
  first available/default variant. Set QUANTITY.
- Critical path: only small 50-250 ms micro-delays; no large sleeps.
- FAST_CLICK=true: after verifying visible+enabled, use
  locator.click(force=True, no_wait_after=True). Never force-click an
  ambiguous element.

6) CHECKOUT FLOW
- Confirm saved shipping address.
- Choose default/cheapest shipping option and log which was chosen.
- Select PAYMENT_METHOD. Apply VOUCHER_CODE only if provided.
- Navigate to the final "Buat Pesanan"/"Place Order" button.
- SAFE MODE: do NOT click the final button unless --confirm-order OR
  (flash-sale AND AUTO_CONFIRM). --dry-run ALWAYS stops before final click.

7) HUMAN-IN-THE-LOOP VERIFICATION
- Any verification (OTP, CAPTCHA, slide verification, ShopeePay PIN) ->
  PAUSE, keep browser open, print a loud terminal message, wait.
- VERIFY_RESUME_MODE:
  * "enter": wait for me to press Enter.
  * "state": poll every 200 ms for the configured success selector/text
    and resume WITHOUT Enter.
  * "auto": state first, fall back to Enter.
- PIN FAST-PATH: auto-focus the first PIN input, print
  "KETIK PIN SEKARANG", then wait. NEVER type PIN digits, never store PIN.
- Timeout VERIFY_TIMEOUT_SECONDS -> abort with screenshot.

8) SHOPEEPAY
- Selector must match "ShopeePay" exactly and MUST NOT match "SPayLater",
  "ShopeePayLater", "Cicilan", or "Kartu Kredit".
- Flow ends at the PIN sheet -> human step. Log which PIN UI appeared
  (custom 6-dot keypad vs native input).
- If "Saldo tidak cukup" / insufficient balance appears, stop immediately
  with a clear message.
- SHOPEEPAY_CHECK_BALANCE: before the final click, try to log the visible
  balance; never block the flow if unreadable.

9) LOW-PROFILE MODULE (stealth_profile.py, human_actions.py)
"low-profile hardening", NOT a guaranteed bypass and NOT a security bypass.
Each item toggleable via STEALTH_ENABLED (default true):
- Use installed Google Chrome channel when available; fallback gracefully.
- Launch args: --disable-blink-features=AutomationControlled,
  --start-maximized, --no-first-run, --no-default-browser-check,
  --disable-background-timer-throttling,
  --disable-renderer-backgrounding,
  --disable-backgrounding-occluded-windows.
  Do NOT use --enable-automation.
- Persistent context with a real profile dir; keep cookies/localStorage.
- Context: locale "id-ID", timezone "Asia/Jakarta", viewport 1366x768,
  deviceScaleFactor 1.
- human_actions.py: human_click (small mouse move -> short pause -> click),
  human_type (40-120 ms per char), human_scroll (two small scrolls before
  critical clicks).
- Random 50-250 ms micro-delays between critical actions.
- Optional playwright-stealth via try/except; skip if absent.
- Keep the fingerprint STABLE across runs; a consistent browser beats a
  randomized one. No proxy rotation, no multi-account, no TLS/JA3 spoofing.
- Switchable off with --no-stealth.

10) KEEPALIVE / LATENCY
- `python main.py keepalive`: reload a light Shopee page every
  KEEPALIVE_MINUTES (default 10); stop 60 s before T-0.
- `python main.py latency`: 5 HTTP HEAD requests to shopee.co.id, print
  min/avg RTT, write rtt_ms to timing_report.json.

11) LOGGING / TIMING / SCREENSHOTS
- Millisecond timestamps to LOG_DIR/bot.log.
- Screenshot on every error or unexpected state; HTML dump on error
  (--dump-html-on-error on by default).
- timing_report.json with: target_time, armed_time, page_ready,
  button_enabled, first_available_detected, buy_now_clicked,
  checkout_started, shipping_selected, payment_selected, pin_sheet_shown,
  pin_done, final_button_ready, final_clicked, order_reference_if_visible,
  button_enabled_without_reload, rtt_ms.
- Print a short timing summary in the terminal at the end.

12) ROBUSTNESS
- Centralize selectors in selectors.py; use regex text patterns for both
  Indonesian and English labels.
- Fallback order: get_by_role -> get_by_text(regex) -> CSS/XPath.
- Wrap every wait in try/except with clear log messages.
- Max 3 retries per step with short backoff, then abort with screenshot.
- Dismiss app-download banner, promo/voucher popup, notification prompt
  only if it blocks the flow.
- Unknown DOM state -> log and pause/abort rather than guessing.
- A missing selector must NEVER crash: log "SELECTOR_NOT_FOUND: <name>",
  save screenshot + HTML dump, then pause or abort gracefully.

DIAGNOSTIC / SELECTOR DISCOVERY:
- `python main.py inspect [--url URL]`: open the page, wait, save
  logs/inspect_<timestamp>.html and .png, plus a text list of all visible
  buttons/links with role and text.
- Every selectors.py entry must have: name, role/text/CSS fallbacks, and a
  TODO comment "verify against live Shopee".

OFFLINE FIXTURES (so the bot can self-test without Shopee):
- fixtures/product_upcoming.html, product_available.html, queue.html,
  checkout.html, plus a PIN-sheet fixture where the sheet visibly disappears
  to test "state" resume.
- `python main.py selftest` runs state detection, checkout navigation, and
  state-resume logic against these fixtures via file:// URLs; must pass
  offline.

DELIVERABLES:
main.py, login_helper.py, monitor.py, flash_sale.py, checkout.py,
human_verify.py, time_sync.py, selectors.py, stealth_profile.py,
human_actions.py, logger_util.py, config.example.json, requirements.txt,
README.md (English AND Indonesian), fixtures/*.

CLI:
- python main.py login
- python main.py smoke
- python main.py selftest
- python main.py inspect [--url URL]
- python main.py stealthcheck
- python main.py monitor
- python main.py checkout --dry-run
- python main.py flashsale --dry-run
- python main.py flashsale --confirm-order
- python main.py keepalive
- python main.py latency
Flags: --url, --flash-sale, --confirm-order, --auto-confirm, --dry-run,
--headless, --config, --no-stealth, --no-reload, --fast-click, --canary

stealthcheck: opens a public bot-detection test page (URL in config,
default https://bot.sannysoft.com) and prints navigator.webdriver, user
agent, platform, languages, timezone, screen size, plus a screenshot.

CODEX EXECUTION NOTES:
- Ask at most 3 clarifying questions, then proceed with safe defaults.
- Build the project file by file with clear comments.
- Do NOT log in or place orders yourself; you have no credentials.
- Run: pip install -r requirements.txt; playwright install chromium.
- Provide a smoke test that only opens shopee.co.id homepage and prints
  the page title.
- Give exact commands to run each phase locally.
- Do not invent private APIs; use the web UI only.
- Mark likely-to-change selectors with TODO; never claim they are verified.
- If a requirement is ambiguous, choose the simplest safe default and
  document it in README.

DEFINITION OF DONE:
- Fresh install: `python main.py smoke` exits 0 (prints title or a clear
  "blocked by anti-bot" message, never a crash).
- `python main.py login` opens a visible window and waits for Enter.
- `python main.py selftest` passes fully offline, with AND without
  --no-stealth.
- Missing selector -> graceful SELECTOR_NOT_FOUND + screenshot + HTML dump.
- visibilityState warning appears if the tab is hidden.
- timing_report.json is valid JSON containing the required keys.
- README contains: setup, login, dry-run, real order, ShopeePay flow, PIN
  pause, stealth toggles, Speed Playbook, Troubleshooting.

ASSUMPTIONS TO WRITE IN README:
- Login/CAPTCHA/queue can appear at any time; the bot pauses for me.
- Selectors are best-effort; run `inspect` and update selectors.py when
  Shopee changes its UI.
- Add browser_profile/, logs/, session/ to .gitignore; never commit them.
- Only one bot instance at a time (profile lock).
- This bot reduces reaction time; it does NOT guarantee winning.
- Claims to test empirically: auto-update without reload, cart preload
  price, queue timing, RTT.

CODEX MUST NOT:
- invent private API endpoints,
- claim selectors are verified,
- click the final order button without the required flags,
- add stealth/proxy/anti-detect libraries beyond the LOW-PROFILE module.

NON-GOALS:
CAPTCHA solving, OTP interception, PIN automation, multi-account, resale,
headless stealth tricks, TLS/JA3 spoofing.

SUCCESS CRITERIA:
- `python main.py smoke` launches Chromium and opens the Shopee homepage.
- `python main.py flashsale --dry-run` reaches the final order button and
  stops without ordering.
- Logs, screenshots, and timing_report.json are produced.
- README explains setup, login, dry-run, and real-order steps clearly.

FINAL OUTPUT FROM CODEX:
- File tree.
- Exact commands to run, phase by phase.
- A "what I could not verify" list (selectors, live login, queue).