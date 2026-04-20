# Roadmap: VALUE Leads Scraper

## Overview

Four phases deliver a working LinkedIn lead scraper from a blank project to a fully operational tool. Phase 1 lays the security and data foundation — gitignore, database schema, anti-ban guards, and a working browser session. Phase 2 builds the simpler of the two scrapers (profile/decisores) and wires it end-to-end into the Streamlit UI. Phase 3 completes the export pipeline with incremental Excel writes and VALUE formatting. Phase 4 adds the more complex jobs scraper and the Stage 1 Vagas UI, delivering the full prospecting pipeline.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Foundation & Session** - Gitignore, DB schema, anti-ban setup, and persistent LinkedIn browser session (completed 2026-04-09)
- [ ] **Phase 2: Decisores Scraper & UI** - Profile scraper end-to-end with Streamlit decisores tab
- [ ] **Phase 3: Excel Export** - Incremental VALUE-formatted Excel with export tab
- [ ] **Phase 4: Vagas Scraper & Full UI** - LinkedIn Jobs scraper with Stage 1 UI completing the pipeline

## Phase Details

### Phase 1: Foundation & Session
**Goal**: The project is protected from PII leaks, the data contract is locked, and the user can open a persistent LinkedIn browser session without re-logging in on subsequent runs
**Depends on**: Nothing (first phase)
**Requirements**: ABN-01, ABN-02, ABN-03, ABN-04, STR-01, STR-02, STR-03, SES-01, SES-02, SES-03, SES-04
**Success Criteria** (what must be TRUE):
  1. `browser_profile/` and `leads.db` are listed in `.gitignore` before any code is committed
  2. User can click "Login LinkedIn" in the UI, a headed Chromium window opens, and after logging in manually the session is saved to `browser_profile/`
  3. On the next run, the system reuses the saved session — no login prompt appears
  4. UI shows "Sessao ativa" or "Nao logado" status accurately; `/authwall` redirect is caught and surfaced as an explicit error, not silent empty data
  5. `leads.db` schema exists with all required columns plus `migrate_db()` — inserting the same URL twice silently skips the duplicate and shows a count in the UI
**Plans**: 4 plans
Plans:
- [x] 01-01-PLAN.md — Gitignore & project protection
- [x] 01-02-PLAN.md — Database schema (database.py)
- [x] 01-03-PLAN.md — Scraper session management (scraper.py)
- [x] 01-04-PLAN.md — Streamlit Login tab UI (app.py)

### Phase 2: Decisores Scraper & UI
**Goal**: User can paste LinkedIn profile URLs, scrape all decision-maker fields, and see results in the UI — the complete end-to-end pipeline works for Stage 2
**Depends on**: Phase 1
**Requirements**: DEC-01, DEC-02, DEC-03, DEC-04, DEC-05, DEC-06, UI-01, UI-03, UI-04
**Success Criteria** (what must be TRUE):
  1. User pastes a list of LinkedIn profile URLs in the Decisores tab, clicks start, and sees per-URL progress feedback in real time
  2. Each scraped lead shows nome, cargo, empresa, localizacao, URL perfil, CNPJ (filled if found via public API, empty otherwise), and fonte tag
  3. Malformed or non-LinkedIn URLs are skipped with a visible per-URL error — the rest of the batch completes normally
  4. A results table appears at the end of the scraping run with all captured fields
  5. The 4-tab UI structure (Login / Vagas / Decisores / Exportar) is present and navigable
**Plans**: TBD
**UI hint**: yes

### Phase 3: Excel Export
**Goal**: User can download an Excel file with VALUE formatting that accumulates leads across runs without ever losing existing data
**Depends on**: Phase 2
**Requirements**: EXP-01, EXP-02, EXP-03, EXP-04, EXP-05, UI-05
**Success Criteria** (what must be TRUE):
  1. Clicking the download button in the Exportar tab produces an `.xlsx` file with header row formatted in `#1B2A4A` background and white text, columns auto-adjusted
  2. Running export twice does not duplicate rows — existing leads are preserved and new ones are appended
  3. If the app crashes mid-write, the existing Excel file is not corrupted (atomic temp-file write)
  4. Export tab shows total lead count in the database and date of last export
**Plans**: TBD
**UI hint**: yes

### Phase 4: Vagas Scraper & Full UI
**Goal**: User can search LinkedIn Jobs for financial roles in Brazil, extract company information from results, and feed those companies into the decisores pipeline — the full two-stage prospecting workflow is operational
**Depends on**: Phase 3
**Requirements**: VAG-01, VAG-02, VAG-03, VAG-04, VAG-05, VAG-06, UI-02
**Success Criteria** (what must be TRUE):
  1. User selects a job title (CFO, Controller, Assistente Financeiro, Diretor Financeiro), sets filters (Brazil, work type), clicks start, and sees per-page progress in real time
  2. Each extracted job posting includes company name, job title, location, job URL, and company LinkedIn page URL
  3. The scraper paginates automatically until the configured limit is reached; if a page returns no results (rate-limit signal), the run stops with a visible warning
  4. Limit is configurable in the UI (default 20, max 100); if results are truncated, the user sees an explicit notification
  5. Leads scraped from jobs carry the `vaga` source tag; leads added manually carry `perfil_direto`
**Plans**: TBD
**UI hint**: yes

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation & Session | 4/4 | Complete   | 2026-04-09 |
| 2. Decisores Scraper & UI | 0/? | Not started | - |
| 3. Excel Export | 0/? | Not started | - |
| 4. Vagas Scraper & Full UI | 0/? | Not started | - |
