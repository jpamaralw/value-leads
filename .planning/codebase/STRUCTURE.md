# Codebase Structure

**Analysis Date:** 2026-04-07

## Directory Layout

```
value-leads/
├── app.py                  # Streamlit UI — main entry point
├── scraper.py              # Playwright scraping logic
├── database.py             # SQLite persistence helpers
├── excel_writer.py         # openpyxl Excel export
├── leads.db                # SQLite database (created on first run, gitignored)
├── leads.xlsx              # Exported Excel file (created on export, gitignored)
├── browser_profile/        # Playwright persistent user data dir (gitignored)
├── CLAUDE.md               # Project spec and rules
├── requirements.txt        # Python dependencies (to be created)
├── .planning/
│   └── codebase/           # GSD architecture docs
└── venv/                   # Local Python 3.13 virtual environment (gitignored)
```

## Directory Purposes

**Root (`/`):**
- Purpose: All application source files live directly at root — no src/ subdirectory
- Contains: Four Python modules (`app.py`, `scraper.py`, `database.py`, `excel_writer.py`)
- Key files: `app.py` is the sole entry point

**`browser_profile/`:**
- Purpose: Playwright stores Chromium cookies, local storage, and session data here
- Contains: Browser profile data managed entirely by Playwright
- Generated: Yes — created automatically on first `scraper.py` run
- Committed: No — must be in `.gitignore` (contains LinkedIn session cookies)

**`.planning/codebase/`:**
- Purpose: GSD architecture and planning documents
- Contains: ARCHITECTURE.md, STRUCTURE.md, and any future analysis docs
- Generated: Yes — by GSD tooling
- Committed: Yes

**`venv/`:**
- Purpose: Isolated Python 3.13 virtual environment with all dependencies installed
- Contains: `playwright 1.58.0`, `streamlit 1.56.0`, `openpyxl 3.1.5`
- Generated: Yes
- Committed: No — must be in `.gitignore`

## Key File Locations

**Entry Points:**
- `app.py`: Run with `streamlit run app.py`; the only file a user executes

**Configuration:**
- `CLAUDE.md`: Project rules, stack, and constraints
- `venv/pyvenv.cfg`: Python 3.13 venv config

**Core Logic:**
- `scraper.py`: All Playwright automation, session handling, per-profile data extraction
- `database.py`: All SQLite reads and writes
- `excel_writer.py`: All openpyxl formatting and incremental export

**Runtime Artifacts:**
- `leads.db`: SQLite database file, auto-created by `database.py` on first insert
- `leads.xlsx`: Excel output, written by `excel_writer.py` on export action
- `browser_profile/`: Persistent Playwright browser profile, auto-created by `scraper.py`

## Naming Conventions

**Files:**
- `snake_case.py` for all Python modules
- Single word or two-word names: `app.py`, `scraper.py`, `database.py`, `excel_writer.py`

**Functions:**
- `snake_case` — e.g., `save_lead()`, `get_all_leads()`, `export_to_excel()`

**Variables:**
- `snake_case` — e.g., `profile_url`, `job_title`, `browser_profile_path`

**Database:**
- Table name: `leads` (singular noun)
- Column names: `snake_case` — e.g., `full_name`, `job_title`, `company`, `location`, `url`

**Excel:**
- Output filename: `leads.xlsx`
- Sheet name: `Leads`

## Where to Add New Code

**New scraping field (e.g., add phone number extraction):**
- Extraction logic: `scraper.py` — add selector inside the per-profile extraction block
- Storage: `database.py` — add column to `leads` table schema and update insert/select helpers
- Display: `app.py` — add column to results dataframe display
- Export: `excel_writer.py` — add column header and cell mapping

**New UI page or section:**
- Add directly in `app.py` using Streamlit tabs (`st.tabs`) or conditional sections

**New export format (e.g., CSV):**
- Create a new file at root: e.g., `csv_writer.py`, following the same pattern as `excel_writer.py`
- Wire into `app.py` alongside the existing Excel export button

**Shared utilities (e.g., URL normalization):**
- Add as a top-level function in the most relevant module (`scraper.py` for URL handling)
- Only create a `utils.py` if helpers are needed by three or more modules

## Special Directories

**`browser_profile/`:**
- Purpose: Playwright Chromium persistent context — stores LinkedIn login session
- Generated: Yes, by Playwright on first run
- Committed: No

**`venv/`:**
- Purpose: Python virtual environment
- Generated: Yes, by `python -m venv venv`
- Committed: No

**`.planning/`:**
- Purpose: GSD planning and architecture documents
- Generated: Yes, by GSD tooling
- Committed: Yes

---

*Structure analysis: 2026-04-07*
