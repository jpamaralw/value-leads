# Architecture Patterns

**Domain:** LinkedIn scraper with Streamlit UI — 2-stage pipeline (jobs -> decision-makers)
**Researched:** 2026-04-07
**Confidence:** HIGH — based on official Playwright and Streamlit documentation patterns plus project codebase analysis

---

## Recommended Architecture

A four-module flat layout with a unidirectional data pipeline and a clear async/sync boundary at the Streamlit-scraper interface.

```
┌─────────────────────────────────────────────────────────────────┐
│  app.py (Streamlit UI — sync orchestration layer)               │
│                                                                  │
│  [Stage 1: Jobs Tab]          [Stage 2: Decisores Tab]          │
│   URL input (job postings)     URL input (people profiles)      │
│   trigger scrape               trigger scrape                   │
│   display results              display results                  │
│                  [History Tab] [Export Tab]                     │
└──────────┬──────────────────────────────────────────────────────┘
           │ calls via asyncio.run() bridge
           ▼
┌─────────────────────────────────────────────────────────────────┐
│  scraper.py (Playwright — async internal, sync boundary exposed) │
│                                                                  │
│  scrape_jobs_page(url) -> list[JobLead]                         │
│  scrape_people_page(url) -> list[PersonLead]                    │
│  open_login_browser() -> None                                   │
│  (persistent browser_profile/ dir)                              │
└──────────┬──────────────────────────────────────────────────────┘
           │ returns lead dicts/dataclasses
           ▼
┌─────────────────────────────────────────────────────────────────┐
│  database.py (SQLite — synchronous stdlib sqlite3)              │
│                                                                  │
│  save_lead(lead) -> int                                         │
│  get_all_leads() -> list[Lead]                                  │
│  lead_exists(url) -> bool                                       │
│  (leads.db on disk)                                             │
└──────────┬──────────────────────────────────────────────────────┘
           │ reads all leads
           ▼
┌─────────────────────────────────────────────────────────────────┐
│  excel_writer.py (openpyxl — synchronous)                       │
│                                                                  │
│  export_leads(leads, path) -> Path                              │
│  (incremental append, VALUE brand #1B2A4A)                      │
└─────────────────────────────────────────────────────────────────┘
```

Data always flows in one direction: LinkedIn -> scraper -> SQLite -> Excel. No module calls upstream.

---

## Component Boundaries

| Component | Responsibility | Knows About | Does NOT Know About |
|-----------|---------------|-------------|---------------------|
| `app.py` | UI rendering, user input, session state, run orchestration | scraper, database, excel_writer | Playwright internals, SQL, openpyxl |
| `scraper.py` | Browser lifecycle, LinkedIn session, page navigation, DOM extraction | Playwright, browser_profile/ path | SQLite, Excel, Streamlit |
| `database.py` | Schema creation, deduplication, lead persistence, history queries | sqlite3 stdlib | Playwright, Streamlit, openpyxl |
| `excel_writer.py` | Workbook construction, VALUE brand formatting, incremental append | openpyxl, Lead dataclass | Playwright, SQLite, Streamlit |

Rule: `app.py` is the only module that imports from multiple other modules. All other modules import only from the stdlib or third-party libraries.

---

## The Critical Technical Decision: Async/Sync Boundary

### The Problem

Streamlit runs in a synchronous request-response loop. Each user interaction triggers a full Python re-execution from top to bottom. Playwright's async API (`playwright.async_api`) requires an active `asyncio` event loop.

Streamlit does not provide or expose its own event loop in a way that Playwright can safely attach to. Calling `await` inside a Streamlit callback or at module level raises `RuntimeError: no running event loop` or — worse — silently deadlocks when Streamlit's own tornado async internals are active.

### The Solution: Use Playwright's Synchronous API

Playwright ships a complete synchronous API in `playwright.sync_api`. It is not a wrapper around `asyncio` — it runs the browser protocol over a subprocess channel managed by Playwright's own Node.js driver. The sync API is fully thread-safe and designed for exactly this use case: running browser automation from synchronous Python scripts.

**Recommended pattern for `scraper.py`:**

```python
from playwright.sync_api import sync_playwright, Playwright, Browser, BrowserContext, Page

BROWSER_PROFILE_DIR = "browser_profile"
DELAY_SECONDS = 4
MAX_URLS = 20

def scrape_profiles(urls: list[str]) -> list[dict[str, str]]:
    """Scrape a batch of LinkedIn profile URLs using the sync Playwright API.

    Safe to call directly from Streamlit — no asyncio event loop required.
    """
    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch_persistent_context(
            user_data_dir=BROWSER_PROFILE_DIR,
            headless=False,
        )
        for url in urls[:MAX_URLS]:
            try:
                page = browser.new_page()
                page.goto(url, timeout=30_000)
                lead = _extract_profile(page)
                results.append(lead)
                page.close()
            except Exception as exc:
                # Log and continue — never abort the batch
                print(f"[scraper] failed {url}: {exc}")
            finally:
                time.sleep(DELAY_SECONDS)  # Anti-ban: sync sleep, not asyncio.sleep
        browser.close()
    return results
```

