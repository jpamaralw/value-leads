# Technology Stack

**Analysis Date:** 2026-04-07

## Languages

**Primary:**
- Python 3.13.7 - All application code (scraper, UI, data layer, export)

## Runtime

**Environment:**
- CPython 3.13.7 (installed at `C:\Users\Usuario\AppData\Local\Programs\Python\Python313`)

**Package Manager:**
- pip 25.2
- Lockfile: Not present - dependencies tracked via `venv/` only

**Virtual Environment:**
- Location: `venv/`
- Created with: `python -m venv`
- Config: `venv/pyvenv.cfg`

## Frameworks

**Core UI:**
- Streamlit 1.56.0 - Web-based data app interface for scraper controls and lead display
  - Entry point: `app.py`
  - Served via: `streamlit.exe` in `venv/Scripts/`

**Browser Automation:**
- Playwright 1.58.0 (Microsoft) - Chromium browser control for LinkedIn scraping
  - Both sync and async APIs available: `playwright/sync_api`, `playwright/async_api`
  - Bundled browser driver: `venv/Lib/site-packages/playwright/driver/` (includes `node.exe`)
  - Entry point: `scraper.py`

**Testing:**
- Not detected

**Build/Dev:**
- watchdog 6.0.0 - File system monitoring (used by Streamlit hot-reload)
- colorama 0.4.6 - Cross-platform terminal color support (Windows)

## Key Dependencies

**Critical:**
- `playwright 1.58.0` - Core scraping engine; drives Chromium to navigate LinkedIn profiles
- `streamlit 1.56.0` - Entire UI layer; without it there is no user interface
- `openpyxl 3.1.5` - Excel file read/write for VALUE-formatted `.xlsx` export (`excel_writer.py`)
- `pandas 3.0.2` - DataFrame manipulation for lead data handling
- `sqlite3` - Built-in Python stdlib; used directly for persistent lead storage (`database.py`)

**Infrastructure:**
- `numpy 2.4.4` - Numeric dependency of pandas
- `pyarrow 23.0.1` - Columnar data backend for pandas/Streamlit
- `altair 6.0.0` - Declarative charting used internally by Streamlit
- `pydeck 0.9.1` - Map rendering used internally by Streamlit
- `tornado 6.5.5` - HTTP server backing Streamlit's web layer
- `requests 2.33.1` - HTTP client (available; used by Streamlit internals)
- `certifi 2026.2.25` - TLS certificate bundle for HTTPS requests
- `tenacity 9.1.4` - Retry logic library (available for anti-ban retry patterns)
- `jinja2 3.1.6` - Templating (Streamlit dependency)
- `click 8.3.2` - CLI argument parsing (Streamlit CLI)
- `pillow 12.2.0` - Image processing (Streamlit image display)
- `gitpython 3.1.46` - Git integration (Streamlit telemetry)
- `protobuf 7.34.1` - Serialization (Streamlit internal protocol)
- `jsonschema 4.26.0` - JSON validation
- `packaging 26.0` - Version parsing utilities
- `et_xmlfile 2.0.0` - Low-level XML writer (openpyxl dependency)
- `narwhals 2.19.0` - DataFrame interoperability layer (Streamlit/Altair)
- `tzdata 2026.1` - Timezone database for pandas datetime handling
- `python_dateutil 2.9.0.post0` - Date parsing utilities
- `blinker 1.9.0` - Signal/event dispatching (Streamlit internals)
- `cachetools 7.0.5` - Memoization utilities
- `greenlet 3.3.2` - Coroutine support (SQLAlchemy/greenlet dependency, indirect)
- `pyee 13.0.1` - Python port of Node.js EventEmitter (Playwright dependency)
- `six 1.17.0` - Python 2/3 compatibility shim
- `toml 0.10.2` - TOML config parsing (Streamlit config)
- `typing_extensions 4.15.0` - Backported type hints

## Configuration

**Environment:**
- No `.env` file detected
- No API keys required (design constraint - see CLAUDE.md)
- LinkedIn login is performed manually in the launched browser; session state is persisted via Playwright's browser context storage

**Runtime config:**
- Streamlit config: `~/.streamlit/config.toml` (default location, not committed)
- No `pyproject.toml`, `setup.cfg`, or `requirements.txt` present in project root

**Build:**
- No build step; run directly with `streamlit run app.py`

## Platform Requirements

**Development:**
- Windows 10+ (venv built on Windows; `venv/Scripts/` uses `.exe` and `.bat`)
- Python 3.13.7
- Chromium browser (bundled with Playwright driver at `venv/Lib/site-packages/playwright/driver/`)

**Production:**
- No separate deployment target; runs locally on developer machine
- LinkedIn scraping operates within active browser session (manual login required each session or via persisted Playwright storage state)

## Execution Constraints (from CLAUDE.md)

- 4-second delay between profile fetches (anti-ban)
- Maximum 20 URLs per execution run
- Excel export is incremental (existing data preserved)

---

*Stack analysis: 2026-04-07*
