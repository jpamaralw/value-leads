# VALUE Leads Scraper

## What This Is

Ferramenta de prospecção para a VALUE Gestão Empresarial. Busca leads no LinkedIn em duas etapas: primeiro varre vagas abertas de CFO, Controller e Assistente Financeiro (sinalizando empresas que precisam de gestão financeira), depois identifica os decisores (CEOs, sócios, diretores) nessas empresas. Exporta tudo em Excel formatado VALUE com campo CNPJ para enriquecimento posterior via Assertiva.

## Core Value

Entregar 400+ leads qualificados de empresas brasileiras com vaga financeira aberta — com CNPJ — prontos para enriquecimento e outreach da VALUE.

## Requirements

### Validated

(Nenhum ainda — entregar para validar)

### Active

- [ ] Login manual no LinkedIn via Playwright (sessão persistente entre execuções)
- [ ] Busca de vagas: scrape de resultados de pesquisa LinkedIn Jobs por cargo (CFO, Controller, Assistente Financeiro) + filtros Brasil + remoto
- [ ] Busca de decisores: scrape de perfis LinkedIn de CEOs, sócios, diretores financeiros das empresas identificadas
- [ ] Captura dos campos: nome, cargo, empresa, localização, URL perfil, URL empresa LinkedIn, CNPJ (vazio para Assertiva)
- [ ] Delay anti-ban de 4s entre requisições
- [ ] Limite de 20 URLs por execução (expansível via múltiplas sessões)
- [ ] Banco SQLite com histórico de leads (sem duplicatas por URL)
- [ ] Export Excel incremental com formatação VALUE (#1B2A4A) — não apaga dados existentes
- [ ] Interface Streamlit: login, busca por vagas, busca por decisores, histórico, exportação

### Out of Scope

- Apollo, Hunter.io ou qualquer API paga de enriquecimento — usa Assertiva própria
- Enriquecimento CNPJ (feito pelo robô Assertiva externo)
- Disparo de mensagens LinkedIn / InMail — só captura, não envia
- CRM integration — fase futura
- Headless scraping sem login manual — risco alto de ban
- Scraping de mais de 20 URLs por execução em lote único — anti-ban

## Context

- **Empresa**: VALUE Gestão Empresarial — CFO as a Service, educação financeira, M&A
- **Site**: https://v0value.vercel.app/
- **Público-alvo dos leads**: empresas médias brasileiras que abriram vaga de liderança financeira = potencial cliente da VALUE
- **Fluxo de enriquecimento**: este scraper gera leads brutos → robô Assertiva busca CNPJ → equipe VALUE faz outreach
- **Volume**: 400 leads na primeira entrega, depois 50–200/semana
- **Stack instalada**: Python 3.13, Playwright 1.58, Streamlit 1.56, pandas, openpyxl — venv em `venv/`
- **Chromium instalado**: `C:\Users\Usuario\AppData\Local\ms-playwright\chromium-1208`

## Constraints

- **Anti-ban**: Delay mínimo 4s entre perfis; login manual obrigatório; sem automação de login
- **LinkedIn TOS**: Scraping para uso interno de prospecção; volume controlado (20 URLs/run)
- **Windows**: Caminhos e ativação de venv seguem convenção Windows
- **CNPJ**: Campo obrigatório no schema mas preenchido externamente — nunca remover da estrutura
- **Excel incremental**: Nunca truncar arquivo existente; sempre append

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Playwright com persistent context | Login manual + sessão persistente elimina necessidade de re-login | — Pending |
| SQLite como storage | Sem infra adicional, suficiente para volume de prospecção | — Pending |
| Dois modos de busca (vagas + decisores) | Vagas identificam empresas qualificadas; decisores habilitam outreach direto | — Pending |
| Campo CNPJ vazio no scraper | Enriquecimento feito por Assertiva externa — não duplicar esforço | — Pending |
| Streamlit como UI | Rápido de construir, sem frontend separado, uso interno | — Pending |

## Evolution

Este documento evolui a cada fase do projeto.

**Após cada fase:**
1. Requisitos invalidados? → Mover para Out of Scope com motivo
2. Requisitos validados? → Mover para Validated com referência de fase
3. Novos requisitos? → Adicionar em Active
4. Decisões a registrar? → Adicionar em Key Decisions

---
*Last updated: 2026-04-07 após inicialização*