**Why not `asyncio.run()` as a bridge?**

`asyncio.run()` creates a new event loop, runs the coroutine, then tears it down. This pattern fails in Streamlit because:
1. Streamlit 1.x uses Tornado, which may already hold an event loop on the main thread.
2. Calling `asyncio.run()` from inside a Tornado coroutine raises `RuntimeError: This event loop is already running`.
3. Using `nest_asyncio` (a workaround library) is fragile and not recommended for production tools.

The sync Playwright API avoids all of this entirely. It is the correct choice for Streamlit integration.

**Confidence: HIGH** — This is documented behavior in Playwright's official Python docs and is the standard recommendation for synchronous Python frameworks.

---

## 2-Stage Pipeline Architecture

The scraper operates in two distinct modes that map to the two UI tabs in `app.py`.

### Stage 1: Jobs Search (Vaga Identification)

**Purpose:** Find companies that have open financial leadership roles — these are warm prospects for VALUE.

**Input:** LinkedIn Jobs search URLs, pre-filtered by the user for role keywords (CFO, Controller, Assistente Financeiro) and location (Brasil).

**What to scrape per job posting:**
- Company name
- Job title
- Location
- Company LinkedIn URL (the `/company/` URL, not the job posting URL)
- Job posting URL (for deduplication)

**Output:** `JobLead` records stored in SQLite with `lead_type = "job"`.

**Key scraping consideration:** LinkedIn Jobs search results are rendered client-side. The scraper must wait for the job list DOM to stabilize before extracting (`page.wait_for_selector(".job-card-container")`).

### Stage 2: Decisores Search (Decision-Maker Identification)

**Purpose:** Find the CEO, socio, or financial director at the companies identified in Stage 1.

**Input:** LinkedIn People search URLs — either manually constructed by the user or derived from company URLs found in Stage 1.

**What to scrape per person profile:**
- Full name
- Job title
- Company name
- Location
- Profile URL (canonical, for deduplication)
- Company LinkedIn URL (link from the experience section)
- CNPJ (empty — for Assertiva enrichment)

**Output:** `PersonLead` records stored in SQLite with `lead_type = "person"`.

### Pipeline Coupling (Loose)

The two stages are intentionally loosely coupled. Stage 2 does not automatically consume Stage 1 output. The user manually takes company names from Stage 1 results and constructs LinkedIn People search queries. This is a deliberate design choice:

- Avoids complex automation that increases ban risk
- Gives the user control over which companies to pursue
- Keeps each stage independently testable and debuggable

If tight coupling is added later (auto-generating Stage 2 URLs from Stage 1 results), it belongs in `app.py` as a UI convenience function — not in `scraper.py`.

### SQLite Schema for 2-Stage Pipeline

The `leads` table should accommodate both lead types without splitting into two tables:

```sql
CREATE TABLE IF NOT EXISTS lead (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_type   TEXT NOT NULL CHECK(lead_type IN ('job', 'person')),
    full_name   TEXT,
    job_title   TEXT,
    company     TEXT,
    location    TEXT,
    profile_url TEXT UNIQUE NOT NULL,
    company_url TEXT,
    cnpj        TEXT,
    scraped_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
```

`profile_url` carries the `UNIQUE` constraint — deduplication is automatic at insert time. `lead_type` discriminates between job postings and person profiles. `cnpj` is always NULL from the scraper; Assertiva fills it externally.

**Why one table, not two?** Both lead types flow to the same Excel export. A single `leads` table simplifies the export query and avoids JOIN complexity. The `lead_type` column filters when needed.

---

## Data Flow (Detailed)

### Scraping Run (either stage)

```
User pastes URLs into Streamlit text area
    │
    ▼
app.py validates URLs (strip whitespace, deduplicate, enforce [:20])
    │
    ▼
app.py calls scraper.scrape_batch(urls, mode="jobs"|"people")
    │
    ▼ (synchronous — blocks Streamlit thread, UI shows spinner)
scraper.py opens Playwright persistent context (browser_profile/)
    │
    ├── for each URL:
    │   ├── page.goto(url)
    │   ├── page.wait_for_selector(...)
    │   ├── _extract_fields(page) -> dict
    │   ├── time.sleep(4)
    │   └── yield lead dict back to caller
    │
    ▼
app.py receives list[dict] from scraper
    │
    ├── for each lead:
    │   └── database.save_lead(lead) -- skips on UNIQUE URL conflict
    │
    ▼
app.py calls database.get_all_leads(lead_type=mode)
    │
    ▼
app.py renders results as st.dataframe()
```

