# Domain Pitfalls: LinkedIn Scraper with Playwright + Python + Windows

**Domain:** LinkedIn scraping tool (Playwright, Python 3.13, Streamlit, SQLite, Windows)
**Researched:** 2026-04-07
**Confidence:** MEDIUM — based on known Playwright/LinkedIn behavior patterns and project-specific concerns. WebSearch unavailable; findings from training knowledge (cutoff Aug 2025) + direct codebase analysis.

---

## Critical Pitfalls

Mistakes that cause account bans, data loss, or require rewrites.

---

### Pitfall C1: Playwright Async in Streamlit — Event Loop Conflict

**What goes wrong:** Streamlit runs its own event loop. Playwright's async API (`async_playwright`) conflicts with it. Calling `asyncio.run()` inside a Streamlit callback raises `RuntimeError: This event loop is already running`. The sync API (`sync_playwright`) blocks the entire Streamlit thread, freezing the UI. Both paths have gotchas.

**Why it happens:** Streamlit 1.x reruns the entire script on each interaction. It uses an internal event loop manager. Playwright's async context manager expects to own the loop. Neither yields gracefully to the other by default.

**Consequences:** Silent freezes, uncaught RuntimeErrors that Streamlit swallows, browser processes that are never closed (leaking Chromium instances), or scrape jobs that appear to start but never complete.

**Prevention:**
- Use `sync_playwright()` exclusively — it is the correct choice for Streamlit
- Never call `asyncio.run()` or `await` inside Streamlit callbacks
- Wrap the entire Playwright session in a single `with sync_playwright() as p:` block scoped outside the Streamlit loop
- Run long scrape jobs in a separate thread using `threading.Thread` + `st.session_state` for result passing if you need UI responsiveness
- Playwright 1.x sync API on Windows uses a background thread internally — this is fine and documented behavior

**Detection (warning signs):**
- Streamlit UI freezes immediately when scrape starts
- `RuntimeError: This event loop is already running` in terminal
- Multiple `chromium.exe` processes visible in Task Manager after multiple runs
- `playwright._impl._connection` errors in logs

**Phase:** Must be resolved in Phase 1 (core scraper). Any async contamination here cascades everywhere.

---

### Pitfall C2: LinkedIn Session Expiry Mid-Run With No Detection

**What goes wrong:** The Playwright persistent context in `browser_profile/` stores cookies. LinkedIn sessions expire (typically 30 days, but can be shorter if IP changes, unusual activity is detected, or LinkedIn rotates tokens). When the session expires mid-scrape, `page.goto(url)` silently redirects to the login wall (`/login` or `/authwall`) instead of the profile. The scraper reads the login page DOM and saves empty or garbage data as if it were a lead.

**Why it happens:** No health check exists before or during the scrape loop. `wait_for_selector` on a selector that does not exist on the login page either times out (blocking) or is skipped (returning empty string). Both paths produce silent data corruption.

**Consequences:** Database fills with empty rows. Excel exports look complete but contain no data. User does not know the session expired until they inspect output manually.

**Prevention:**
- After `page.goto()` on each profile, check the current URL before extracting data: if `"/authwall"` or `"/login"` is in `page.url`, abort the run and raise a visible Streamlit error
- Add a session health check function that navigates to `https://www.linkedin.com/feed/` before starting the scrape loop and verifies the URL did not redirect to login
- Store `last_verified_at` timestamp in a local config file; warn user if session is older than 7 days
- Display session status in the Streamlit sidebar before any scrape action

**Detection (warning signs):**
- All scraped leads have empty name/title/company fields
- `page.url` after `goto()` contains `authwall` or `checkpoint`
- SQLite `leads` table accumulates rows with NULL or empty critical fields

**Phase:** Phase 1 (login flow). Session check must exist before Phase 2 (scrape loop) is built.

---

### Pitfall C3: CSS Selector Fragility — LinkedIn DOM Changes Without Warning

**What goes wrong:** LinkedIn's frontend is React-based and ships frequent A/B tests and redesigns. Class names like `.text-body-medium.break-words` are utility classes that change in every redesign cycle. A deploy on LinkedIn's end can break all selectors simultaneously with no warning. This is not hypothetical — LinkedIn has redesigned its profile layout multiple times per year.

**Why it happens:** Scraping rendered HTML means you depend on internal implementation details. LinkedIn does not provide a stable scraping surface. CSS utility classes are the most volatile part of the DOM.

