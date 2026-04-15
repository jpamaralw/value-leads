"""
scrape_vagas.py — LinkedIn Jobs scraper para VALUE Leads.

Uso:
    python scrape_vagas.py

Requer sessao LinkedIn salva em browser_profile/ (faca login via app.py primeiro).
Gera leads_vagas.xlsx na pasta do projeto.
"""

import pathlib
import random
import sys
import time
from datetime import datetime
from urllib.parse import quote_plus, urljoin, urlparse

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

# ── Configuracao ────────────────────────────────────────────────────────────
BROWSER_PROFILE = str(pathlib.Path(__file__).parent / "browser_profile")
OUTPUT_FILE = str(pathlib.Path(__file__).parent / "leads_vagas.xlsx")

KEYWORDS = [
    "CFO",
    "Controller Financeiro",
    "Assistente Financeiro",
    "Diretor Financeiro",
    "Gerente Financeiro",
    "Analista Financeiro Senior",
    "Head of Finance",
    "VP Finance",
    "Tesoureiro",
    "Coordenador Financeiro",
]

DEBUG_SELECTORS = True   # True = imprime HTML do 1o card quando campos ficam vazios

# f_TPR = data de publicacao: r604800 = 1 semana, r2592000 = 30 dias, r5184000 = 60 dias
# f_WT = tipo de trabalho: 2 = remoto
# geoId 106057199 = Brasil
BASE_URL = (
    "https://www.linkedin.com/jobs/search/"
    "?keywords={keyword}"
    "&geoId=106057199"
    "&f_TPR=r2592000"
    "&start={start}"
)
# f_WT=2 (remoto) removido — limitava demais vagas financeiras no Brasil

MAX_PER_KEYWORD = 100   # 10 keywords × 100 = ~1000 potencial; dedup vai filtrar para ~500 unicos
PAGE_SIZE = 25          # resultados por pagina no LinkedIn Jobs
DELAY_MIN = 4.0
DELAY_MAX = 7.0

# ── Playwright helpers ───────────────────────────────────────────────────────

def _open():
    """Abre sessao persistente do Chromium."""
    if sys.platform == "win32":
        import asyncio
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


def _close(pw, context):
    try:
        context.close()
    except Exception:
        pass
    try:
        pw.stop()
    except Exception:
        pass


def _delay():
    time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))


def _clean(text: str) -> str:
    return " ".join((text or "").split()).strip()


def _is_logged_in(page) -> bool:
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


# ── Scraping ─────────────────────────────────────────────────────────────────

def _scroll_panel_to_load(page) -> None:
    """Scroll progressivo com mouse wheel no painel de resultados para forcar virtual scroll."""
    try:
        # Clica no primeiro card visivel para garantir foco no painel
        first = page.locator(".job-card-container").first
        if first.count() > 0:
            first.scroll_into_view_if_needed(timeout=3_000)
            box = first.bounding_box()
            if box:
                x = box["x"] + box["width"] / 2
                y = box["y"] + box["height"] / 2
                page.mouse.move(x, y)

        # Wheel scroll progressivo: 8 passos × 600px = ~4800px total
        for _ in range(8):
            page.mouse.wheel(0, 600)
            time.sleep(0.4)

        time.sleep(1.0)
    except Exception:
        pass


