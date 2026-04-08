# Feature Landscape

**Domain:** LinkedIn lead scraping / B2B prospecting tool (Brazilian market, CFO/Controller job openings)
**Researched:** 2026-04-07
**Confidence:** MEDIUM (based on project context analysis + ecosystem knowledge; WebSearch unavailable)

---

## Research Basis

VALUE's specific workflow is two-phase:
1. **Job posting scrape** — find companies hiring CFO/Controller/Assistente Financeiro on LinkedIn Jobs (signals financial pain)
2. **Decision-maker scrape** — from those companies, find CEO/socio/diretor who can buy CFO-as-a-Service

The output is an Excel with CNPJ column left empty for Assertiva enrichment, then outreach by the VALUE team.

Comparable tools in the ecosystem: PhantomBuster LinkedIn scrapers, Apify LinkedIn actors, Evaboot, Wiza, LinkedIn Sales Navigator exports, Clay.com, and manual copy-paste (which this tool replaces).

---

## Table Stakes

Features that any tool of this type must have or it is not useful.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| **LinkedIn session persistence** | Without it the user must log in every run — breaks adoption immediately | Low | Playwright `user_data_dir` solves this; must survive app restart |
| **URL-based profile scraping** | Core data capture — name, title, company, location, profile URL | Low-Med | Extraction must handle LinkedIn's DOM variance (abbreviated titles, hidden locations) |
| **Job posting search & result list scraping** | Phase 1 of VALUE workflow: find companies with open CFO/Controller roles | Med | LinkedIn Jobs search results are paginated and dynamically rendered |
| **Company → decision-maker lookup** | Phase 2: from job posting → identify CEO/socio/diretor at that company | Med-High | Requires navigating company page → People tab → filtering by seniority |
| **Brazil geo-filter on job search** | All leads must be BR-based; a global result set is noise | Low | LinkedIn Jobs filter `?geoId=106057199` (Brazil) + "Remoto" option |
| **Deduplication by profile URL** | Without it the same person appears multiple times across sessions | Low | SQLite unique constraint on URL column; check-before-insert |
| **SQLite persistence across sessions** | Must remember all leads scraped in previous runs | Low | Already in stack; prevents re-scraping known profiles |
| **Excel export with CNPJ column** | VALUE outreach flow depends on Assertiva matching; CNPJ column must be present even if empty | Low | openpyxl; column must never be dropped even though value is always empty at export time |
| **Incremental Excel (no truncation)** | Each export appends; prior leads must not be lost | Low | Load-then-write pattern in `excel_writer.py` |
| **Anti-ban delay (4s minimum)** | LinkedIn rate-limits and bans scrapers; under 3s is detectably robotic | Low | `time.sleep(4)` between requests; non-negotiable per CLAUDE.md |
| **Batch limit enforcement (20 URLs/run)** | Protects against session ban from large single-session bursts | Low | Hard cap in UI and scraper loop |
| **Manual login flow (visible browser)** | Programmatic login is detectable; manual login is the only safe approach for LinkedIn | Low | Playwright non-headless launch on first run; subsequent runs reuse saved session |
| **Progress feedback in UI** | Long scraping runs (20 profiles × 4s = 80s) are silent without feedback — users assume crashes | Low | Streamlit `st.progress()` or `st.spinner()` per URL |
| **Per-URL error handling (continue on fail)** | One broken profile URL must not stop the whole batch | Low | try/except per URL; log failure, continue |
| **Download button in UI** | User needs to get the `.xlsx` file out of the tool | Low | Streamlit `st.download_button()` |

---

## Differentiators

Features that go beyond the minimum and provide meaningful advantage over manual copy-paste or generic tools.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| **Job-to-decision-maker pipeline (two-phase flow)** | Automates the entire VALUE prospecting workflow in one tool: job opening → decision-maker → exportable lead. No other step is manual except outreach. | Med-High | This is the core competitive advantage over standalone profile scrapers or manual search |
| **Title keyword normalization** | LinkedIn titles vary wildly ("CFO", "Chief Financial Officer", "Diretor Financeiro", "Gestor Financeiro") — normalize to canonical roles for filtering | Med | Regex mapping table; prevents VALUE missing qualified leads |
| **"Remote" flag on job postings** | Brazil-remote jobs are a distinct segment — VALUE can pitch fully-remote CFO-as-a-Service to them | Low | Scrape the "Remoto" badge from job listings; add boolean column to schema |
| **Source tag on each lead** | Know whether a lead came from job-search mode or direct URL paste — important for prioritization | Low | `source` column in SQLite: `"job_posting"` vs `"direct_profile"` |
| **Run log / session history** | See what was scraped in each session, with timestamp and result counts; helps avoid re-running same searches | Low | SQLite `runs` table with timestamp, query, count |
| **Duplicate-highlight in UI (not just silent skip)** | When a URL was already scraped, show it to the user with "already in database" marker rather than silently skipping — builds trust | Low | Query DB before scraping, display status in result table |
| **Quick "re-export with filters" action** | Allow user to export only leads from a given date range or source tag, without re-scraping | Low | Pandas filter on SQLite read before writing xlsx |
| **Company LinkedIn URL capture** | Job postings include a company page URL; capturing it enables the decision-maker lookup to be launched from that URL directly | Low | Extract from job posting HTML; store in lead schema |
| **Formatted Excel (VALUE branding)** | Dark navy header `#1B2A4A`, column widths, bold headers — looks professional for client-facing exports | Low | openpyxl cell styles; already planned |
| **Search query persistence** | Remember last-used job title keywords and geo filters so the user doesn't retype them every session | Low | `st.session_state` or simple config file |