**Consequences:** All fields return empty string. Scraper appears to run successfully (no errors), but produces zero usable data. Debugging requires manually inspecting the live DOM and reverse-engineering new selectors.

**Prevention:**
- Never rely on a single selector. Always define a priority list: `SELECTORS = {"name": [".text-heading-xlarge", "h1.inline", "[data-field='name']"]}` — try each in order, return first match
- Use `aria-label` and `data-*` attributes as secondary selectors — these change less frequently than class names
- After extracting each field, validate plausibility: name should be 2–50 chars and contain a space; company should be non-empty; URL should match `linkedin.com/in/` pattern
- Log selector failures separately (which selector failed, for which URL) to detect pattern changes quickly
- Add a "selector health" test: a function that scrapes one known-good public profile and checks all fields are non-empty. Run this before any bulk scrape

**Detection (warning signs):**
- Multiple consecutive leads with empty `name` or `company` fields
- Scrape runs complete in under 1 second per profile (page loaded but selector matched nothing)
- First profile in a batch fails but no error is raised

**Phase:** Phase 2 (profile scraper). Build selector fallbacks from day one — retrofitting them later requires retesting every selector.

---

### Pitfall C4: LinkedIn Bot Detection — Behavioral Fingerprinting

**What goes wrong:** LinkedIn's bot detection does not operate only on request rate. It analyzes behavioral signals: uniform inter-request timing, missing mouse movement events, viewport size, user-agent string, missing referer headers, navigation pattern (direct URL access without prior search), and Chromium automation flags. Playwright's default launch profile exposes multiple of these signals.

**Why it happens:** Playwright sets `navigator.webdriver = true` by default. The default Chromium launched by Playwright has no browser history, no extensions, default viewport (`1280x720`), and no human-input noise. LinkedIn's ML models score these patterns as bot-like even at low request volumes.

**Consequences:** Soft restrictions appear first (feed loads but profiles return empty/limited data), then rate limiting (429 or redirect to CAPTCHA), then session checkpoint, then account suspension. The progression can happen within a single scrape session if volume is high.

**Prevention:**
- Use `launch_persistent_context()` with `user_data_dir="browser_profile/"` — this preserves cookies AND browser history, giving a more realistic fingerprint
- Set a realistic `user_agent` string matching the installed Chromium version: `user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36..."` — update this when Chromium updates
- Set `viewport={"width": 1366, "height": 768}` — common real-user resolution, not the Playwright default
- Add `args=["--disable-blink-features=AutomationControlled"]` to launch args — this removes the most obvious automation flag
- Use jittered delays: `time.sleep(random.uniform(3.5, 6.5))` instead of fixed `time.sleep(4)` — uniform timing is a strong signal
- Navigate through search results before jumping to profile URLs — mimics real user path
- Never scrape more than 20 profiles per session (already in scope); consider a hard stop at 15 with a 10-minute cooldown recommendation

**Detection (warning signs):**
- LinkedIn prompts for phone verification mid-session
- Profiles load but show "This profile is not available" or empty content for multiple consecutive URLs
- `page.url` redirects to `/checkpoint/` after a few successful scrapes
- Unusual LinkedIn notification emails sent to the account owner

**Phase:** Phase 1 (browser setup) and Phase 2 (scrape loop). Fingerprint hardening must be in place before any real scraping is done.

---

### Pitfall C5: Windows — Playwright Sync API Deadlock on `asyncio` Probe

**What goes wrong:** On Windows with Python 3.13, the default asyncio event loop policy changed to `ProactorEventLoop`. Playwright's sync wrapper internally uses `asyncio` with threading. In some configurations (particularly when running under Streamlit's watchdog reloader), the ProactorEventLoop conflicts with Playwright's internal thread, causing deadlock or `WinError 10038` (socket operation on non-socket).

**Why it happens:** Python 3.13 on Windows changed `asyncio.get_event_loop()` behavior. If Streamlit's hot-reload watcher initializes asyncio before Playwright does, the loop is already in a conflicting state.

**Consequences:** Playwright hangs at `sync_playwright().__enter__()` indefinitely, or crashes with a cryptic Windows socket error. Happens non-deterministically, making it hard to reproduce.

**Prevention:**
- At the top of any module that uses Playwright, add the event loop policy guard:
  ```python
  import asyncio, sys
  if sys.platform == "win32":
      asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
  ```
