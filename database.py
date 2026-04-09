"""SQLite persistence for leads."""
import sqlite3
from datetime import datetime
import pathlib

DB_PATH = str(pathlib.Path(__file__).parent / "leads.db")


def init_db():
    """Create leads table if it does not exist."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            nome        TEXT,
            cargo       TEXT,
            empresa     TEXT,
            localizacao TEXT,
            url_perfil  TEXT UNIQUE,
            url_empresa TEXT,
            cnpj        TEXT,
            fonte       TEXT,
            scraped_at  TEXT
        )
    """)
    conn.commit()
    conn.close()


def migrate_db():
    """Add missing columns to existing schema — safe to run on every startup."""
    conn = sqlite3.connect(DB_PATH)
    existing = {row[1] for row in conn.execute("PRAGMA table_info(leads)")}
    additions = {
        "url_empresa": "TEXT",
        "cnpj":        "TEXT",
        "fonte":       "TEXT",
    }
    for col, col_type in additions.items():
        if col not in existing:
            conn.execute(f"ALTER TABLE leads ADD COLUMN {col} {col_type}")
    conn.commit()
    conn.close()


def save_lead(lead: dict) -> bool:
    """Insert lead. Returns True if inserted, False if duplicate."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute(
        """INSERT OR IGNORE INTO leads
           (nome, cargo, empresa, localizacao, url_perfil,
            url_empresa, cnpj, fonte, scraped_at)
           VALUES (:nome, :cargo, :empresa, :localizacao, :url_perfil,
                   :url_empresa, :cnpj, :fonte, :scraped_at)""",
        {**lead, "scraped_at": lead.get("scraped_at", datetime.now().isoformat())},
    )
    conn.commit()
    inserted = cur.rowcount > 0
    conn.close()
    return inserted


def count_leads() -> int:
    """Return total number of leads in the database."""
    conn = sqlite3.connect(DB_PATH)
    count = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
    conn.close()
    return count
