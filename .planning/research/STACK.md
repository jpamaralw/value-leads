# Technology Stack — VALUE Leads Scraper

**Project:** VALUE Leads — LinkedIn B2B prospecting tool
**Researched:** 2026-04-07
**Confidence:** HIGH (all versions confirmed from installed dist-info in venv/)

---

## Installed Stack (Confirmed — Do Not Change)

These are already installed and must be used as-is. No version upgrades or
replacements without explicit decision.

| Package | Installed Version | Role |
|---------|------------------|------|
| Python | 3.13.7 | Runtime |
| playwright | 1.58.0 | Browser automation / LinkedIn scraping |
| streamlit | 1.56.0 | UI layer |
| openpyxl | 3.1.5 | Excel export with VALUE formatting |
| pandas | 3.0.2 | DataFrame manipulation, deduplication |
| sqlite3 | stdlib (3.13) | Persistent lead storage — no install needed |
| tenacity | 9.1.4 | Async retry with jitter — already installed |
| requests | 2.33.1 | Available; prefer Playwright for all LinkedIn fetches |

---

## Recommended Stack by Layer

### Layer 1: Browser Automation — Playwright 1.58 Async API

**Use:** `playwright.async_api` exclusively. Never use `playwright.sync_api`.

**Why async, not sync:**
- Streamlit uses an event loop internally; mixing sync Playwright with Streamlit
  causes blocking that freezes the UI. The async API integrates cleanly via
  `asyncio.run()` or `loop.run_until_complete()` called from Streamlit callbacks.
- `async_api` is confirmed present at
  `venv/Lib/site-packages/playwright/async_api/`.

**Session persistence — `launch_persistent_context`:**
Use `chromium.launch_persistent_context(user_data_dir=..., headless=False)`.
Confirmed in `_generated.py` line 14567. This writes Chrome cookies, localStorage,
and IndexedDB to a folder on disk. After the user logs in manually once, all
subsequent runs reuse the stored session without re-login.

```python
from playwright.async_api import async_playwright

PROFILE_DIR = "playwright_profile"  # relative to project root

async def get_browser_context():
    p = await async_playwright().start()
    context = await p.chromium.launch_persistent_context(
        user_data_dir=PROFILE_DIR,
        headless=False,           # must stay False — LinkedIn detects headless
        slow_mo=500,              # adds natural timing between actions
        viewport={"width": 1280, "height": 800},
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        locale="pt-BR",           # matches Brazilian LinkedIn target
        timezone_id="America/Sao_Paulo",
    )
    return p, context
```

**Why `headless=False` is non-negotiable:**
LinkedIn's bot detection (as of 2024-2025) inspects the `navigator.webdriver`
flag, missing Chrome extension signals, and headless-only GPU/canvas
fingerprints. Headed mode running a real Chromium profile passes all these
checks. Headless mode triggers CAPTCHAs and account restrictions rapidly.
Confidence: HIGH (documented behavior; project constraint already established).

**Anti-detection via `add_init_script`:**
Playwright exposes `page.add_init_script()` (confirmed at line 9438 of
`_generated.py`). This injects JavaScript before any page script runs. Use it
to patch the `navigator.webdriver` property to `undefined`:

```python
await context.add_init_script("""
    Object.defineProperty(navigator, 'webdriver', {
        get: () => undefined
    });
""")
```

Apply at the context level (`browser_context.add_init_script`) so it persists
across all pages opened in the session.

**Resource blocking for performance (page.route):**
Playwright's `route()` API (confirmed at line 9479 of `_generated.py`) can abort
image/media/font requests. This is safe for LinkedIn People and Jobs search
because the scraped data is in HTML text, not images:

```python
async def block_resources(page):
    await page.route(
        "**/*",
        lambda route: route.abort()
        if route.request.resource_type in ("image", "media", "font", "stylesheet")
        else route.continue_()
    )
```

Saves ~60-70% of bandwidth per page load and reduces per-profile timing.

---

### Layer 2: Anti-Ban Timing — stdlib `asyncio` + `random`

**Do not add a new library for delays.** Use `asyncio.sleep` with `random.uniform`:

```python
import asyncio, random

async def human_delay(base: float = 4.0, jitter: float = 2.0):
    """Sleep base ± jitter seconds, simulating human reading time."""
    await asyncio.sleep(base + random.uniform(-jitter / 2, jitter / 2))
```

The `4s` base delay in project constraints is the floor, not a fixed value.
Jitter is critical — fixed delays are detectable as automation patterns.
Random range `[3.0, 5.0]` seconds matches human reading speed on LinkedIn.

**Do not use `time.sleep` in async code.** It blocks the event loop, which
causes Streamlit to freeze and prevents progress updates in the UI.

---

### Layer 3: Retry Logic — Tenacity 9.1.4 (AsyncRetrying)