- Place this before any Playwright import
- Run Streamlit with `--server.fileWatcherType none` during development to disable the reloader that triggers the conflict
- Test Playwright in isolation (plain `python scraper.py`) before integrating with Streamlit

**Detection (warning signs):**
- Script hangs at `sync_playwright()` startup with no error output
- `WinError 10038` or `WinError 995` in traceback
- Issue appears only when running via `streamlit run app.py`, not when running `python scraper.py` directly

**Phase:** Phase 1. Must be resolved before any further development — it is a hard blocker on Windows.

---

### Pitfall C6: openpyxl Atomic Write Failure — Corrupt Excel on Crash

**What goes wrong:** `openpyxl`'s `workbook.save(filename)` writes the file in-place. If the process is killed, Python crashes, or Streamlit is interrupted while the file is open and being written, the resulting `.xlsx` file is a truncated ZIP archive. `load_workbook()` then raises `BadZipFile` on next run. Since there is no backup, the entire historical export is lost.

**Why it happens:** `openpyxl` does not use atomic writes (write to temp → rename). It writes directly to the target path. Any interruption between "file opened for write" and "file closed successfully" produces corruption.

**Consequences:** Permanent loss of all previously exported lead data. This is the highest-severity data loss scenario in the project.

**Prevention:**
- Always write to a temp file first, then rename:
  ```python
  import tempfile, os, shutil
  with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False, dir=os.path.dirname(output_path)) as tmp:
      tmp_path = tmp.name
  workbook.save(tmp_path)
  shutil.move(tmp_path, output_path)  # atomic on same filesystem
  ```
- Before loading an existing workbook for append, copy it to `filename.bak` first
- Validate the written file by immediately re-opening it: `openpyxl.load_workbook(output_path)` — if this raises, the backup is still intact
- Never allow the user to open the Excel file in Excel while the scraper might write to it — on Windows, openpyxl will raise `PermissionError` because Excel locks the file. Display a warning in Streamlit before export.

**Detection (warning signs):**
- `BadZipFile` or `zipfile.BadZipFile` exception on `load_workbook()`
- File size of `.xlsx` is unusually small (under 1KB for a non-empty workbook)
- `PermissionError` on Windows when Excel has the file open

**Phase:** Phase 3 (Excel export). Build atomic writes from day one.

---

## Moderate Pitfalls

---

### Pitfall M1: 2FA / CAPTCHA Blocking Login Flow Indefinitely

**What goes wrong:** If LinkedIn triggers a CAPTCHA or 2FA challenge during the manual login window, `page.wait_for_url("**/feed/**", timeout=60000)` blocks for the full timeout (60s) and then raises `TimeoutError`. If no timeout is set, it blocks forever. The browser window stays open but the Streamlit UI is frozen with no feedback.

**Prevention:**
- Set a generous but finite timeout: `wait_for_url("**/feed/**", timeout=120_000)` (2 minutes)
- Catch `TimeoutError` explicitly and display a Streamlit message: "Login timed out. Complete 2FA in the browser and click 'Verify Login' to retry."
- Add a "check login status" button that calls `page.url` and reports whether the session is on `/feed/` or still on `/login/`
- Never call `wait_for_url` without a timeout in production code

**Phase:** Phase 1 (login flow).

---

### Pitfall M2: LinkedIn Jobs Search Selectors Are Different From Profile Selectors

**What goes wrong:** The jobs search result page (`/jobs/search/`) uses a completely different DOM structure than profile pages. Developers often build the profile scraper first, test it, and then assume the same patterns apply to jobs search. They do not. Job cards use different class names, pagination works differently (infinite scroll vs. page numbers), and the company name on a job card links to the company page, not a profile.

**Prevention:**
- Treat jobs scraping and profile scraping as two independent modules with completely separate selector sets
- Jobs search requires detecting infinite scroll and explicitly scrolling to load more results before extracting
- The "apply" button and job card structure vary by job type (Easy Apply vs. external) — extract company URL from the card's company link, not the apply button

**Phase:** Phase 2 (jobs scraper). Plan for a separate selector validation step for jobs vs. profiles.

---

### Pitfall M3: SQLite `UNIQUE` Constraint Missing — Silent Duplicate Accumulation

