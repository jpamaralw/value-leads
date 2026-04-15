"""
enrich_cnpj.py — Enriquece leads_vagas.xlsx com CNPJ das empresas.

Estrategia: busca "CNPJ <empresa>" no Google via Playwright (sessao persistente).
Adiciona coluna CNPJ ao Excel existente.

Uso:
    python enrich_cnpj.py
"""

import pathlib
import random
import re
import sys
import time

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

INPUT_FILE  = str(pathlib.Path(__file__).parent / "leads_vagas.xlsx")
OUTPUT_FILE = str(pathlib.Path(__file__).parent / "leads_vagas_cnpj.xlsx")
BROWSER_PROFILE = str(pathlib.Path(__file__).parent / "browser_profile")

DELAY_MIN = 3.0
DELAY_MAX = 6.0

HEADER_FILL = PatternFill("solid", fgColor="1B2A4A")
HEADER_FONT = Font(color="FFFFFF", bold=True)

CNPJ_RE = re.compile(r"\d{2}[\.\s]?\d{3}[\.\s]?\d{3}[\/\s]?\d{4}[-\s]?\d{2}")


def _fmt_cnpj(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 14:
        return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"
    return digits


def _clean(text: str) -> str:
    return " ".join((text or "").split()).strip()


def _open_browser():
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


def _close_browser(pw, context):
    try: context.close()
    except Exception: pass
    try: pw.stop()
    except Exception: pass


def search_cnpj_google(page, company_name: str) -> str:
    """Busca CNPJ da empresa no Google. Retorna CNPJ formatado ou ''."""
    query = f'CNPJ "{company_name}"'
    url = f"https://www.google.com.br/search?q={query.replace(' ', '+')}&hl=pt-BR"

    try:
        page.goto(url, wait_until="domcontentloaded", timeout=20_000)
        try:
            page.wait_for_load_state("networkidle", timeout=8_000)
        except PlaywrightTimeout:
            pass

        # Aceita cookies do Google se aparecer
        for btn_text in ["Aceitar tudo", "Accept all", "I agree"]:
            try:
                btn = page.get_by_text(btn_text, exact=False).first
                if btn.is_visible(timeout=1_500):
                    btn.click()
                    time.sleep(1)
                    break
            except Exception:
                pass

        text = page.inner_text("body", timeout=5_000)
        matches = CNPJ_RE.findall(text)

        # Filtra CNPJs validos (14 digitos)
        for m in matches:
            digits = re.sub(r"\D", "", m)
            if len(digits) == 14:
                return _fmt_cnpj(m)

    except Exception as e:
        print(f"    erro: {e}")

    return ""


def load_leads(path: str) -> tuple[list, list]:
    wb = openpyxl.load_workbook(path)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    headers = list(rows[0])
    data = [list(r) for r in rows[1:]]
    return headers, data


def save_excel(headers: list, data: list, path: str):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Leads CNPJ"

    col_widths = {
        "Cargo da Vaga": 28, "Empresa": 35, "Localizacao": 30,
        "Publicado": 18, "Keyword Busca": 22,
        "URL Vaga": 55, "URL Empresa LinkedIn": 55,
        "CNPJ": 22,
    }

    ws.append(headers)
    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        width = col_widths.get(str(h), 20)
        ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = width

    ws.row_dimensions[1].height = 20
    ws.freeze_panes = "A2"

    for row in data:
        ws.append(row)

    wb.save(path)


def main():
    print("=" * 60)
    print("VALUE Leads — Enriquecimento CNPJ via Google")
    print(f"Entrada: {INPUT_FILE}")
    print(f"Saida:   {OUTPUT_FILE}")
    print("=" * 60)

    headers, data = load_leads(INPUT_FILE)

    try:
        emp_col = headers.index("Empresa")
    except ValueError:
        print("ERRO: coluna 'Empresa' nao encontrada.")
        return

    if "CNPJ" not in headers:
        headers.append("CNPJ")
        for row in data:
            row.append("")

    cnpj_col = headers.index("CNPJ")

    # Cache empresa -> cnpj para nao repetir buscas
    cache: dict[str, str] = {}

    # Pre-popula cache com o que ja temos preenchido
    for row in data:
        emp = str(row[emp_col] or "").strip()
        cnpj = str(row[cnpj_col] or "").strip()
        if emp and cnpj:
            cache[emp] = cnpj

    # Empresas unicas que faltam buscar
    pendentes = []
    seen = set()
    for row in data:
        emp = str(row[emp_col] or "").strip()
        if emp and emp not in cache and emp not in seen:
            pendentes.append(emp)
            seen.add(emp)

    total_unicas = len(pendentes)
    print(f"\nEmpresas unicas para buscar: {total_unicas}")
    print("Abrindo browser...\n")

    pw, context, page = _open_browser()
    encontrados = sum(1 for v in cache.values() if v)

    try:
        for i, empresa in enumerate(pendentes):
            print(f"  [{i+1}/{total_unicas}] {empresa[:50]:<50}", end=" → ", flush=True)
            cnpj = search_cnpj_google(page, empresa)
            cache[empresa] = cnpj

            if cnpj:
                print(cnpj)
                encontrados += 1
            else:
                print("nao encontrado")

            # Salva progresso a cada 25 empresas
            if (i + 1) % 25 == 0:
                for row in data:
                    emp = str(row[emp_col] or "").strip()
                    if emp in cache:
                        row[cnpj_col] = cache[emp]
                save_excel(headers, data, OUTPUT_FILE)
                print(f"  >> Progresso salvo ({i+1}/{total_unicas})")

            time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

    finally:
        _close_browser(pw, context)

    # Aplica cache em todas as linhas
    for row in data:
        emp = str(row[emp_col] or "").strip()
        if emp in cache:
            row[cnpj_col] = cache[emp]

    save_excel(headers, data, OUTPUT_FILE)

    total = len(data)
    print("\n" + "=" * 60)
    print(f"CNPJ encontrados: {encontrados} empresas unicas")
    print(f"Leads totais com CNPJ: {sum(1 for r in data if r[cnpj_col])}/{total}")
    print(f"Arquivo salvo: {OUTPUT_FILE}")
    print("=" * 60)


if __name__ == "__main__":
    main()
