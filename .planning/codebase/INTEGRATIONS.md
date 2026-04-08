# External Integrations

**Analysis Date:** 2026-04-07

## APIs & External Services

**Web Scraping Target:**
- LinkedIn (linkedin.com) - Source of lead data (name, role, company, location, profile URL)
  - SDK/Client: `playwright 1.58.0` - controls Chromium to navigate LinkedIn pages
  - Auth: Manual browser login (no API key, no OAuth token, no headless credentials)
  - No LinkedIn API or third-party data provider (e.g., Apollo) is used
  - Access pattern: Browser automation mimicking human navigation with 4s inter-profile delay

## Data Storage

**Databases:**
- SQLite - Local file-based relational database for lead history
  - Client: Python stdlib `sqlite3` module (no ORM)
  - Implementation: `database.py`
  - Connection: Local `.db` file path (hardcoded or configurable in `database.py`)
  - No remote database; all data stays on local machine

**File Storage:**
- Local filesystem - Excel exports written as `.xlsx` files
  - Implementation: `excel_writer.py`
  - Library: `openpyxl 3.1.5`
  - Format: VALUE-branded spreadsheet (background color `#1B2A4A`)
  - Write strategy: Incremental append (existing data not overwritten)

**Caching:**
- None detected

## Authentication & Identity

**Auth Provider:**
- None - no authentication system for the Streamlit app itself
- LinkedIn access relies entirely on manual user login in the Playwright-controlled browser
  - Session persistence: Playwright browser context storage state (cookies/local storage saved to disk)
  - No credentials are stored programmatically; no `.env` secrets required

## Monitoring & Observability

**Error Tracking:**
- None detected

**Logs:**
- Python `print` / Streamlit UI feedback only (no structured logging framework detected)

## CI/CD & Deployment

**Hosting:**
- Local only - Streamlit serves on `localhost` (default port 8501)
- No cloud deployment detected

**CI Pipeline:**
- None detected

## Environment Configuration

**Required env vars:**
- None - the project explicitly avoids API keys (CLAUDE.md: "Sem Apollo, sem API keys")

**Secrets location:**
- No secrets file present
- LinkedIn session state managed by Playwright browser context (browser profile/storage on local disk)

## Webhooks & Callbacks

**Incoming:**
- None

**Outgoing:**
- None

## Browser Automation Details

**Driver:**
- Playwright bundled driver at `venv/Lib/site-packages/playwright/driver/`
- Includes `node.exe` (Node.js runtime that powers the Playwright protocol bridge)
- Browser: Chromium (installed via `playwright install chromium`)

**Anti-detection measures:**
- 4-second delay between profile requests
- Manual login (avoids automated credential submission)
- Maximum 20 URLs per run (limits session exposure)

---

*Integration audit: 2026-04-07*