def _extract_jobs_from_page(page) -> list[dict]:
    """Extrai todos os cards de vaga visiveis na pagina atual."""
    jobs = []
    try:
        # Seletor principal confirmado via debug
        page.wait_for_selector("[data-occludable-job-id]", timeout=15_000)
    except PlaywrightTimeout:
        try:
            page.wait_for_selector(".job-card-container", timeout=8_000)
        except PlaywrightTimeout:
            return jobs

    _scroll_panel_to_load(page)

    # Usa seletor confirmado pelo debug ([data-occludable-job-id] = 25 elementos vs 7 do antigo)
    cards = page.locator("[data-occludable-job-id]").all()
    if not cards:
        cards = page.locator(".job-card-container").all()

    _debug_printed = False

    for card in cards:
        try:
            # Titulo da vaga
            title = ""
            for sel in [
                ".job-card-list__title",
                ".job-card-container__link strong",
                "a.job-card-list__title",
            ]:
                el = card.locator(sel).first
                if el.count() > 0:
                    title = _clean(el.inner_text(timeout=2_000))
                    if title:
                        break

            # URL da vaga
            job_url = ""
            for sel in [
                "a.job-card-list__title",
                "a.job-card-container__link",
                "a[href*='/jobs/view/']",
            ]:
                el = card.locator(sel).first
                if el.count() > 0:
                    href = el.get_attribute("href", timeout=2_000) or ""
                    if href:
                        if href.startswith("/"):
                            href = urljoin("https://www.linkedin.com", href)
                        # Remove query params desnecessarios, mantem so o ID
                        parsed = urlparse(href)
                        job_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
                        break

            # Empresa
            company = ""
            for sel in [
                ".job-card-container__primary-description",
                ".job-card-list__company-name",
                ".artdeco-entity-lockup__subtitle span",
            ]:
                el = card.locator(sel).first
                if el.count() > 0:
                    company = _clean(el.inner_text(timeout=2_000))
                    if company:
                        break

            # Localizacao
            location = ""
            for sel in [
                ".job-card-container__metadata-item",
                ".job-card-list__metadata",
                ".artdeco-entity-lockup__caption span",
            ]:
                el = card.locator(sel).first
                if el.count() > 0:
                    location = _clean(el.inner_text(timeout=2_000))
                    if location:
                        break

            # URL da empresa
            company_url = ""
            el = card.locator("a[href*='/company/']").first
            if el.count() > 0:
                href = el.get_attribute("href", timeout=2_000) or ""
                if href:
                    if href.startswith("/"):
                        href = urljoin("https://www.linkedin.com", href)
                    parsed = urlparse(href)
                    company_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")

            # Data de publicacao (texto como "Ha 3 dias")
            posted = ""
            for sel in [
                "time",
                ".job-card-list__listdate",
                ".job-card-container__listdate",
            ]:
                el = card.locator(sel).first
                if el.count() > 0:
                    posted = _clean(el.inner_text(timeout=2_000))
                    if not posted:
                        posted = el.get_attribute("datetime", timeout=2_000) or ""
                    if posted:
                        break

            # Diagnostico: imprime HTML do 1o card com campos vazios
            if DEBUG_SELECTORS and not _debug_printed and not (title and company):
                _debug_printed = True
                try:
                    html = card.inner_html(timeout=3_000)
                    print("\n[DEBUG] Campos vazios no 1o card. HTML do card:")
                    print("-" * 60)
                    print(html[:3000])
                    print("-" * 60)
                except Exception:
                    pass

            if title or company:
                jobs.append({
                    "cargo_vaga": title,
                    "empresa": company,
                    "localizacao": location,
                    "url_vaga": job_url,
                    "url_empresa_linkedin": company_url,
                    "publicado": posted,
                })
        except Exception:
            continue

    return jobs


def scrape_keyword(page, keyword: str, max_results: int = MAX_PER_KEYWORD) -> list[dict]:
    """Scrapa todas as paginas de resultados para uma keyword."""
    all_jobs = []
    seen_urls = set()
    start = 0

    print(f"\n  Keyword: '{keyword}'")

    while start < max_results:
        url = BASE_URL.format(
            keyword=quote_plus(keyword),
            start=start,
        )
        print(f"    Pagina {start // PAGE_SIZE + 1} (start={start})...", end=" ", flush=True)

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30_000)
            try:
                page.wait_for_load_state("networkidle", timeout=10_000)
            except PlaywrightTimeout:
                pass

            if not _is_logged_in(page):
                print("SESSAO EXPIRADA — pare e faca login novamente.")
                break

            jobs = _extract_jobs_from_page(page)

            if not jobs:
                print("sem resultados — fim da busca.")
                # Diagnostico: mostra quantos cards cada seletor encontra
                for sel in ["li.jobs-search-results__list-item", ".job-card-container",
                            "div.base-card", "li.result-card", "[data-occludable-job-id]"]:
                    n = page.locator(sel).count()
                    if n:
                        print(f"  [DEBUG] seletor '{sel}' encontrou {n} elementos")
                print(f"  [DEBUG] titulo da pagina: {page.title()}")
                break

            if len(jobs) < PAGE_SIZE:
                # Diagnostico: quantos cards brutos existem na pagina
                for sel in ["li.jobs-search-results__list-item", ".job-card-container",
                            "div.base-card", "[data-occludable-job-id]",
                            "li[class*='jobs-search-results']", "div[class*='job-card']"]:
                    n = page.locator(sel).count()
                    if n:
                        print(f"  [DEBUG] seletor '{sel}': {n} elementos")

            new_jobs = []
            for job in jobs:
                key = job.get("url_vaga") or f"{job['empresa']}|{job['cargo_vaga']}"
                if key and key not in seen_urls:
                    seen_urls.add(key)
                    job["keyword_busca"] = keyword
                    new_jobs.append(job)

            all_jobs.extend(new_jobs)
            print(f"{len(new_jobs)} novas ({len(all_jobs)} total)")

            if len(jobs) < PAGE_SIZE:
                print("    Menos de 25 resultados — fim da busca para esta keyword.")
                break

            start += PAGE_SIZE
            if start < max_results:
                _delay()

        except PlaywrightTimeout:
            print("timeout — pulando pagina.")
            break
        except Exception as e:
            print(f"erro: {e}")
            break

    print(f"  Total para '{keyword}': {len(all_jobs)} vagas")
    return all_jobs


