from .config import HOME
from .logger_util import Stop, log
from .selectors import BLOCKED


def login(page):
    page.goto(HOME, wait_until="domcontentloaded")
    try:
        input("Log in manually in the browser. Press Enter here once finished. ")
    except EOFError as exc:
        raise Stop("Run login from an interactive terminal") from exc
    log.info("Closing the persistent profile. No credentials were read.")


def smoke(page):
    response = page.goto(HOME, wait_until="domcontentloaded")
    title = page.title()
    if (response and response.status in (403, 429)) or BLOCKED.search(
            title + "\n" + page.locator("body").inner_text()):
        print("Possibly blocked by anti-bot or rate limiting.")
    else:
        print(title or "Homepage opened with an empty title.")
