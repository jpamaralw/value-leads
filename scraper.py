"""LinkedIn session management and profile scraping via Playwright sync_api."""
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
import asyncio
import json
import pathlib
import random
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote_plus, urljoin, urlparse, urlunparse
from urllib.request import Request, urlopen

BROWSER_PROFILE = str(pathlib.Path(__file__).parent / "browser_profile")
MAX_DECISORES_BATCH = 20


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


def restore_session():
    """Open the persistent browser profile and reuse an existing LinkedIn session if present."""
    pw, context, page = open_session()
    try:
        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=30_000)
        try:
            page.wait_for_load_state("networkidle", timeout=10_000)
        except PlaywrightTimeout:
            pass
        return pw, context, page
    except Exception:
        close_session(pw, context)
        raise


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
        if page.is_closed():
            return False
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


def normalize_linkedin_profile_url(raw_url: str) -> str:
    """Validate and normalize a LinkedIn profile URL."""
    raw_url = (raw_url or "").strip()
    if not raw_url:
        raise ValueError("URL vazia.")

    if "://" not in raw_url:
        raw_url = f"https://{raw_url}"

    parsed = urlparse(raw_url)
    host = parsed.netloc.lower()
    if host.startswith("br."):
        host = host[3:]
    if host not in {"linkedin.com", "www.linkedin.com"}:
        raise ValueError("URL invalida: use um perfil do LinkedIn.")

    path = parsed.path.rstrip("/")
    if not path.startswith(("/in/", "/pub/")):
        raise ValueError("URL invalida: esperado perfil do LinkedIn (/in/ ou /pub/).")

    return urlunparse(("https", "www.linkedin.com", f"{path}/", "", "", ""))


def _clean_text(value: str) -> str:
    return " ".join((value or "").split())


def _first_text(page, selectors: list[str]) -> str:
    for selector in selectors:
        locator = page.locator(selector).first
        try:
            if locator.count() == 0:
                continue
            text = _clean_text(locator.inner_text(timeout=2_000))
            if text:
                return text
        except Exception:
            continue
    return ""


def _first_attr(page, selectors: list[str], attr_name: str) -> str:
    for selector in selectors:
        locator = page.locator(selector).first
        try:
            if locator.count() == 0:
                continue
            value = locator.get_attribute(attr_name, timeout=2_000)
            if value:
                return value.strip()
        except Exception:
            continue
    return ""


def _extract_cnpj_from_text(*values: str) -> str:
    pattern = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
    for value in values:
        match = pattern.search(value or "")
        if match:
            return match.group(0)
    return ""


def _lookup_cnpj_by_company_name(company_name: str) -> str:
    """Best-effort lookup using a public autocomplete endpoint when available."""
    company_name = _clean_text(company_name)
    if len(company_name) < 3:
        return ""

    endpoints = [
        "https://open.cnpja.com/office?company={query}",
    ]

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json",
    }

    for endpoint in endpoints:
        request = Request(
            endpoint.format(query=quote_plus(company_name)),
            headers=headers,
        )
        try:
            with urlopen(request, timeout=8) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, ValueError):
            continue

        items = payload if isinstance(payload, list) else payload.get("items", [])
        for item in items:
            candidate = (
                item.get("taxId")
                or item.get("cnpj")
                or item.get("company", {}).get("taxId")
            )
            if candidate:
                return str(candidate).strip()

    return ""


def scrape_decisor_profile(page, profile_url: str, fonte: str = "perfil_direto") -> dict:
    """Scrape a single LinkedIn profile URL into the database lead shape."""
    profile_url = normalize_linkedin_profile_url(profile_url)

    page.goto(profile_url, wait_until="domcontentloaded", timeout=30_000)
    try:
        page.wait_for_load_state("networkidle", timeout=10_000)
    except PlaywrightTimeout:
        pass

    check_authwall(page)
    if not is_logged_in(page):
        raise RuntimeError(
            "Sessao LinkedIn expirada — faca login novamente na aba Login."
        )

    name = _first_text(page, [
        "h1",
        ".pv-text-details__left-panel h1",
        ".top-card-layout__title",
    ])
    cargo = _first_text(page, [
        ".pv-text-details__left-panel .text-body-medium",
        ".text-body-medium.break-words",
        ".top-card-layout__headline",
    ])
    localizacao = _first_text(page, [
        ".pv-text-details__left-panel .text-body-small",
        ".text-body-small.inline.t-black--light.break-words",
        ".top-card__subline-item",
    ])
    empresa = _first_text(page, [
        'a[href*="/company/"] span[aria-hidden="true"]',
        'a[href*="/company/"]',
    ])
    url_empresa = _first_attr(page, ['a[href*="/company/"]'], "href")

    if url_empresa and url_empresa.startswith("/"):
        url_empresa = urljoin("https://www.linkedin.com", url_empresa)

    title = _first_attr(page, ['meta[property="og:title"]', "title"], "content")
    if not title:
        title = _clean_text(page.title())

    if not name and title:
        name = title.split("|")[0].strip(" -")

    if not empresa and url_empresa:
        slug = urlparse(url_empresa).path.rstrip("/").split("/")[-1]
        empresa = slug.replace("-", " ").strip()

    main_text = _first_text(page, ["main"])
    cnpj = _extract_cnpj_from_text(main_text, empresa)
    if not cnpj:
        cnpj = _lookup_cnpj_by_company_name(empresa)

    lead = {
        "nome": name,
        "cargo": cargo,
        "empresa": empresa,
        "localizacao": localizacao,
        "url_perfil": profile_url,
        "url_empresa": url_empresa,
        "cnpj": cnpj,
        "fonte": fonte,
    }

    if not any([lead["nome"], lead["cargo"], lead["empresa"]]):
        raise RuntimeError(
            "Nao foi possivel extrair dados do perfil. Verifique a URL ou a sessao."
        )

    return lead