---

## Anti-Features

Things to deliberately NOT build in v1, with rationale.

| Anti-Feature | Why Avoid | What to Do Instead |
|--------------|-----------|-------------------|
| **Automated LinkedIn login (email/password)** | Triggers LinkedIn bot detection within hours; session bans are difficult to recover from | Manual login in visible browser — one-time setup per session |
| **Headless browser mode** | LinkedIn specifically fingerprints headless Chromium (no GPU, no real screen metrics) — detection rate is very high | Non-headless Playwright; visible window during scraping |
| **Scraping via LinkedIn API / unofficial endpoints** | LinkedIn blocks unofficial API calls and rotates endpoints; maintenance cost is high | DOM-based Playwright extraction only |
| **CNPJ lookup / enrichment inside the tool** | Assertiva already handles this; building a second enrichment path creates duplicated effort and potential data conflicts | Leave CNPJ column empty; let Assertiva fill it |
| **CRM export (HubSpot, Salesforce, Pipedrive)** | Adds auth, API keys, and failure modes; VALUE team does outreach manually from Excel | Excel/CSV export only; CRM integration is phase-future |
| **Automated outreach (InMail, connection requests)** | Sending messages programmatically is a ToS violation and a fast path to permanent account ban | Capture only; outreach is done manually by the VALUE team |
| **Multi-user / multi-account support** | Single operator tool; sharing sessions creates cookie conflicts and increases ban surface | Single LinkedIn account per installation |
| **Proxy rotation** | Adds infra complexity; not needed at 20 URLs/run from a logged-in session | Simple delay (4s) is sufficient at this volume |
| **Real-time notifications / webhook triggers** | Overkill for a tool run 2-3x per week by one operator | Export-on-demand via download button |
| **Cloud deployment / hosted version** | LinkedIn bans IP ranges of cloud providers; local machine with real user IP is safer | Local-only; `streamlit run app.py` |
| **Browser extension** | Different distribution and maintenance model; adds Chrome Web Store dependency | Standalone Python tool is simpler to maintain and deploy |
| **Scraping more than 20 URLs per single execution** | Burst activity pattern triggers rate limiting — LinkedIn session health deteriorates fast above ~20 requests in one browser context session | Hard cap at 20; run multiple sessions across the day for higher volume |

---

## Feature Dependencies

```
Manual login (persistent session)
  └─→ Job posting scrape (requires authenticated session)
        └─→ Company URL extraction (from job posting)
              └─→ Decision-maker scrape (navigates company People tab)
                    └─→ Deduplication check (SQLite lookup by URL)
                          └─→ Lead record persisted (SQLite insert)
                                └─→ Excel export (incremental write)
                                      └─→ Download button (Streamlit)

Job posting scrape also feeds:
  └─→ Source tag ("job_posting") on lead record
  └─→ Remote flag on lead record
```

---

## MVP Recommendation

**Prioritize (must ship for the tool to be useful at all):**
1. Persistent Playwright session with manual login flow
2. LinkedIn Jobs search scrape with Brazil + keyword filters (CFO, Controller, Assistente Financeiro)
3. Company-page → People tab → decision-maker extraction (CEO, socio, diretor)
4. Deduplication by profile URL in SQLite
5. Excel export with CNPJ column (empty) + VALUE formatting + incremental append
6. Progress feedback per URL in Streamlit UI

**Ship in v1 but lower priority:**
- Source tag (`job_posting` vs `direct_profile`) — low effort, high analytical value
- Remote flag on job postings — single boolean field, surfaces a distinct VALUE pitch angle
- Duplicate-highlight in UI (not silent skip) — builds user trust quickly

**Defer to v2:**
- Run log / session history table
- Quick "re-export with filters" action (Pandas filter on SQLite)
- Title keyword normalization table (useful once volume grows to 400+ leads)
- Search query persistence (minor UX improvement)

---

## VALUE-Specific Schema Recommendation

The lead record schema should accommodate both pipeline phases:

| Field | Source | Phase | Notes |
|-------|--------|-------|-------|
| `name` | Profile page | 2 (decision-maker) | Person's full name |
| `title` | Profile page | 2 | Raw LinkedIn title string |
| `company` | Profile or job posting | 1 & 2 | Company name string |
| `location` | Profile page | 2 | City/state string |
| `profile_url` | Profile page | 2 | Unique key for dedup |
| `company_linkedin_url` | Job posting | 1 | Link to company People tab for phase 2 |
| `cnpj` | Empty — Assertiva fills | — | Never drop; always export empty |
| `source` | Tool logic | 1 & 2 | `"job_posting"` or `"direct_profile"` |
| `remote` | Job posting badge | 1 | Boolean; `True` if job listed as Remoto |
| `scraped_at` | Tool timestamp | 1 & 2 | ISO datetime; dedup + audit |

---

## Sources

- Project context: `.planning/PROJECT.md` (HIGH confidence — authoritative specification)
- Architecture context: `.planning/codebase/ARCHITECTURE.md` (HIGH confidence)
- Stack context: `.planning/codebase/STACK.md` (HIGH confidence)
- Ecosystem knowledge: PhantomBuster, Apify LinkedIn actors, Evaboot, Wiza feature sets (MEDIUM confidence — training data, not verified against current docs due to WebSearch unavailability)
- LinkedIn detection patterns: documented in LinkedIn ToS and widely reported in scraping communities (MEDIUM confidence)
- Brazilian geo filter ID (`106057199`): standard LinkedIn Jobs URL parameter — verify in browser before hard-coding (LOW confidence — should be confirmed via manual URL inspection)
