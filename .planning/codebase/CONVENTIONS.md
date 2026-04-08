# Coding Conventions

**Analysis Date:** 2026-04-07

> Greenfield project. Conventions are prescriptive for this codebase, derived from the CLAUDE.md spec and standard Python best practices for the stack in use (Python 3.13, Playwright async, Streamlit, SQLite, openpyxl).

## Naming Patterns

**Files:**
- `snake_case.py` for all modules — e.g., `scraper.py`, `database.py`, `excel_writer.py`, `app.py`
- One responsibility per file; names must match the module's domain exactly

**Functions:**
- `snake_case` for all functions and methods — e.g., `scrape_profile()`, `save_lead()`, `export_excel()`
- Async functions prefix with no special marker; the `async def` keyword is sufficient signal
- Boolean-returning functions use `is_` or `has_` prefix — e.g., `is_logged_in()`, `has_session()`

**Variables:**
- `snake_case` for all local and module-level variables
- Constants are `UPPER_SNAKE_CASE` — e.g., `DELAY_SECONDS = 4`, `MAX_URLS = 20`, `BRAND_COLOR = "#1B2A4A"`
- Loop iterables use descriptive names — e.g., `for url in urls:`, not `for u in urls:`

**Classes:**
- `PascalCase` for all class names — e.g., `LeadScraper`, `DatabaseManager`, `ExcelWriter`
- Dataclasses preferred over plain dicts for structured lead data

**Database:**
- Table names `snake_case`, singular — e.g., `lead`, `session`
- Column names `snake_case` — e.g., `full_name`, `job_title`, `company_name`, `location`, `profile_url`, `scraped_at`

## Code Style

**Formatting:**
- Use `black` formatter; default line length 88
- Use `isort` for import sorting with `profile = "black"` setting

**Linting:**
- Use `ruff` for fast lint checks
- Target Python 3.13 (`target-version = "py313"` in config)

**Type Hints:**
- Required on all function signatures (parameters and return types)
- Use built-in generics: `list[str]`, `dict[str, str]`, `tuple[str, ...]` (not `List`, `Dict` from `typing`)
- Use `str | None` union syntax (not `Optional[str]`)
- Dataclass fields must be annotated

**Docstrings:**
- Required on all public functions and classes
- Use Google style:
```python
def scrape_profile(url: str) -> dict[str, str]:
    """Scrape a single LinkedIn profile.

    Args:
        url: Full LinkedIn profile URL.

    Returns:
        Dict with keys: full_name, job_title, company_name, location, profile_url.

    Raises:
        PlaywrightTimeoutError: If page load exceeds timeout.
    """
```

## Import Organization

**Order (enforced by isort):**
1. Standard library — `import asyncio`, `import sqlite3`, `from pathlib import Path`
2. Third-party — `from playwright.async_api import async_playwright`, `import streamlit as st`, `import pandas as pd`
3. Local application — `from database import DatabaseManager`, `from excel_writer import ExcelWriter`

**Aliases:**
- `import pandas as pd` — standard alias, always use this
- `import streamlit as st` — standard alias, always use this
- No other aliases; import by full name

## Error Handling

**Strategy:** Catch specific exceptions; never use bare `except:`.

**Patterns:**
- Playwright operations wrapped in `try/except` with `PlaywrightTimeoutError` and `PlaywrightError` caught separately
- Database operations wrapped to catch `sqlite3.Error`
- Scraper errors log the failing URL and continue to the next — do not abort the full batch
- Streamlit layer catches top-level errors and displays them via `st.error()`, never raising unhandled exceptions to the UI

```python
# Correct pattern for scraper
try:
    lead = await scrape_profile(url)
except PlaywrightTimeoutError:
    st.warning(f"Timeout scraping {url} — skipping")
    continue
except Exception as exc:
    st.error(f"Unexpected error on {url}: {exc}")
    continue
```

**Anti-ban delay:**
- `await asyncio.sleep(DELAY_SECONDS)` (4 seconds) called after every profile fetch — never omit this
- `DELAY_SECONDS = 4` defined as a module-level constant in `scraper.py`

**URL limit enforcement:**
- `MAX_URLS = 20` enforced at the start of any scrape batch with a hard slice: `urls = urls[:MAX_URLS]`

## Logging

**Framework:** Python standard `logging` module; not `print()` except in Streamlit UI layer.

**Patterns:**
- One logger per module: `logger = logging.getLogger(__name__)`
- Streamlit UI uses `st.info()`, `st.warning()`, `st.error()`, `st.success()` for user-visible messages
- Backend modules use `logger.info()`, `logger.warning()`, `logger.error()`
- Log scraping progress at INFO level: URL being scraped, result count, errors

## Comments

**When to Comment:**
- Non-obvious business rules must have inline comments — e.g., the 4s delay, the 20-URL cap, incremental Excel behavior
- Playwright selectors that are fragile get a comment explaining what they target on the page
- No comments restating what the code already says clearly

**Example:**
```python
await asyncio.sleep(DELAY_SECONDS)  # Anti-ban: LinkedIn rate-limits rapid profile fetches
```

## Function Design

**Size:** Functions do one thing; if a function exceeds ~30 lines, split it.

**Parameters:** Prefer explicit keyword arguments for functions with more than 2 params.

**Return Values:**
- Scraper returns `dict[str, str]` per lead with fixed keys: `full_name`, `job_title`, `company_name`, `location`, `profile_url`
- Database functions return `int` (rows affected) or `list[dict]` for queries
- Never return `None` silently on error — raise or return an empty container with a logged warning

## Module Design

**Exports:**
- Each module exposes a single primary class or a small set of related functions
- No `__all__` needed given small module count; keep module APIs minimal

**Barrel Files:** Not used — import directly from the source module.

**Module responsibilities (fixed):**
- `scraper.py` — Playwright browser management, LinkedIn login session, profile extraction
- `database.py` — SQLite connection, schema creation, lead insert/query
- `excel_writer.py` — openpyxl workbook creation, VALUE brand formatting (`#1B2A4A`), incremental write
- `app.py` — Streamlit UI only; orchestrates calls to other modules, no business logic

---

*Convention analysis: 2026-04-07*