**What goes wrong:** Without `UNIQUE(url)` on the `leads` table, re-running a scrape on the same list of URLs inserts duplicate rows. The history view shows inflated counts. Excel exports contain duplicate leads. The user loses confidence in the data.

**Prevention:**
- Define schema as `url TEXT NOT NULL UNIQUE` from the start
- Use `INSERT OR IGNORE INTO leads ...` for all inserts — never bare `INSERT`
- Add a `SELECT COUNT(*) FROM leads WHERE url = ?` check before insert only if you need to detect and report a "skipped duplicate" vs. "new lead" distinction for the UI

**Phase:** Phase 1 (database setup). Schema mistakes require DB deletion to fix if caught late.

---

### Pitfall M4: Windows Path With Spaces — Playwright Profile Dir Failure

**What goes wrong:** `C:\Users\Usuario\` has no spaces here, but if `browser_profile/` is specified as a relative path and the working directory at runtime differs (e.g., Streamlit sets cwd to a temp directory), the profile directory is created in the wrong location. On Windows, relative paths in Playwright's `user_data_dir` resolve from the process cwd, not the script location.

**Prevention:**
- Always resolve the profile path to absolute using `pathlib`:
  ```python
  from pathlib import Path
  PROFILE_DIR = Path(__file__).parent / "browser_profile"
  PROFILE_DIR.mkdir(exist_ok=True)
  ```
- Use `str(PROFILE_DIR)` when passing to `launch_persistent_context(user_data_dir=...)`
- Same rule applies to `leads.db` path and Excel output path

**Phase:** Phase 1. Fix before any path is hardcoded.

---

### Pitfall M5: Streamlit Session State Race — Multiple Scrape Instances

**What goes wrong:** Streamlit reruns the entire script on every widget interaction. If a user clicks "Start Scrape" and then interacts with any other widget (e.g., checks a checkbox), Streamlit reruns the script. If the scrape is running in the main thread, this rerun either starts a second Playwright instance or crashes the first one by closing its browser context prematurely.

**Prevention:**
- Store a `scraping_in_progress: bool` flag in `st.session_state`
- Disable all other interactive widgets (using `disabled=scraping_in_progress`) while a scrape is running
- Use `st.session_state` to hold the Playwright browser instance across reruns — but be aware that `st.session_state` does not persist across Streamlit server restarts
- The safest pattern: run the scrape in a background thread, poll `st.session_state` for results, and use `st.rerun()` to update the UI when complete

**Phase:** Phase 2 (Streamlit integration with scraper).

---

### Pitfall M6: LinkedIn Rate Limiting on Job Search — 429 Responses Appear as Empty Pages

**What goes wrong:** LinkedIn does not always return HTTP 429 when rate-limiting. Instead, it redirects to an interstitial page or returns an empty jobs list. Playwright follows the redirect silently. The scraper sees a valid page with zero job cards and concludes "no results found," logging zero leads with no error.

**Prevention:**
- After fetching a jobs search page, check the result count: if `len(job_cards) == 0` AND this is the first page of results for a query that should have results, treat it as a rate-limit signal, not an empty result
- Add a check for LinkedIn interstitial/error pages: look for known error text like "Something went wrong" or "No results found"
- Implement exponential backoff: if two consecutive pages return empty, wait 30 seconds before retrying once

**Phase:** Phase 2 (jobs scraper).

---

## Minor Pitfalls

---

### Pitfall m1: No `.gitignore` — Session Cookies and PII Committed to Git

**What goes wrong:** `browser_profile/` contains LinkedIn session cookies in plaintext. `leads.db` contains names and companies. `*.xlsx` contains full lead exports. Without a `.gitignore`, a `git add .` commits all of this.

**Prevention:** Create `.gitignore` in Phase 1, Day 1 — before any other files exist:
```
browser_profile/
leads.db
*.xlsx
*.bak
venv/
__pycache__/
.env
```

**Phase:** Phase 0 / project setup. Zero tolerance — this must exist before first commit.

---

### Pitfall m2: 20-URL Limit Has No User Warning

**What goes wrong:** The `urls[:20]` slice silently truncates input. If a user pastes 50 URLs, 30 are silently dropped. The user believes all 50 were scraped.

**Prevention:**
- Count input URLs before slicing; if `len(urls) > 20`, display `st.warning("Input contains 50 URLs. Only the first 20 will be scraped this run.")`
- Consider offering a "queue" feature (process 20 now, save remaining for next run) as a Phase 3 enhancement

**Phase:** Phase 2 (Streamlit UI).

---

### Pitfall m3: Non-LinkedIn URLs Passed to Playwright

**What goes wrong:** A user pastes a Google search result URL or a company website URL by mistake. Playwright navigates to it, finds none of the expected selectors, and saves an empty lead row — or worse, triggers a security warning on the external site that is logged back to LinkedIn.

**Prevention:**
- Validate all input URLs before scraping: `assert "linkedin.com/" in url`
- Distinguish between profile URLs (`/in/`) and company URLs (`/company/`) — they require different selectors
- Display an inline error per invalid URL in the Streamlit UI rather than silently skipping

**Phase:** Phase 2.

---

### Pitfall m4: Chromium Version Mismatch After Playwright Upgrade

**What goes wrong:** Playwright pins a specific Chromium version per release. If `pip install --upgrade playwright` is run without running `playwright install chromium` afterward, the installed Chromium binary does not match the new Playwright version. This raises `BrowserType.launch: Executable doesn't exist at ...` or crashes with a protocol mismatch.

