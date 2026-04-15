# VALUE Leads Scraper

## Objetivo
Scraper LinkedIn com interface Streamlit. Captura nome, cargo, 
empresa, localização, URL. Salva em SQLite + exporta Excel VALUE.

## Stack
Python, Playwright, Streamlit, SQLite, openpyxl


## Arquivos
- scraper.py → Playwright, login manual, sessão persistente
- database.py → SQLite, histórico de leads
- app.py → interface Streamlit
- excel_writer.py → exporta .xlsx formatado #1B2A4A

## Regras
- Sem Apollo, sem API keys
- Login LinkedIn feito manualmente no browser
- Delay 4s entre perfis anti-ban
- Excel incremental (não apaga dados existentes)
- Limite 20 URLs por execução