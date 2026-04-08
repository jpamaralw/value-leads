# Architecture

**Analysis Date:** 2026-04-07

## Pattern Overview

**Overall:** Layered pipeline with UI orchestration

**Key Characteristics:**
- Single-user desktop tool — no server, no auth layer beyond LinkedIn's own login
- Streamlit app (`app.py`) acts as the orchestration layer, directly calling scraper and export utilities
- Data flows one direction: LinkedIn pages → scraper → SQLite → Excel export
- Persistent browser session (Playwright user data dir) removes the need for programmatic login

## Layers

**UI Layer:**
- Purpose: Accepts URLs from user, triggers scraping run, displays results, exposes export action
- Location: `app.py`
- Contains: Streamlit widgets, session state, progress feedback, result table display
- Depends on: `scraper.py`, `database.py`, `excel_writer.py`
- Used by: End user directly via `streamlit run app.py`

**Scraping Layer:**
- Purpose: Browser automation against LinkedIn profile pages; extracts structured lead data
- Location: `scraper.py`
- Contains: Playwright page launch, manual-login session persistence, per-profile extraction logic, anti-ban delay
- Depends on: Playwright, persistent browser profile on disk
- Used by: `app.py`

**Persistence Layer:**
- Purpose: Store and query leads across sessions; prevents duplicate processing
- Location: `database.py`
- Contains: SQLite connection, table creation, insert/select/dedup helpers
- Depends on: Python `sqlite3` stdlib
- Used by: `app.py`, `scraper.py`

**Export Layer:**
- Purpose: Produce a formatted `.xlsx` file in VALUE brand style (dark navy `#1B2A4A`)
- Location: `excel_writer.py`
- Contains: openpyxl workbook construction, column styling, incremental write logic (existing rows are preserved)
- Depends on: `openpyxl`, `database.py` (reads all leads to write)
- Used by: `app.py`

## Data Flow

**Scraping Run:**

1. User pastes up to 20 LinkedIn profile URLs into the Streamlit UI (`app.py`)
2. `app.py` calls `scraper.py` for each URL, up to the 20-URL limit
3. `scraper.py` opens the URL in a persistent Playwright browser, waits 4 seconds between profiles, and extracts: name, job title, company, location, profile URL
4. Extracted lead dict is passed back to `app.py`
5. `app.py` calls `database.py` to persist the lead to SQLite
6. UI refreshes to show accumulated results

**Export Run:**

1. User clicks export in Streamlit UI
2. `app.py` calls `excel_writer.py`
3. `excel_writer.py` reads all leads from `database.py` and writes/appends to `leads.xlsx`
4. File is made available for download via Streamlit's `st.download_button`

**State Management:**
- Persistent state: SQLite database file (e.g., `leads.db`) on local disk
- Session state: Streamlit `st.session_state` for in-progress run feedback
- Browser state: Playwright user data directory on disk for LinkedIn session cookies

## Key Abstractions

**Lead Record:**
- Purpose: The core data unit flowing through the system
- Fields: `name`, `title`, `company`, `location`, `url`
- Represented as a Python dict or simple dataclass passed between layers

**Persistent Browser Session:**
- Purpose: Avoid programmatic LinkedIn login (which would trigger detection)
- Implementation: Playwright launched with a `user_data_dir` pointing to a local path so cookies and storage persist between runs
- Files: `scraper.py`, browser profile directory (e.g., `browser_profile/`)

**Incremental Excel:**
- Purpose: Append new leads to an existing `.xlsx` without wiping previous exports
- Implementation: `excel_writer.py` loads the existing file if present before writing, preserving all prior rows

## Entry Points

**Streamlit App:**
- Location: `app.py`
- Triggers: `streamlit run app.py` from terminal inside activated venv
- Responsibilities: Full UI orchestration — URL input, run control, result display, export trigger

**First-Time Browser Login:**
- Location: `scraper.py` (manual step)
- Triggers: First run or when LinkedIn session expires
- Responsibilities: Opens a visible Playwright browser for the user to log in manually; subsequent runs reuse the saved session

## Error Handling

**Strategy:** Fail-per-URL, continue batch

**Patterns:**
- Each URL is scraped in a try/except block; failed URLs are logged to the UI without stopping the rest of the batch
- If a lead already exists in SQLite (dedup by URL), `database.py` skips the insert silently
- Excel export does not overwrite; if `leads.xlsx` is locked or unwritable, an error message is shown in the UI

## Cross-Cutting Concerns

**Logging:** `print()` statements and Streamlit `st.warning()`/`st.error()` for user-visible feedback; no file-based logging
**Validation:** URL list is trimmed and de-duplicated before the scraping loop; max 20 URLs enforced in `app.py`
**Authentication:** No programmatic auth. LinkedIn login is performed manually by the user in a visible browser window on first use.

---

*Architecture analysis: 2026-04-07*