**Prevention:**
- Pin Playwright version in `requirements.txt`: `playwright==1.58.0`
- Document in project README: "After any `pip install playwright` update, run `playwright install chromium`"
- Never upgrade Playwright mid-project without explicitly testing the full scrape flow

**Phase:** Ongoing maintenance. Document this constraint in project setup notes.

---

### Pitfall m5: SQLite Schema Changes Require Manual DB Deletion

**What goes wrong:** If the `leads` table schema needs a new column (e.g., adding `company_linkedin_url` or `scraped_at`), `CREATE TABLE IF NOT EXISTS` does nothing — the table already exists with the old schema. The new column silently does not get added. Code that references the new column raises `OperationalError: table leads has no column named company_linkedin_url`.

**Prevention:**
- Use `ALTER TABLE leads ADD COLUMN IF NOT EXISTS company_linkedin_url TEXT` for additive migrations
- Write a `migrate_db()` function called at startup that applies `ALTER TABLE` statements idempotently
- Never rely on "delete the DB and start over" as the migration strategy once real data exists

**Phase:** Phase 1 (database). Build the migration stub early even if it is empty.

---

## Phase-Specific Warnings

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|---------------|------------|
| Browser setup / launch | Windows asyncio policy conflict (C5) | Add `WindowsSelectorEventLoopPolicy` guard before Playwright import |
| Login flow | 2FA/CAPTCHA hang (M1), session cookie path (M4) | Finite timeout, absolute path for `browser_profile/` |
| Session persistence | Mid-run expiry (C2) | Session health check before scrape loop |
| Profile scraper | Selector fragility (C3), bot detection (C4) | Fallback selectors, jittered delays, `AutomationControlled` flag removed |
| Jobs scraper | Different DOM from profiles (M2), silent rate limiting (M6) | Separate selector module, empty-result detection |
| Streamlit integration | Async/sync conflict (C1), multi-instance race (M5) | `sync_playwright()` only, `session_state` guard |
| Database setup | Missing UNIQUE constraint (M3), no migrations (m5) | Schema with `UNIQUE(url)`, `migrate_db()` function |
| Excel export | Corrupt file on crash (C6), Windows file lock (C6) | Atomic temp-file write, pre-export file-open warning |
| Project setup | No `.gitignore` (m1) | Create before first commit |
| URL input | Silent truncation (m2), non-LinkedIn URLs (m3) | Warning on >20, URL validation |

---

## Sources

- Confidence: MEDIUM — based on Playwright 1.x sync API documentation patterns, Python 3.13 Windows asyncio behavior, openpyxl write semantics, LinkedIn DOM volatility (well-documented in the scraping community), and direct analysis of project CONCERNS.md
- Project context: `.planning/PROJECT.md`, `.planning/codebase/CONCERNS.md`
- WebSearch unavailable during this research session — findings reflect training knowledge (cutoff Aug 2025). Recommend validating C4 (bot detection signals) and C5 (Windows asyncio policy) against current Playwright docs before Phase 1 implementation.
- Playwright official docs: https://playwright.dev/python/docs/intro
- Playwright sync API reference: https://playwright.dev/python/docs/api/class-playwright
- Python Windows asyncio: https://docs.python.org/3/library/asyncio-platforms.html#windows
