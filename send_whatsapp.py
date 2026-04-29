"""
send_whatsapp.py — Envia leads_financeiro_cnpj.xlsx para o WhatsApp.

Uso:
    python send_whatsapp.py
"""

import asyncio
import pathlib
import sys
import time

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

WHATSAPP_NUMBER  = "5561981486898"
WHATSAPP_PROFILE = str(pathlib.Path(__file__).parent / "whatsapp_profile")
FILE_TO_SEND     = pathlib.Path(__file__).parent / "leads_financeiro_cnpj.xlsx"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def send():
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    if not FILE_TO_SEND.exists():
        log(f"❌ Arquivo nao encontrado: {FILE_TO_SEND}")
        return False

    log(f"Enviando: {FILE_TO_SEND.name} ({FILE_TO_SEND.stat().st_size // 1024} KB)")

    pw = sync_playwright().start()
    context = pw.chromium.launch_persistent_context(
        user_data_dir=WHATSAPP_PROFILE,
        headless=False,
        args=["--disable-blink-features=AutomationControlled"],
        viewport={"width": 1280, "height": 800},
    )
    page = context.pages[0] if context.pages else context.new_page()

    try:
        # Abre direto no chat
        url = f"https://web.whatsapp.com/send?phone={WHATSAPP_NUMBER}"
        log("Abrindo WhatsApp Web...")
        page.goto(url, wait_until="domcontentloaded", timeout=30_000)

        # Aguarda chat carregar
        log("Aguardando chat abrir...")
        page.wait_for_selector('[data-testid="conversation-compose-box-input"]', timeout=60_000)
        log("Chat pronto!")
        time.sleep(2)

        # Localiza o input de arquivo oculto e faz upload direto (mais confiavel)
        log("Anexando arquivo...")
        
        # Tenta abrir o menu de anexo para expor o input
        attach_selectors = [
            '[data-testid="attach-btn"]',
            '[data-testid="clip"]',
            'span[data-icon="attach"]',
            '[title="Attach"]',
            '[title="Anexar"]',
        ]
        
        opened = False
        for sel in attach_selectors:
            try:
                btn = page.locator(sel).first
                if btn.count() > 0 and btn.is_visible(timeout=2_000):
                    btn.click()
                    time.sleep(1.5)
                    opened = True
                    log(f"Menu de anexo aberto (selector: {sel})")
                    break
            except Exception:
                continue

        if not opened:
            log("⚠️  Botao de anexo nao encontrado — tentando via input direto...")

        # Tenta clicar em Documento no menu
        doc_selectors = [
            '[data-testid="mi-attach-document"]',
            'li[data-testid="mi-attach-document"]',
            'span[data-icon="doc"]',
        ]
        
        doc_clicked = False
        for sel in doc_selectors:
            try:
                el = page.locator(sel).first
                if el.count() > 0 and el.is_visible(timeout=3_000):
                    el.click()
                    time.sleep(1)
                    doc_clicked = True
                    break
            except Exception:
                continue

        # Lida com o file chooser (aberto pelo clique em Documento OU input hidden)
        if doc_clicked:
            log("Selecionando arquivo no file chooser...")
            try:
                with page.expect_file_chooser(timeout=8_000) as fc_info:
                    # Se o file chooser nao abriu ainda, clica novamente
                    try:
                        page.locator('[data-testid="mi-attach-document"]').first.click()
                    except Exception:
                        pass
                fc_info.value.set_files(str(FILE_TO_SEND))
            except PlaywrightTimeout:
                # File chooser ja pode estar aberto, tenta setar direto
                log("Tentando upload direto no input...")
                page.locator('input[type="file"]').first.set_input_files(str(FILE_TO_SEND))
        else:
            # Fallback: injeta o arquivo direto no input hidden
            log("Tentando upload direto no input oculto...")
            inputs = page.locator('input[type="file"]').all()
            uploaded = False
            for inp in inputs:
                try:
                    inp.set_input_files(str(FILE_TO_SEND))
                    uploaded = True
                    break
                except Exception:
                    continue
            if not uploaded:
                raise RuntimeError("Nao foi possivel anexar o arquivo.")

        log("Arquivo selecionado! Aguardando preview carregar...")
        time.sleep(4)

        # Clica em Enviar
        send_selectors = [
            '[data-testid="send-btn"]',
            'span[data-icon="send"]',
            '[aria-label="Enviar"]',
            '[aria-label="Send"]',
        ]
        
        sent = False
        for sel in send_selectors:
            try:
                btn = page.locator(sel).first
                if btn.count() > 0 and btn.is_visible(timeout=3_000):
                    btn.click()
                    sent = True
                    log("✅ Arquivo enviado!")
                    break
            except Exception:
                continue

        if not sent:
            # Tenta Enter como fallback
            page.keyboard.press("Enter")
            log("✅ Arquivo enviado via Enter!")

        time.sleep(5)  # aguarda entrega
        return True

    except Exception as e:
        log(f"❌ Erro: {e}")
        return False
    finally:
        try:
            context.close()
        except Exception:
            pass
        try:
            pw.stop()
        except Exception:
            pass


def main():
    print("=" * 60)
    print("  VALUE Leads — Envio WhatsApp")
    print(f"  Destino: +{WHATSAPP_NUMBER}")
    print(f"  Arquivo: {FILE_TO_SEND.name}")
    print("=" * 60)
    print()

    ok = send()

    if ok:
        print()
        print("=" * 60)
        print("  Planilha enviada! ✅")
        print("=" * 60)
    else:
        print()
        print("Dica: Se a sessao expirou, rode primeiro:")
        print("  python setup_whatsapp.py")
        print("Depois rode novamente:")
        print("  python send_whatsapp.py")


if __name__ == "__main__":
    main()