Already installed. Use `AsyncRetrying` from `tenacity.asyncio` for page
navigation retries when LinkedIn returns rate-limit errors or soft-blocks:

```python
from tenacity import AsyncRetrying, stop_after_attempt, wait_random_exponential
from tenacity import retry_if_exception_type

async def scrape_with_retry(page, url: str):
    async for attempt in AsyncRetrying(
        stop=stop_after_attempt(3),
        wait=wait_random_exponential(multiplier=1, min=4, max=15),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    ):
        with attempt:
            await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
            return await extract_profile_data(page)
```

`wait_random_exponential` is confirmed in `tenacity/wait.py`.
`AsyncRetrying` is confirmed in `tenacity/asyncio/`.

**Why exponential + jitter, not fixed retry:**
Fixed retry on a rate-limited LinkedIn session retries immediately with the
same fingerprint, compounding the detection signal. Exponential backoff with
random jitter mimics network variance.

---

### Layer 4: Selector Strategy — Attribute + Text Selectors, Never Class-Only

LinkedIn's DOM uses obfuscated class names that change with every deploy (e.g.,
`artdeco-entity-lockup__title`, `jobs-unified-top-card__job-title`). These are
semi-stable but have changed multiple times in 2023-2024.

**Resilient selector priority order:**

1. **Data attributes** — `[data-view-name]`, `[data-field]` — most stable;
   rarely removed because they drive LinkedIn's own analytics
2. **ARIA roles** — `role=heading`, `[aria-label="Job title"]` — stable across
   redesigns
3. **`text=` matchers** — Playwright's `page.get_by_text()` — resilient when
   content is known
4. **CSS class selectors** — last resort; wrap in `try/except` with fallback

**Jobs search URL pattern (stable as of 2025):**

```
https://www.linkedin.com/jobs/search/?keywords=CFO&location=Brasil&f_WT=2
```

Query params: `keywords`, `location`, `f_WT` (remote filter: 2=remote,
1=on-site), `f_JT` (job type), `start` (pagination offset, increments of 25).

**People search URL pattern:**

```
https://www.linkedin.com/search/results/people/?keywords=CEO&company=[NAME]&origin=GLOBAL_SEARCH_HEADER
```

Note: LinkedIn's People search requires login and rate-limits aggressively.
The persistent context (Layer 1) is essential here.

**Pagination:**
LinkedIn Jobs loads results via infinite scroll + URL `start` parameter.
Use `start=0`, `start=25`, `start=50`... up to the 20-URL limit per run.
Always wait for `networkidle` or a known result container to appear before
extracting, not just `load`:

```python
await page.goto(url, wait_until="domcontentloaded")
await page.wait_for_selector(".jobs-search__results-list", timeout=15_000)
```

---

### Layer 5: Data Storage — SQLite (stdlib)

`sqlite3` is Python stdlib — no install needed. The schema must include a
unique constraint on the profile URL to prevent duplicates on re-runs:

```sql
CREATE TABLE IF NOT EXISTS leads (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nome        TEXT,
    cargo       TEXT,
    empresa     TEXT,
    localizacao TEXT,
    url_perfil  TEXT UNIQUE NOT NULL,
    url_empresa TEXT,
    cnpj        TEXT,          -- always empty; filled by Assertiva
    fonte       TEXT,          -- 'jobs' or 'people'
    criado_em   TEXT DEFAULT (datetime('now'))
);
```

Use `INSERT OR IGNORE` (not `INSERT`) to skip duplicates silently:

```python
cursor.execute("""
    INSERT OR IGNORE INTO leads (nome, cargo, empresa, localizacao, url_perfil, url_empresa, cnpj, fonte)
    VALUES (?, ?, ?, ?, ?, ?, '', ?)
""", (nome, cargo, empresa, localizacao, url_perfil, url_empresa, fonte))
```

**Why SQLite over pandas-only:** Pandas DataFrames in memory are lost on
Streamlit reload. SQLite persists across runs and sessions without any
infrastructure. WAL mode (`PRAGMA journal_mode=WAL`) allows concurrent reads
from Streamlit while the scraper writes.

---

### Layer 6: Excel Export — openpyxl 3.1.5

**Always load existing file, never overwrite:**

```python
from openpyxl import load_workbook, Workbook
from openpyxl.styles import PatternFill, Font, Alignment

def open_or_create(path: str):
    try:
        return load_workbook(path)
    except FileNotFoundError:
        wb = Workbook()
        _write_header(wb.active)
        return wb
```

VALUE brand color `#1B2A4A` maps to openpyxl `PatternFill`:

```python
HEADER_FILL = PatternFill(fill_type="solid", fgColor="1B2A4A")
HEADER_FONT = Font(bold=True, color="FFFFFF")
```

All three classes (`PatternFill`, `Font`, `Alignment`) confirmed in
`venv/Lib/site-packages/openpyxl/styles/__init__.py`.

