"""
setup_whatsapp.py — Abre WhatsApp Web para voce escanear o QR Code.

Execute ANTES de dormir. A sessao fica salva em whatsapp_profile/
e sera reutilizada pelo pipeline.py automaticamente.

Uso:
    python setup_whatsapp.py
"""

import asyncio
import pathlib
import sys

from playwright.sync_api import sync_playwright

WHATSAPP_PROFILE = str(pathlib.Path(__file__).parent / "whatsapp_profile")


def main():
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    print("=" * 60)
    print("VALUE Leads — Setup WhatsApp Web")
    print("=" * 60)
    print()
    print("Abrindo WhatsApp Web...")
    print(">> Escaneie o QR Code com seu celular.")
    print(">> Aguarde o WhatsApp carregar completamente.")
    print(">> Nao feche o navegador — ele vai fechar sozinho depois.")
    print()

    pw = sync_playwright().start()
    context = pw.chromium.launch_persistent_context(
        user_data_dir=WHATSAPP_PROFILE,
        headless=False,
        args=["--disable-blink-features=AutomationControlled"],
        viewport={"width": 1280, "height": 800},
    )
    page = context.pages[0] if context.pages else context.new_page()
    page.goto("https://web.whatsapp.com", wait_until="domcontentloaded", timeout=30_000)

    print("Aguardando voce escanear o QR e o WhatsApp carregar (max 3 minutos)...")
    try:
        # Espera o painel de chats aparecer = login concluido
        page.wait_for_selector('[data-testid="chat-list"]', timeout=180_000)
        print()
        print("✅ WhatsApp Web logado com sucesso! Sessao salva.")
        print("   Pode fechar esta janela ou ela vai fechar em 5 segundos.")
        page.wait_for_timeout(5_000)
    except Exception:
        print("⚠️  Tempo esgotado ou erro. Tente novamente.")
    finally:
        try:
            context.close()
        except Exception:
            pass
        try:
            pw.stop()
        except Exception:
            pass

    print()
    print("Agora execute: python pipeline.py")
    print("=" * 60)


if __name__ == "__main__":
    main()