### Export Run

```
User clicks "Exportar Excel" button
    │
    ▼
app.py calls database.get_all_leads() -- all types, all history
    │
    ▼
app.py calls excel_writer.export_leads(leads, path="leads.xlsx")
    │
    ▼ (incremental: load existing workbook if present, append new rows)
excel_writer.py writes leads.xlsx with VALUE formatting
    │
    ▼
app.py delivers file via st.download_button(data=open("leads.xlsx","rb"))
```

### Session State in Streamlit

Streamlit re-runs the full `app.py` script on every user interaction. State that must persist across re-runs must live either in `st.session_state` (in-memory, per-browser-tab session) or in SQLite (persists across app restarts).

| Data | Where it lives | Why |
|------|---------------|-----|
| Scrape results for current run | `st.session_state["current_leads"]` | Avoids DB re-query on every widget interaction |
| Historical leads | SQLite `lead` table | Survives app restart |
| Scraping progress (URL count, errors) | `st.session_state["run_log"]` | Ephemeral feedback, no DB overhead |
| LinkedIn browser session | `browser_profile/` on disk | Survives app restart, survives Streamlit re-runs |

---

## Streamlit UI Structure

Use `st.tabs()` to separate the two pipeline stages and supporting views:

```
app.py
├── Tab 1: "Vagas" (Stage 1)
│   ├── st.text_area("URLs de vagas LinkedIn Jobs")
│   ├── st.button("Scrape Vagas")
│   └── st.dataframe(job_leads)
│
├── Tab 2: "Decisores" (Stage 2)
│   ├── st.text_area("URLs de perfis / busca de pessoas")
│   ├── st.button("Scrape Decisores")
│   └── st.dataframe(person_leads)
│
├── Tab 3: "Histórico"
│   ├── st.selectbox("Tipo", ["todos", "vagas", "decisores"])
│   └── st.dataframe(filtered_history)
│
└── Tab 4: "Exportar"
    ├── st.metric("Total de leads", count)
    ├── st.button("Gerar Excel")
    └── st.download_button("Baixar leads.xlsx")
```

Login is handled via a sidebar or a dedicated "Login" section that triggers `scraper.open_login_browser()` — which opens a visible Chromium window for the user to log in manually.

---

## Blocking I/O and Streamlit Responsiveness

The synchronous Playwright scraping call blocks the Streamlit server thread for the full duration of the batch (up to 20 URLs * 4s delay = 80+ seconds). Streamlit's default single-threaded execution means the UI is frozen during this time.

Mitigate this with:
1. `st.spinner("Scraping em andamento...")` — visual feedback that work is happening.
2. Yield progress incrementally: call `database.save_lead()` and `st.rerun()` (or use `st.empty()` placeholders) after each URL, not after the full batch.
3. `st.progress()` widget updated inside the scraping loop — requires restructuring the loop to run URL-by-URL from `app.py` rather than passing the whole list to `scraper.py`.

**Recommended pattern for progressive feedback:**

```python
# In app.py, instead of scraper.scrape_batch(all_urls):
progress = st.progress(0)
status = st.empty()
for i, url in enumerate(urls):
    status.text(f"Scraping {i+1}/{len(urls)}: {url}")
    lead = scraper.scrape_one(url)  # single-URL function
    if lead:
        database.save_lead(lead)
        st.session_state["current_leads"].append(lead)
    progress.progress((i + 1) / len(urls))
```

This requires `scraper.py` to expose both `scrape_one(url)` (single URL, reuses open context) and manage browser context lifetime separately from the scraping calls.

---

## Browser Context Lifetime

A key architecture decision is when to open and close the Playwright browser context.

**Option A: Open/close per batch (simpler)**
- Open `sync_playwright()` and `launch_persistent_context()` at the start of `scrape_batch()`, close at the end.
- Safe and simple. Adds ~2s overhead per batch for browser launch.
- Recommended for this tool given low frequency of use.

**Option B: Keep context open across Streamlit sessions (faster)**
- Store the browser context in a module-level variable or `st.session_state`.
- Avoids repeated launch overhead.
- Risk: context can go stale or crash; harder to recover cleanly.
- Not recommended without explicit health-check and reconnect logic.

**Decision: Use Option A.** The 2s overhead is acceptable given 80s+ batches. Simplicity over performance.

---

## Suggested Build Order

Build in this sequence to maximize testability and avoid integration surprises:

1. **`database.py`** — No dependencies. Create schema, insert, dedup, query. Can be tested with simple Python scripts. Establishes the `Lead` dataclass / dict contract that other modules use.

2. **`scraper.py` (login only)** — Implement `open_login_browser()` first. Verify persistent session works by closing and reopening the browser. Unblock LinkedIn session before building extraction logic.