**Incremental append logic:**
Read the last row from the existing sheet, then append only. Never truncate.

---

### Layer 7: UI — Streamlit 1.56.0

**Async bridge pattern:**
Streamlit runs synchronously but scraping is async. Bridge with:

```python
import asyncio

def run_scrape(urls):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(scrape_batch(urls))
    finally:
        loop.close()
```

Do NOT use `asyncio.run()` inside Streamlit callbacks — it raises
`RuntimeError: This event loop is already running` in some Streamlit versions.
`new_event_loop()` is the safe pattern.

**Progress feedback:**
Use `st.progress()` + `st.status()` to show per-URL progress. This requires
the scrape loop to yield control back to Streamlit, which async naturally
enables.

---

## What NOT to Use — and Why

| Option | Verdict | Reason |
|--------|---------|--------|
| `playwright-stealth` (pypi) | DO NOT USE | Unmaintained as of 2023; breaks on Playwright >= 1.30; `add_init_script` achieves the same goal natively |
| `undetected-chromedriver` | DO NOT USE | selenium-based; project uses Playwright; mixing both adds complexity and a second browser dependency |
| `selenium` | DO NOT USE | Already have Playwright 1.58; selenium is older, no persistent context, slower |
| `scrapy` | DO NOT USE | Designed for HTTP crawling without JS rendering; cannot handle LinkedIn's React SPA |
| `requests` + `BeautifulSoup` | DO NOT USE for LinkedIn | LinkedIn requires authenticated session in a real browser; raw HTTP requests get 999 errors |
| `httpx` | DO NOT USE for LinkedIn | Same reason as requests; all LinkedIn data is behind JavaScript rendering |
| `aiohttp` | DO NOT USE for LinkedIn | Same as httpx |
| Headless mode | DO NOT USE | LinkedIn detects and blocks headless Chromium reliably |
| `asyncio.sleep` fixed 4s | AVOID | Use `random.uniform(3, 5)` jitter; fixed timing is detectable |
| `pip-stealth` / `botasaurus` | AVOID | Third-party wrappers around browser automation; adds dependency for features already in Playwright |
| LinkedIn API (official) | NOT APPLICABLE | Requires partner status; does not expose people search or jobs in the free tier |

---

## Dependency Additions Required

The current venv needs NO additional packages for the core scraper. Everything
required is already installed:

| Need | Solution | Already Installed? |
|------|----------|--------------------|
| Browser automation | playwright 1.58 | YES |
| Anti-detection init script | playwright `add_init_script` | YES (built-in) |
| Retry with jitter | tenacity 9.1.4 `AsyncRetrying` | YES |
| Random delays | stdlib `random` | YES (stdlib) |
| Async delay | stdlib `asyncio` | YES (stdlib) |
| Excel formatting | openpyxl 3.1.5 | YES |
| Storage | sqlite3 stdlib | YES (stdlib) |
| UI | streamlit 1.56 | YES |
| DataFrame dedup | pandas 3.0.2 | YES |

**No `pip install` needed before writing code.**

---

## Platform Notes (Windows 10)

- Virtual environment activation: `venv\Scripts\activate` (Windows path)
- Chromium already installed at:
  `C:\Users\Usuario\AppData\Local\ms-playwright\chromium-1208`
- Playwright finds the bundled Chromium automatically via its driver at
  `venv/Lib/site-packages/playwright/driver/`
- `user_data_dir` for persistent profile: use a relative path like
  `"playwright_profile"` resolved from project root — avoids Windows path
  escaping issues
- Do not use `chromium_sandbox=True` on Windows; sandbox requires elevated
  permissions and breaks in standard user sessions

---

## Confidence Assessment

| Area | Confidence | Source |
|------|------------|--------|
| Installed versions | HIGH | Confirmed from `dist-info` files in venv/ |
| `launch_persistent_context` API | HIGH | Read from `_generated.py` line 14567 |
| `add_init_script` availability | HIGH | Read from `_generated.py` line 9438 |
| `page.route()` for resource blocking | HIGH | Read from `_generated.py` line 9479 |
| `tenacity.asyncio.AsyncRetrying` | HIGH | Confirmed in `tenacity/asyncio/` |
| openpyxl PatternFill/Font | HIGH | Confirmed in `openpyxl/styles/__init__.py` |
| LinkedIn DOM selectors (class names) | LOW | Change frequently; must be validated at build time |
| LinkedIn Jobs URL query params | MEDIUM | Stable for 2+ years but not officially documented |
| LinkedIn People search behavior | MEDIUM | Consistent pattern; rate-limits vary by account age |
| `headless=False` requirement | HIGH | Established constraint; confirmed by project docs |

---

*Research date: 2026-04-07 — versions confirmed from venv/ dist-info*
