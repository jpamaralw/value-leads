"""LinkedIn session management — Playwright sync_api only."""
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
import asyncio
import pathlib
import random
import sys
import time

BROWSER_PROFILE = str(pathlib.Path(__file__).parent / "browser_profile")


def open_session():
    """Open a persistent Chromium session. Returns (playwright, context, page)."""
    # Streamlit sets SelectorEventLoopPolicy on Windows, which breaks Playwright's
    # subprocess creation. Force ProactorEventLoop here before Playwright starts.
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    pw = sync_playwright().start()
    context = pw.chromium.launch_persistent_context(
        user_data_dir=BROWSER_PROFILE,
        headless=False,
        args=["--disable-blink-features=AutomationControlled"],
    )
    context.add_init_script(
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    )
    page = context.pages[0] if context.pages else context.new_page()
    return pw, context, page


def close_session(pw, context):
    """Close browser context and stop Playwright."""
    try:
        context.close()
    except Exception:
        pass
    try:
        pw.stop()
    except Exception:
        pass


def login_linkedin(page):
    """Navigate to LinkedIn login. Blocks until user lands on /feed/ (manual login).

    Raises RuntimeError if login takes longer than 2 minutes.
    """
    page.goto("https://www.linkedin.com/login", timeout=30_000)
    try:
        page.wait_for_url("**/feed/**", timeout=120_000)
    except PlaywrightTimeout:
        raise RuntimeError(
            "Login demorou mais de 2 minutos — tente novamente."
        )


def is_logged_in(page) -> bool:
    """Check if session is still valid by inspecting the current URL (no navigation)."""
    try:
        url = page.url
        return (
            "linkedin.com" in url
            and "/authwall" not in url
            and "/login" not in url
            and "/checkpoint" not in url
        )
    except Exception:
        return False


def check_authwall(page):
    """Raise clear error if LinkedIn redirected to authwall (session expired)."""
    if "/authwall" in page.url:
        raise RuntimeError(
            "Sessao LinkedIn expirada — faca login novamente na aba Login."
        )


def anti_ban_delay():
    """Jittered delay between requests — never fixed."""
    time.sleep(random.uniform(3.5, 6.5))
