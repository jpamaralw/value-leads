---
phase: "01"
plan: "02"
subsystem: database
tags: [sqlite, schema, migration, dedup]
dependency_graph:
  requires: ["01-01"]
  provides: ["database.py", "leads schema", "save_lead", "count_leads"]
  affects: ["app.py", "scraper.py", "excel_writer.py"]
tech_stack:
  added: []
  patterns: ["INSERT OR IGNORE for silent dedup", "PRAGMA table_info for safe migration"]
key_files:
  created: ["database.py"]
  modified: []
decisions:
  - "DB_PATH uses pathlib.Path(__file__).parent to avoid Windows cwd mismatch"
  - "migrate_db() is idempotent — safe to call on every startup without guards"
metrics:
  duration: "< 5 minutes"
  completed_date: "2026-04-09"
  tasks_completed: 2
  files_changed: 1
---

# Phase 1 Plan 2: Database Schema Summary

SQLite schema for leads with safe idempotent migration and silent duplicate skipping via INSERT OR IGNORE on url_perfil UNIQUE constraint.

## Tasks Completed

| Task | Description | Commit | Files |
|------|-------------|--------|-------|
| 1 | Create database.py | 3bc2852 | database.py |
| 2 | Verify database operations (inline) | 3bc2852 | — |

## Decisions Made

- `DB_PATH = pathlib.Path(__file__).parent / "leads.db"` — anchors DB to module directory, not cwd (critical on Windows where Streamlit changes cwd)
- `migrate_db()` checks `PRAGMA table_info` before each `ALTER TABLE` — calling it twice raises no exception (STR-03 idempotency confirmed)
- `INSERT OR IGNORE` on `url_perfil UNIQUE` — duplicate URLs silently dropped, `save_lead()` returns `False` to caller (STR-02)

## Deviations from Plan

None — plan executed exactly as written. Inline verification returned `ALL OK`.

## Known Stubs

None.

## Threat Flags

None — no new network endpoints or auth paths introduced. SQLite file is local-only.

## Self-Check: PASSED

- `database.py` exists at `C:/Users/Usuario/value-leads/database.py`
- Commit `3bc2852` exists in git log
- Inline verification returned `ALL OK` (init, migrate x2, insert, dedup, count all passed)
