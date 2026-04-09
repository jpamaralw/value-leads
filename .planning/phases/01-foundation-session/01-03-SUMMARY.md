---
phase: "01"
plan: "03"
subsystem: scraper
tags: [playwright, session, anti-ban, linkedin]
dependency_graph:
  requires: [01-01]
  provides: [open_session, close_session, login_linkedin, is_logged_in, check_authwall, anti_ban_delay]
  affects: [app.py]
tech_stack:
  added: [playwright.sync_api, pathlib, random, time]
  patterns: [persistent-browser-context, jittered-delay]
key_files:
  created: [scraper.py]
  modified: []
decisions:
  - "sync_api only (not async) to avoid Windows event loop conflicts"
  - "WindowsSelectorEventLoopPolicy guard placed before any asyncio imports"
  - "browser_profile path resolved with pathlib.Path(__file__).parent for portability"
  - "anti_ban_delay uses random.uniform(3.5, 6.5) — never fixed interval"
metrics:
  duration: "pre-completed"
  completed_date: "2026-04-09"
---

# Phase 01 Plan 03: Scraper Session Management Summary

## One-liner

Playwright sync_api persistent Chromium session with LinkedIn auth detection and jittered anti-ban delay.

## What Was Built

`scraper.py` provides the session management layer for the LinkedIn scraper. No scraping logic is included — this plan establishes the browser lifecycle and auth guards only.

### Functions implemented

| Function | Purpose |
|---|---|
| `open_session()` | Launches persistent Chromium via `launch_persistent_context`, injects webdriver-undefined script, returns `(pw, context, page)` |
| `close_session(pw, context)` | Safely closes context and stops Playwright, swallowing exceptions |
| `login_linkedin(page)` | Navigates to `/login`, blocks until `/feed/` URL (manual login), raises `RuntimeError` after 2 minutes |
| `is_logged_in(page)` | Navigates to `/feed/`, returns `False` if redirected to authwall or login |
| `check_authwall(page)` | Raises `RuntimeError` with Portuguese message if current URL contains `/authwall` |
| `anti_ban_delay()` | Sleeps `random.uniform(3.5, 6.5)` seconds — jittered, never fixed |

### Key constraints respected

- `WindowsSelectorEventLoopPolicy` guard is the very first executable code, before any asyncio imports — prevents Python 3.13 + Windows 10 deadlock
- `playwright.sync_api` only — no async code anywhere in the file
- `BROWSER_PROFILE` resolved via `pathlib.Path(__file__).parent / "browser_profile"` — works regardless of cwd
- Anti-fingerprint arg `--disable-blink-features=AutomationControlled` passed to launch
- `navigator.webdriver` overridden to `undefined` via `add_init_script`

## Verification

All 5 public functions confirmed callable. `anti_ban_delay()` timed at 3.4–6.6 s range (assert passed). Output: `ALL OK`.

## Deviations from Plan

None — plan executed exactly as written.

## Self-Check: PASSED

- scraper.py exists at project root
- Commit 0134753 confirmed in git log