# ── Excel export ─────────────────────────────────────────────────────────────

HEADER_FILL = PatternFill("solid", fgColor="1B2A4A")
HEADER_FONT = Font(color="FFFFFF", bold=True)
COLUMNS = [
    ("Cargo da Vaga", 28),
    ("Empresa", 35),
    ("Localizacao", 30),
    ("Publicado", 18),
    ("Keyword Busca", 22),
    ("URL Vaga", 55),
    ("URL Empresa LinkedIn", 55),
]


def export_to_excel(leads: list[dict], output_path: str):
    """Salva lista de leads em Excel com formatacao VALUE."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Leads Vagas"

    # Cabecalho
    headers = [col[0] for col in COLUMNS]
    ws.append(headers)
    for col_idx, (_, width) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[
            openpyxl.utils.get_column_letter(col_idx)
        ].width = width

    ws.row_dimensions[1].height = 20

    # Dados
    for lead in leads:
        ws.append([
            lead.get("cargo_vaga", ""),
            lead.get("empresa", ""),
            lead.get("localizacao", ""),
            lead.get("publicado", ""),
            lead.get("keyword_busca", ""),
            lead.get("url_vaga", ""),
            lead.get("url_empresa_linkedin", ""),
        ])

    # Freeze header
    ws.freeze_panes = "A2"

    wb.save(output_path)
    print(f"\nExcel salvo: {output_path} ({len(leads)} leads)")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    if not pathlib.Path(BROWSER_PROFILE).exists():
        print("ERRO: browser_profile/ nao encontrado.")
        print("Abra o app (streamlit run app.py) e faca login na aba Login primeiro.")
        sys.exit(1)

    print("=" * 60)
    print("VALUE Leads — LinkedIn Jobs Scraper")
    print(f"Keywords: {', '.join(KEYWORDS)}")
    print(f"Limite por keyword: {MAX_PER_KEYWORD} vagas")
    print(f"Saida: {OUTPUT_FILE}")
    print("=" * 60)

    pw, context, page = _open()
    all_leads = []

    try:
        # Verifica sessao
        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=30_000)
        try:
            page.wait_for_load_state("networkidle", timeout=10_000)
        except PlaywrightTimeout:
            pass

        if not _is_logged_in(page):
            print("ERRO: Sessao LinkedIn invalida. Faca login via app.py primeiro.")
            return

        print("\nSessao OK. Iniciando scraping...\n")

        for keyword in KEYWORDS:
            leads = scrape_keyword(page, keyword)
            all_leads.extend(leads)
            if keyword != KEYWORDS[-1]:
                print(f"\n  Aguardando antes da proxima keyword...")
                time.sleep(random.uniform(8, 14))

    finally:
        _close(pw, context)

    if not all_leads:
        print("\nNenhum lead coletado. Verifique a sessao e tente novamente.")
        return

    # Remove duplicatas globais por URL de vaga
    seen = set()
    unique_leads = []
    for lead in all_leads:
        key = lead.get("url_vaga") or f"{lead['empresa']}|{lead['cargo_vaga']}"
        if key not in seen:
            seen.add(key)
            unique_leads.append(lead)

    print(f"\nTotal de leads unicos: {len(unique_leads)}")

    export_to_excel(unique_leads, OUTPUT_FILE)

    print("\nPronto! Abra leads_vagas.xlsx para ver os resultados.")
    print("=" * 60)


if __name__ == "__main__":
    main()
