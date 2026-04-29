"""
pipeline.py — Pipeline completo VALUE Leads.

1. Aguarda o scrape_vagas.py terminar (detecta quando leads_financeiro.xlsx aparecer)
2. Roda enrich_cnpj.py automaticamente
3. Envia leads_financeiro_cnpj.xlsx para o WhatsApp
4. Desliga o PC

Uso (rode DEPOIS do setup_whatsapp.py):
    python pipeline.py
"""

import asyncio
import os
import pathlib
import subprocess
import sys
import time

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

# ── Configuracao ─────────────────────────────────────────────────────────────
WHATSAPP_NUMBER  = "5561981486898"           # numero com codigo do pais (55 = Brasil)
WHATSAPP_PROFILE = str(pathlib.Path(__file__).parent / "whatsapp_profile")

SCRAPER_OUTPUT   = pathlib.Path(__file__).parent / "leads_financeiro.xlsx"
ENRICH_OUTPUT    = pathlib.Path(__file__).parent / "leads_financeiro_cnpj.xlsx"
ENRICH_SCRIPT    = str(pathlib.Path(__file__).parent / "enrich_cnpj.py")

POLL_INTERVAL    = 30   # segundos entre verificacoes


# ── Helpers ───────────────────────────────────────────────────────────────────
def log(msg: str):
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def wait_for_file(path: pathlib.Path, label: str):
    """Aguarda um arquivo aparecer/crescer no disco — detecta fim do processo."""
    log(f"Aguardando {label} terminar...")
    last_size = -1
    stable_count = 0

    while True:
        if path.exists():
            size = path.stat().st_size
            if size > 0 and size == last_size:
                stable_count += 1
                if stable_count >= 3:   # 3 leituras estaveis = arquivo finalizado
                    log(f"✅ {label} concluido! ({path.name}, {size // 1024} KB)")
                    return
            else:
                stable_count = 0
            last_size = size
        else:
            log(f"   Ainda aguardando... ({path.name} nao encontrado)")

        time.sleep(POLL_INTERVAL)


def run_enrich():
    """Executa enrich_cnpj.py e aguarda conclusao."""
    log("Iniciando higienizacao CNPJ...")
    result = subprocess.run(
        [sys.executable, ENRICH_SCRIPT],
        cwd=str(pathlib.Path(__file__).parent),
    )
    if result.returncode != 0:
        log("⚠️  enrich_cnpj.py terminou com erro. Verifique o Excel gerado.")
    else:
        log("✅ Higienizacao CNPJ concluida!")


def send_whatsapp_file(file_path: pathlib.Path):
    """Abre WhatsApp Web e envia o arquivo para o numero configurado."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    log(f"Abrindo WhatsApp Web para enviar {file_path.name}...")

    pw = sync_playwright().start()
    context = pw.chromium.launch_persistent_context(
        user_data_dir=WHATSAPP_PROFILE,
        headless=False,
        args=["--disable-blink-features=AutomationControlled"],
        viewport={"width": 1280, "height": 800},
    )
    page = context.pages[0] if context.pages else context.new_page()

    try:
        # Abre direto no chat do numero
        url = f"https://web.whatsapp.com/send?phone={WHATSAPP_NUMBER}&text=Segue+planilha+de+leads+financeiros+com+CNPJ+enriquecido+%F0%9F%93%8A"
        page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        log("Aguardando WhatsApp Web carregar...")

        # Espera o campo de mensagem aparecer (sessao ativa)
        page.wait_for_selector('[data-testid="conversation-compose-box-input"]', timeout=60_000)
        log("Chat aberto!")
        time.sleep(2)

        # Clica no botao de anexo
        page.click('[data-testid="clip"]')
        time.sleep(1)

        # Clica em "Documento"
        try:
            page.click('[data-testid="mi-attach-document"]', timeout=5_000)
        except PlaywrightTimeout:
            # Fallback: tenta pelo texto
            page.get_by_text("Documento", exact=False).first.click()
        time.sleep(1)

        # Seleciona o arquivo
        with page.expect_file_chooser() as fc_info:
            page.click('[data-testid="mi-attach-document"]')
        file_chooser = fc_info.value
        file_chooser.set_files(str(file_path))
        log(f"Arquivo selecionado: {file_path.name}")
        time.sleep(3)

        # Clica em Enviar
        page.click('[data-testid="send-btn"]')
        log("Mensagem enviada!")
        time.sleep(5)   # aguarda entrega

    except PlaywrightTimeout:
        log("⚠️  Timeout ao abrir WhatsApp. Sessao expirada? Rode setup_whatsapp.py novamente.")
        raise
    except Exception as e:
        log(f"⚠️  Erro ao enviar WhatsApp: {e}")
        raise
    finally:
        try:
            context.close()
        except Exception:
            pass
        try:
            pw.stop()
        except Exception:
            pass


def shutdown_pc():
    """Agenda desligamento do PC em 60 segundos (da tempo de cancelar se necessario)."""
    log("PC vai desligar em 60 segundos... (para cancelar: shutdown /a)")
    os.system("shutdown /s /t 60")


# ── Main ─────────────────────────────────────────────────────────────────────
def main():
    print()
    print("=" * 60)
    print("  VALUE Leads — Pipeline Automatico")
    print(f"  WhatsApp destino: +{WHATSAPP_NUMBER}")
    print("=" * 60)
    print()

    # 1. Aguarda scraper terminar
    if SCRAPER_OUTPUT.exists():
        log(f"leads_financeiro.xlsx ja existe — pulando espera do scraper.")
    else:
        wait_for_file(SCRAPER_OUTPUT, "scrape_vagas.py")

    # 2. Roda higienizacao CNPJ
    if ENRICH_OUTPUT.exists():
        log(f"leads_financeiro_cnpj.xlsx ja existe — pulando enrich.")
    else:
        run_enrich()
        wait_for_file(ENRICH_OUTPUT, "enrich_cnpj.py")

    # 3. Envia pelo WhatsApp
    if not ENRICH_OUTPUT.exists():
        log("❌ Arquivo final nao encontrado. Nao foi possivel enviar.")
        return

    try:
        send_whatsapp_file(ENRICH_OUTPUT)
        log("✅ Planilha enviada no WhatsApp com sucesso!")
    except Exception:
        log("❌ Falha ao enviar WhatsApp. PC NAO sera desligado.")
        log("   Verifique manualmente e rode: shutdown /s /t 0")
        return

    # 4. Desliga o PC
    shutdown_pc()
    print()
    print("=" * 60)
    print("  Tudo pronto! Boa noite! 🌙")
    print("=" * 60)


if __name__ == "__main__":
    main()
