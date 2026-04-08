# Project Research Summary

**Project:** VALUE Leads Scraper
**Domain:** LinkedIn B2B lead generation / browser automation tool (Brazilian market)
**Researched:** 2026-04-07
**Confidence:** HIGH (stack confirmed from venv; architecture from official Playwright/Streamlit docs)

## Executive Summary

The VALUE Leads Scraper is a single-operator internal tool that automates a two-phase LinkedIn prospecting pipeline: first scraping job postings for companies hiring financial leaders (CFO, Controller, Assistente Financeiro), then identifying decision-makers (CEO, socio, diretor) at those companies. The output is an incremental Excel file with a CNPJ column left empty for downstream enrichment by Assertiva. The entire stack — Python 3.13, Playwright 1.58, Streamlit 1.56, SQLite, openpyxl, pandas, tenacity — is already installed and confirmed in the project venv. No additional dependencies are needed.

The recommended architecture is a four-module flat layout (`app.py`, `scraper.py`, `database.py`, `excel_writer.py`) with strict unidirectional data flow: LinkedIn → scraper → SQLite → Excel. The single most important technical decision is the Playwright API choice. After resolving the conflict between STACK.md (async API) and ARCHITECTURE.md (sync API) — informed by PITFALLS.md's Windows-specific warning — the clear recommendation is: **use `playwright.sync_api` exclusively**, with a `WindowsSelectorEventLoopPolicy` guard at the top of any module that touches Playwright.

The primary operational risk is LinkedIn bot detection. At 20 URLs per run with jittered delays (3.5–6.5s), manual login, headed Chromium with a persistent profile, and the `AutomationControlled` flag disabled, the risk is manageable. The secondary risk is openpyxl file corruption on crash — mitigated with atomic temp-file writes. Both must be addressed from day one.

---

## Resolved Conflict: Async vs. Sync Playwright

| Approach | Source | Verdict |
|----------|--------|---------|
| `async_api` + `asyncio.new_event_loop()` bridge | STACK.md | **REJECTED** — Tornado event loop conflicts non-deterministically on Windows Python 3.13 |
| `sync_api` directly | ARCHITECTURE.md | **ACCEPTED** — Correct, officially documented pattern for synchronous Python frameworks |
| Windows ProactorEventLoop guard | PITFALLS.md | **REQUIRED** — Add before any Playwright import |

**Implementation in `scraper.py`:**
```python
import asyncio, sys
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
from playwright.sync_api import sync_playwright
```

---

## Key Findings

### Stack (HIGH confidence)
- All versions confirmed from venv dist-info; no new deps needed
- `playwright.sync_api` + `launch_persistent_context()` for session persistence
- `sqlite3` stdlib with WAL mode + `INSERT OR IGNORE` for deduplication
- `openpyxl` with atomic temp-file write pattern (write to temp → `shutil.move`)
- `pathlib.Path(__file__).parent` for all file paths — relative paths break when Streamlit changes cwd
- Do NOT use `playwright-stealth` — unmaintained, incompatible with Playwright ≥ 1.30
- Use `playwright`'s own `add_init_script()` to patch `navigator.webdriver`

### Features (HIGH confidence)
**Table stakes:**
- Persistent LinkedIn session via `browser_profile/` — manual login once, reused
- LinkedIn Jobs search scrape — Brazil geo filter, keyword filter, pagination
- Company page → People tab → decision-maker extraction
- Deduplication by `profile_url` — SQLite `UNIQUE` constraint + `INSERT OR IGNORE`
- Excel export with CNPJ column — always present, always empty, incremental append
- Per-URL progress feedback via `st.progress()`
- Per-URL error handling — catch, log, continue; never abort batch
- 20-URL hard cap with explicit warning (no silent truncation)

**Differentiators for VALUE:**
- Source tag per lead: `job_posting` vs `direct_profile`
- Remote flag on job postings
- Visible duplicate highlight in UI (not silent skip)
- Session health check before scrape loop

**Defer to v2:** CRM integration, run log, re-export filters, title normalization

### Architecture (HIGH confidence)
- `app.py` is the ONLY multi-module importer
- The per-URL scrape loop lives in `app.py` (not `scraper.py`) — required for `st.progress()` feedback
- `scraper.py` exposes two functions: `scrape_one(url)` and `open_login_browser()`
- Browser context opened/closed per batch (not stored globally)
- 2-stage pipeline is loosely coupled — user manually promotes Stage 1 results to Stage 2 URLs

### Critical Pitfalls (MEDIUM–HIGH confidence)
1. **Windows asyncio deadlock** — `WindowsSelectorEventLoopPolicy` guard in `scraper.py` before any import. Hard blocker. **Phase 0.**
2. **Silent session expiry** — Check `page.url` for `/authwall` after every `goto()`. Session health check before loop. **Phase 1.**
3. **CSS selector fragility** — Fallback selector lists per field; use `data-*` and `aria-label` as primary. **Phase 2.**
4. **openpyxl corrupt on crash** — Atomic write via temp file + `shutil.move()`. **Phase 3.**
5. **Bot detection** — Jittered delays `random.uniform(3.5, 6.5)`, `--disable-blink-features=AutomationControlled`, realistic viewport. **Phase 1.**
6. **No `.gitignore`** — `browser_profile/` = LinkedIn session cookies (PII). Must exist before first commit. **Phase 0.**

---

## Roadmap Implications

### Phase 0 — Project Foundation
Zero-tolerance items before any code: `.gitignore`, `requirements.txt` pinned, `pathlib` constants, Windows asyncio guard.

### Phase 1 — Database + Browser Session
Data contract (`database.py` full schema + `migrate_db()`) + proven persistent Playwright session. Two parallel workstreams.

### Phase 2 — Profile Scraper + Stage 2 UI (Decisores)
`scrape_one(url)` on person profiles (simpler DOM). Full pipeline: URL → SQLite → `st.dataframe()`. Validates end-to-end before jobs complexity.

### Phase 3 — Excel Export
`excel_writer.py` with atomic writes + VALUE formatting. Export tab in Streamlit. Proves complete pipeline on real data before Phase 4.

### Phase 4 — Jobs Scraper + Stage 1 UI (Vagas)
Jobs search page (complex DOM, client-side rendering). Stage 1 scrape → company URL extraction → feeds Stage 2. History tab. Remote flag. Source tagging.

**Phase ordering rationale:** Database first (contract); profiles before jobs (simpler DOM); export before Stage 1 (delivers value sooner); jobs last (highest risk).

---

## Research Flags (Resolve at Build Time)

| Phase | Flag | Action |
|-------|------|--------|
| Phase 2 | LinkedIn profile CSS selector class names | Manual DOM inspection of a known profile before writing extraction code |
| Phase 4 | Jobs page DOM + Brazil geoId `106057199` | Manual URL inspection of LinkedIn Jobs filtered to Brasil before hardcoding |

---

## Confidence

| Area | Level | Notes |
|------|-------|-------|
| Stack | HIGH | Confirmed from venv dist-info + Playwright `_generated.py` source |
| Features | HIGH | Derived from PROJECT.md + confirmed against installed stack |
| Architecture | HIGH | Official Playwright sync API docs; conflict resolved with clear rationale |
| Pitfalls | MEDIUM | Windows asyncio well-documented; LinkedIn DOM requires empirical validation |

---
*Research completed: 2026-04-07 — Ready for roadmap*
