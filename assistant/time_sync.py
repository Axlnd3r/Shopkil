import statistics
import time
from email.utils import parsedate_to_datetime
from urllib.request import Request, urlopen

from .config import HOME
from .logger_util import Stop, log


def head():
    start = time.time()
    tick = time.monotonic()
    with urlopen(Request(HOME, method="HEAD"), timeout=6) as response:
        elapsed = time.monotonic() - tick
        return elapsed * 1000, response.headers.get("Date"), start + elapsed / 2


def latency(report):
    samples = []
    for i in range(5):
        if i:
            time.sleep(1)
        try:
            samples.append(round(head()[0], 2))
        except OSError as exc:
            log.warning("HEAD %d failed (%s)", i + 1, type(exc).__name__)
    if not samples:
        raise Stop("No successful HEAD samples")
    report.data["rtt_ms"] = samples
    log.info("RTT min %.2f ms, average %.2f ms (%d/5)", min(samples),
             statistics.mean(samples), len(samples))


def ntp_offset():
    try:
        import ntplib
    except ImportError:
        return None
    try:
        return ntplib.NTPClient().request("pool.ntp.org", version=3, timeout=3).offset
    except (OSError, ntplib.NTPException):
        return None


def sync(report):
    offset = ntp_offset()
    source = "NTP"
    if offset is None:
        try:
            ms, date, midpoint = head()
            if not date:
                raise ValueError("missing Date")
            offset = parsedate_to_datetime(date).timestamp() - midpoint
            report.data["rtt_ms"] = [round(ms, 2)]
            source = "HTTP Date (whole-second precision)"
        except (OSError, ValueError, TypeError, OverflowError) as exc:
            raise Stop("Time sync failed. Check NTP or HTTPS connectivity before scheduling.") from exc
    log.info("Clock offset %+.3f s via %s", offset, source)
    report.offset = offset
    return offset


class Schedule:
    """Anchor the corrected wall time to a monotonic deadline."""
    def __init__(self, cfg, report):
        target = cfg.target()
        report.data["target_time"] = target.isoformat()
        offset = sync(report)
        self.deadline = time.monotonic() + target.timestamp() - (time.time() + offset)
        if self.remaining() <= 0:
            raise Stop("Sale time already passed. Set a future FLASH_SALE_TIME.")

    def remaining(self):
        return self.deadline - time.monotonic()

    def wait_until(self, before=0, tick=None, interval=1.0):
        last = None
        while self.remaining() > before:
            left = self.remaining()
            bucket = int(left) if left <= 60 else int(left / 60)
            if bucket != last:
                log.info("T-%.2f s", left)
                last = bucket
            if tick:
                tick()
            delay = min(interval, self.remaining() - before)
            if delay > 0:
                time.sleep(delay)
