"""Run-local reports and sanitized, local-only diagnostic artifacts."""
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

WIB = timezone(timedelta(hours=7))
log = logging.getLogger("assistant")
KEYS = """target_time armed_time page_ready button_enabled first_available_detected
buy_now_clicked checkout_started shipping_selected payment_selected pin_sheet_shown
pin_done final_button_ready final_clicked order_reference_if_visible
button_enabled_without_reload rtt_ms""".split()


class Stop(Exception):
    """A known condition that terminates the run without guessing."""


def timestamp(epoch=None):
    return datetime.fromtimestamp(time.time() if epoch is None else epoch, WIB).isoformat(
        timespec="milliseconds")


def configure(directory):
    path = Path(directory)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    for existing in list(log.handlers):
        existing.close()
        log.removeHandler(existing)
    log.setLevel(logging.INFO)
    for handler in (logging.FileHandler(path / "bot.log", encoding="utf-8"),
                    logging.StreamHandler()):
        handler.setFormatter(logging.Formatter("%(asctime)s.%(msecs)03d %(levelname)s %(message)s",
                                               datefmt="%Y-%m-%d %H:%M:%S"))
        log.addHandler(handler)


class Report:
    def __init__(self, directory):
        self.path = Path(directory) / "timing_report.json"
        self.data = dict.fromkeys(KEYS)
        self.data["button_enabled_without_reload"] = False
        self.offset = 0.0

    def mark(self, key, epoch=None):
        if self.data[key] is None:
            self.data[key] = timestamp((epoch if epoch is not None else time.time()) + self.offset)
            log.info("%s %s", key, self.data[key])

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        tmp.replace(self.path)
        log.info("Timing summary  %s", "  ".join(f"{k}={v}" for k, v in self.data.items()
                                                 if v is not None))


# Preserve DOM structure and visible labels, discard scripts, form data, links
# and tokens. A sensitive page is captured as structure only.
SANITIZE = r"""sensitive => {
  const root = document.documentElement.cloneNode(true);
  root.querySelectorAll('script,style,template,noscript,iframe,object,embed,meta,link,svg')
      .forEach(e => e.remove());
  for (const el of [root, ...root.querySelectorAll('*')]) {
    if (el.matches('textarea,[contenteditable], [data-sensitive], [data-testid*="address"]'))
      el.replaceChildren();
    for (const a of [...el.attributes]) {
      if (!['class','role','data-testid','type','disabled','aria-disabled','aria-checked'].includes(a.name))
        el.removeAttribute(a.name);
    }
  }
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_COMMENT | NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const n = walk.currentNode;
    if (sensitive || n.nodeType === 8) n.nodeValue = '';
  }
  return '<!doctype html>\n' + root.outerHTML;
}"""


def capture(page, directory, prefix="error", dump=True, sensitive=False):
    base = Path(directory) / (prefix + "_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    if not page or page.is_closed():
        log.warning("Page unavailable for diagnostics")
        return
    try:
        sensitive |= page.evaluate(r"""() => !!document.querySelector(
            'input[type=password],input[autocomplete=one-time-code],[data-testid=pin-sheet]'
        ) || /captcha|verifikasi|verification|\bOTP\b|\bPIN\b/i.test(document.body.innerText)""")
    except Exception:
        sensitive = True
    try:
        mask = "body" if sensitive else (
            'input,textarea,iframe,[contenteditable],[data-sensitive],[data-testid*="address"]')
        page.screenshot(path=str(base.with_suffix(".png")), mask=[page.locator(mask)], timeout=4000)
    except Exception as exc:
        log.warning("Screenshot unavailable (%s)", type(exc).__name__)
    if dump:
        try:
            base.with_suffix(".html").write_text(page.evaluate(SANITIZE, sensitive), encoding="utf-8")
        except Exception as exc:
            log.warning("HTML unavailable (%s)", type(exc).__name__)
    if prefix == "inspect":
        items = page.evaluate("""() => [...document.querySelectorAll(
            'button,a[href],[role=button],[role=link],input[type=submit]'
        )].filter(e => e.getClientRects().length && getComputedStyle(e).visibility === 'visible')
          .map(e => [e.getAttribute('role') || (e.tagName==='A'?'link':'button'),
                     (e.innerText || e.getAttribute('aria-label') || '').trim()])""")
        base.with_suffix(".txt").write_text("\n".join(
            f"{role}\t{'[hidden]' if sensitive else label}" for role, label in items), encoding="utf-8")
    log.info("Diagnostic files under %s", base)
