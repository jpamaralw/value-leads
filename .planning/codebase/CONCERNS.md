# CONCERNS.md — Technical Risks & Debt

## Anti-bot / LinkedIn Ban Risks

- **Session staleness** — Persistent context in `browser_profile/` can expire; no re-login detection
- **Uniform delays** — Fixed 4s delay is predictable; LinkedIn fingerprints timing patterns
- **Browser fingerprinting** — Playwright's default user-agent/viewport may be flagged
- **No retry logic** — A single blocked request silently returns empty data

## CSS Selector Fragility

- **LinkedIn DOM changes without notice** — Selectors like `.text-body-medium.break-words` break on any redesign
- **No fallback selectors** — If primary selector fails, field returns empty string silently
- **No validation** — Scraped data is never checked for plausibility before saving

## Manual Login Flow Risks

- **No timeout handling** — `wait_for_url("**/feed/**")` can hang indefinitely
- **2FA not handled** — If LinkedIn triggers 2FA, the flow blocks silently
- **Requires desktop environment** — Browser window must be visible; headless=False is mandatory
- **No session health check** — No way to detect mid-run session expiry

## Windows-Specific Concerns

- **Path handling** — `browser_profile/` is relative; on Windows absolute paths are safer
- **Playwright install path** — `C:\Users\Usuario\AppData\Local\ms-playwright\` may cause issues if username has spaces
- **venv activation** — `venv\Scripts\activate` differs from Unix; scripts must account for this

## Excel Incremental Write Safety

- **Corrupt file on interrupted write** — openpyxl writes are not atomic; crash mid-write can corrupt file
- **No backup before append** — Existing data can be lost if load_workbook fails on a corrupt file
- **No deduplication in Excel** — Same URL can appear twice if saved to DB and exported separately

## SQLite Integrity

- **URL uniqueness** — Without `UNIQUE` constraint on `url`, duplicate leads can accumulate
- **No migration strategy** — Schema changes require manual DB deletion
- **No WAL mode** — Default journal mode; fine for single user but worth noting

## Missing Enforcement

- **20-URL limit** — The `urls[:20]` slice is the only enforcement; no warning to user if input exceeds 20
- **No URL validation** — Non-LinkedIn URLs or malformed URLs passed directly to Playwright

## Test Coverage

- **No tests exist** — Zero test files; all functionality is manual-only
- **No mock for Playwright** — Testing requires a real browser session

## Security

- **Session cookies on disk** — `browser_profile/` stores LinkedIn session cookies in plaintext
- **No `.gitignore`** — `browser_profile/`, `leads.db`, `*.xlsx`, `venv/` should all be gitignored
- **SQLite file contains PII** — Lead data (names, companies) stored unencrypted

---
*Mapped during project initialization — pre-implementation*