3. **`scraper.py` (Stage 2: person profiles)** — Person profiles are simpler DOM targets than Jobs search results pages. Build and validate extraction on a known profile URL.

4. **`app.py` (Stage 2 tab only)** — Wire Decisores tab: URL input -> `scraper.scrape_one()` -> `database.save_lead()` -> `st.dataframe()`. This is the minimal viable loop.

5. **`excel_writer.py`** — Implement incremental export. Wire into `app.py` export tab. Validate VALUE formatting and append behavior.

6. **`scraper.py` (Stage 1: jobs pages)** — Jobs search pages have more complex DOM and pagination. Build after Stage 2 is proven, so the DB/export pipeline is already stable.

7. **`app.py` (Stage 1 tab + History tab)** — Complete the full UI. History tab is read-only; low risk.

**Rationale for this order:**
- Database first: defines the data contract before any scraping code is written.
- Person profiles before job pages: simpler DOM = faster confidence in the scraping pattern.
- Export before Stage 1: ensures the full pipeline works end-to-end before adding the more complex stage.
- Stage 1 last: highest DOM complexity, highest LinkedIn change risk — build with stable foundations.

---

## Anti-Patterns to Avoid

### Anti-Pattern 1: Business Logic in `app.py`
**What:** Putting URL validation, deduplication, or data transformation directly in `app.py` Streamlit callbacks.
**Why bad:** Streamlit re-runs the full script on every widget interaction. Logic in `app.py` that should be idempotent can trigger unexpected side effects (double saves, double scrapes).
**Instead:** Keep all business logic in `scraper.py`, `database.py`, `excel_writer.py`. `app.py` only calls these modules and renders their output.

### Anti-Pattern 2: Async Playwright in Streamlit
**What:** Using `playwright.async_api` with `asyncio.run()` or `nest_asyncio` inside Streamlit callbacks.
**Why bad:** Streamlit's Tornado event loop conflicts with `asyncio.run()`. Results in `RuntimeError: This event loop is already running` or silent deadlocks depending on Streamlit version.
**Instead:** Use `playwright.sync_api` exclusively. It is the correct API for synchronous Python hosts.

### Anti-Pattern 3: Tight Stage 1 -> Stage 2 Automation
**What:** Automatically generating Stage 2 People search URLs from Stage 1 company results without user review.
**Why bad:** Auto-generated LinkedIn search URLs are harder to control, increase request volume, and raise ban risk. Also, not all companies found in Stage 1 may be worth pursuing.
**Instead:** Stage 2 URLs are always provided manually by the user. A "helper" UI that suggests Stage 2 search URLs (but requires the user to confirm) is acceptable if added later.

### Anti-Pattern 4: Stateful Module-Level Playwright Objects
**What:** Storing `browser`, `context`, or `page` objects as module-level globals in `scraper.py`.
**Why bad:** If the scraper crashes mid-run, the stale browser object persists in memory. Subsequent calls may use a dead context without detecting it.
**Instead:** Use `with sync_playwright() as pw:` context manager. Guarantees cleanup even on exception.

### Anti-Pattern 5: Excel as Primary Data Store
**What:** Writing to `leads.xlsx` after every scrape, treating it as the source of truth.
**Why bad:** openpyxl writes are not atomic. A crash mid-write corrupts the file. No deduplication.
**Instead:** SQLite is the source of truth. Excel is a read-only export artifact generated on demand from SQLite.

---

## Scalability Considerations

This is an internal single-user tool. Scalability beyond the immediate need is explicitly out of scope. For reference:

| Concern | At current scale (400 leads) | If volume grows (5000+ leads) |
|---------|-------------------------------|-------------------------------|
| SQLite performance | No issue — single user, no concurrency | Add WAL mode; still fine up to ~100K rows |
| Excel file size | No issue | Split exports by date range; openpyxl handles ~50K rows |
| Scraping throughput | 20 URLs/run * 4s = ~80s per batch | Multiple manual sessions; no code change needed |
| LinkedIn ban risk | Manageable with current constraints | Add randomized delay range (3-7s) instead of fixed 4s |

---

## Sources

- Playwright Python sync API documentation: https://playwright.dev/python/docs/api/class-playwright (HIGH confidence — official docs)
- Playwright persistent context docs: https://playwright.dev/python/docs/api/class-browsertype#browser-type-launch-persistent-context (HIGH confidence — official docs)
- Streamlit session state documentation: https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state (HIGH confidence — official docs)
- Streamlit threading model (single-threaded per session): known behavior from Streamlit architecture docs (HIGH confidence)
- Project codebase analysis: `.planning/codebase/` — ARCHITECTURE.md, STACK.md, CONVENTIONS.md, CONCERNS.md (HIGH confidence — direct inspection)
