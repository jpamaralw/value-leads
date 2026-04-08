# TESTING.md — Test Structure & Practices

## Status

No tests exist yet. This document defines the recommended testing approach for the project.

## Framework

- **pytest** — primary test runner
- **pytest-asyncio** — for async Playwright tests
- **unittest.mock / AsyncMock** — mock Playwright browser context

Install:
```bash
pip install pytest pytest-asyncio
```

## Directory Structure

```
tests/
├── __init__.py
├── test_database.py       # SQLite CRUD tests
├── test_excel_writer.py   # Excel write/append tests
├── test_scraper.py        # Scraper logic (mocked Playwright)
└── conftest.py            # Shared fixtures
```

## Fixtures (conftest.py)

```python
import pytest
from pathlib import Path

@pytest.fixture
def tmp_db(tmp_path):
    """Isolated SQLite DB per test."""
    import database
    original = database.DB_PATH
    database.DB_PATH = str(tmp_path / "test_leads.db")
    database.init_db()
    yield database.DB_PATH
    database.DB_PATH = original

@pytest.fixture
def tmp_excel(tmp_path):
    """Temp path for Excel output."""
    return str(tmp_path / "test_leads.xlsx")
```

## Database Tests (test_database.py)

```python
def test_save_and_retrieve(tmp_db):
    from database import save_leads, get_all_leads
    leads = [{"nome": "Ana", "cargo": "CEO", "empresa": "Acme",
              "localizacao": "SP", "url": "https://linkedin.com/in/ana"}]
    saved = save_leads(leads)
    assert saved == 1
    all_leads = get_all_leads()
    assert len(all_leads) == 1
    assert all_leads[0]["nome"] == "Ana"

def test_duplicate_url_ignored(tmp_db):
    from database import save_leads
    lead = [{"nome": "Ana", "url": "https://linkedin.com/in/ana"}]
    assert save_leads(lead) == 1
    assert save_leads(lead) == 0  # duplicate ignored
```

## Excel Tests (test_excel_writer.py)

```python
def test_creates_new_file(tmp_excel):
    from excel_writer import export_to_excel
    leads = [{"nome": "Ana", "cargo": "CEO", "empresa": "Acme",
              "localizacao": "SP", "url": "https://linkedin.com/in/ana",
              "scraped_at": "2026-01-01 10:00"}]
    path = export_to_excel(leads, tmp_excel)
    assert Path(path).exists()

def test_incremental_append(tmp_excel):
    from excel_writer import export_to_excel
    from openpyxl import load_workbook
    leads1 = [{"nome": "Ana", "url": "u1", "cargo": "", "empresa": "", "localizacao": "", "scraped_at": ""}]
    leads2 = [{"nome": "Bruno", "url": "u2", "cargo": "", "empresa": "", "localizacao": "", "scraped_at": ""}]
    export_to_excel(leads1, tmp_excel)
    export_to_excel(leads2, tmp_excel)
    wb = load_workbook(tmp_excel)
    ws = wb.active
    assert ws.max_row == 3  # header + 2 rows
```

## Scraper Tests (test_scraper.py)

```python
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

@pytest.mark.asyncio
async def test_scrape_returns_fields():
    mock_page = AsyncMock()
    mock_page.goto = AsyncMock()
    mock_page.wait_for_timeout = AsyncMock()
    mock_page.locator.return_value.first.inner_text = AsyncMock(return_value="Ana Silva")

    # Patch playwright context
    with patch("scraper.async_playwright") as mock_pw:
        # ... setup mock context
        pass  # Expand as scraper.py is implemented
```

## Coverage

Run with:
```bash
pytest tests/ -v --tb=short
```

Target coverage areas:
- `database.py` — 90%+ (pure logic, easy to test)
- `excel_writer.py` — 80%+ (file I/O, use tmp_path)
- `scraper.py` — 40%+ (Playwright hard to mock fully)
- `app.py` — manual testing only (Streamlit UI)

## Notes

- Never test against real LinkedIn (network calls in tests)
- Always use `tmp_path` fixtures to avoid polluting real DB/Excel files
- Playwright tests require `@pytest.mark.asyncio` decorator

---
*Defined during project initialization — pre-implementation*
