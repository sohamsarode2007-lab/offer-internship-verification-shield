# Task: finish the Offer & Internship Verification Shield so it runs locally, complete, by 12 Dec 2026

You are the engineer finishing this project. Read this whole file, then `AGENTS.md`, `CLAUDE.md`, `CLAIMS.md`,
`docs/PRIVACY_DESIGN.md` and `docs/JUDGMENT_CALLS.md` before writing code. This file says WHAT is wanted and the
constraints. HOW is yours to work out: read the code, research where it says so, and decide. When a choice has
trade-offs, make the choice, record it in `docs/JUDGMENT_CALLS.md` as a new numbered entry marked open, and move on.

## 0. Who this is for

A GitHub-hosted student project, run locally for a demo on 12 Dec 2026. Nobody else will deploy it. The owner wants every
option switched on by default, so the demo shows the full design. Optimise for: it starts with one command, every
feature visibly works, and nothing claims more than the code does.

## 1. Non-negotiable rules (from AGENTS.md; they override anything below)

- Never invent data presented as real: no made-up GSTINs, CINs, LLPINs, company records, URLs, offer letters or dataset
  rows. Synthetic data uses fictional companies and is demo/test only.
- Every fictional domain in tests, fixtures, seeds and examples uses the reserved `.example` TLD.
- Never claim a capability the code lacks. User-facing text must not say "official", "live", "MCA data" or "from
  data.gov.in" unless that is literally true for that result.
- Never loosen a test or change an expected result to make it pass. Fix the code, or stop and explain. Derive expected
  score bands by hand from the `risk_scoring.py` docstring before running anything.
- DPDP privacy: never store or log offer text, file names, candidate names, emails, phone numbers, bank details or email
  headers. Persist only what `docs/PRIVACY_DESIGN.md` allows. Any change to what is stored needs a PRIVACY_DESIGN.md
  update and an Alembic migration.
- A payment demand always forces "high risk" (61+). No signal offsets it. Community evidence plus web-search evidence
  alone can never produce "high risk" (cap 60).
- Every new scoring signal needs: a documented weight in the `risk_scoring.py` docstring, an entry in `CLAIMS.md`, and
  tests for both the triggering and the non-triggering case.
- No comments that justify a choice or say why it is better than another. A comment may state only a fact the reader
  cannot see in the code (a constraint, a unit, an external limit). Decisions go in `docs/JUDGMENT_CALLS.md`.
- A recorded rationale is a claim, not evidence: before building on an earlier choice, read the code and tests and check
  they do what the note says. If they disagree, trust the code and fix or flag the note.
- Environment notes in CLAUDE.md say Windows with a `.venv`; this prompt may run on another OS. Use whatever Python
  environment exists, with `python -m pytest -q`, `python eval/run_eval.py`, and in `frontend/` `npx vitest run` and
  the frontend build/type-check.
- Workflow: one NEW branch for this work, based on the current `finish-defaults` branch (it carries the stacked work that
  is not yet on `main`). One commit per numbered item below. After every item: full backend suite, eval, frontend tests.
  Push with a plain `git push` (never `--all`, never another branch). Do not merge pull requests. Confirm the GitHub
  Actions run passed.

## 2. State of the project you are inheriting

- FastAPI + SQLAlchemy/Alembic backend, React + TypeScript + Vite frontend. Scoring is additive and rule-based
  (`rule_based_v2`): 0-30 likely legitimate, 31-60 verify manually, 61+ high risk.
- Checks already built: payment-demand detection, domain/email infrastructure (DNS, RDAP age, Internet Archive first-seen
  note), sender authentication for `.eml` (SPF/DKIM/DMARC from headers treated as untrusted, display-name rules), GSTIN/PAN
  format and registry lookups, company registration (CIN) lookups, consented community reports with campaign clustering,
  Telegram indicators, link lookups (Google Web Risk, redirects, certificates), careers-page note, foreign contact number,
  institution lookalike (`app/data/institutions.json`, only IIT Hyderabad filled), live web search via Tavily
  (`app/services/web_lookup.py`).
- All optional lookups are ON by default (`flag_on` in `app/services/env_config.py`; set a flag to `0` to turn it off).
  Tests set them to `0` in `tests/conftest.py` to stay offline. Keep that.
- Tests are offline: DNS, WHOIS, HTTP are mocked. Tesseract is not installed locally; OCR tests run in CI.

## 3. Work items, in priority order

Do 3.1 to 3.5 and 3.9 fully. Do 3.6 to 3.8 as far as they can be done honestly without data you do not have, and say
exactly what is left in the final report.

### 3.1 Completeness checklist with partial re-scan (highest-value UX item)

Goal: after a check, the person sees which evidence was available and which was not, and can supply what is missing to
improve the result without re-pasting everything.

Today `completeness_percentage` is `evaluated checks / total checks` and is shown as a number. Investigate what the
result already carries per check (status, "not applicable", "could not evaluate", `evidence_meta.py` rows) and design:

- A checklist in the result: each evidence type (offer text, sender email/domain, `.eml` headers, company name, GSTIN/PAN,
  CIN, a link, a phone number) shown as present / missing / could not be checked, with one plain sentence on what
  adding it would let the tool verify.
- A way to add one missing item and re-run only the affected checks. Decide whether that is a new endpoint or an extension
  of `/analyze`. Whatever you choose must not persist the new input beyond what PRIVACY_DESIGN.md allows, and the
  re-scan result must be computed from the combined evidence, not by adding scores.
- The score must never go DOWN to "likely legitimate" merely because a check was skipped; check how abstention is handled
  today (`insufficient evidence, verify manually`) and keep that behaviour.
- Tests: checklist content for full and partial evidence, re-scan equals a fresh scan of the combined input, no storage of
  the added field, payment-demand floor still holds after a re-scan.

### 3.2 Populate `app/data/institutions.json`

Follow `docs/codex_prompts/populate_institutions.md` exactly (it is self-contained). Network access may be limited:
only add an institution when you opened its own site and the page names it. Never fill domains from memory.

### 3.3 LLPIN verification from the India Data Portal snapshot

Goal: when an offer names an LLP and carries an LLPIN, check it against free open data.

Facts established by research (verify them again before relying on them):
- Dataset "company-registrations" on India Data Portal (CKAN), resource page
  `https://ckandev.indiadataportal.com/dataset/company-registrations/resource/bf07d1c7-3baa-47dc-a1e6-63ee50cc9cee`
  (re-check the exact URL and resource id on the dataset page). CSV, roughly 13 MiB, ODC-BY licence.
- It lists LLPIN, name, registration date and activity code, but only for 2023-2024 registrations; some fields are redacted
  from October 2023; there is no API.
- So absence from the file does NOT mean an LLP is unregistered. The only honest outputs are "found in the 2023-2024
  snapshot (name matches / name differs)" and "not in the snapshot, which says nothing either way".
- ODC-BY requires attribution: show it wherever the result is shown, and add it to `CLAIMS.md`.

Decide: how to ingest (a build-time script that downloads the CSV into a local, git-ignored file versus committing a
trimmed derived file; check the licence allows redistribution with attribution), how to match (exact LLPIN; compare the
claimed name against the registered name with a documented normalisation), what weight (if any) a MISMATCH deserves, and
the LLPIN format validation. Use fictional LLPINs and `.example` domains in tests; never put real company rows in tests
unless they are public rows from the file and clearly labelled as such, and prefer fictional ones.
New signal rules apply (weight in docstring, CLAIMS entry, trigger and non-trigger tests).

### 3.4 Careers page: look for the company name or CIN

`app/services/careers_page.py` currently reports only that a domain serves a careers-like page. Extend it to look for the
claimed company name or a CIN on the domain's own pages (home and careers page). Research-heavy parts are yours: how to
normalise names, how to avoid false positives, and the fact that a cloned site can contain any text. The result stays
informational unless you can justify and document a weight; if you add a weight, apply the new-signal rules. Keep the
existing safety limits (https only, public addresses only, bounded size and time, no redirects to private hosts).

### 3.5 Replace the brand table with tiered checks

`BRAND_OFFICIAL_DOMAINS` in `app/services/domain_verification.py` is a hand-written 42-key table. Investigate how to move
toward evidence that scales: tiers of "domain verified for this company", "domain contradicts a known domain for this
company", "cannot verify". Candidates to evaluate (research each, record findings and licences): a snapshot derived from
Wikidata's official-website property for companies (CC0), the registry data the project already queries, and the live web
search that already exists. Build what you can verify honestly; keep the table as the fallback for the cases it covers.
Do not claim a source the code does not use. Existing tests and eval expectations for the table must still pass
unchanged.

### 3.6 UI redesign items (look at the rendered pages with Playwright, desktop and 390px wide)

- On a high-risk result the "call 1930 / report to cybercrime.gov.in" advice appears in four separate blocks. Show it once,
  prominently, and keep the other places short.
- The risk dial caption is too long; make it fit on one line at 390px.
- A progress indicator while checks run, showing which evidence checks have finished (low priority; only if the API can
  report it without a large redesign; otherwise a simple animated state is enough).
Keep existing frontend tests passing; add tests for any new behaviour.

### 3.7 Graph of linked reports

Community reports sharing an indicator can be shown as a graph of linked reports. Read judgment call 58 and the community
report code. The graph may only use data PRIVACY_DESIGN.md already allows to be stored and shown (masked indicators, counts
with the `<5` rule, no per-report timestamps that could re-identify someone). Decide whether a graph can be built within
those limits. If it can, build a small accessible version with a text alternative; if it cannot, write down why in
`docs/JUDGMENT_CALLS.md` and do not build it.

### 3.8 Things that need a person or data you do not have (prepare, do not fake)

- Hindi/Hinglish wording review of scam-pattern text: prepare a reviewer checklist file; do not claim it was reviewed.
- An independent labelled test set: there is no public labelled Indian job-scam dataset. Do not fabricate one. Describe in
  a doc what a proper set needs (size, labelling protocol, sources, consent) so the owner can collect it.
- Live checks with the data.gov.in and Google Web Risk keys: write a manual verification script/checklist that runs when
  the keys are in `.env`, and report that it was not run if you have no keys.
- Donation / contribution pipeline for reports: do NOT build it. It needs the owner's decisions on retention, under-18
  users and outcome labels, plus a lawyer's read of DPDP obligations. Write a one-page decision document listing those
  questions.

### 3.9 Make it run locally, everything on, by 12 Dec

- A single documented path: clone, create a virtual environment, install backend and frontend dependencies, copy
  `.env.example` to `.env`, run migrations (`alembic upgrade head` then `alembic check`), start backend and frontend, and
  open the app. Put it at the top of `README.md` and test every command in a clean checkout if you can.
- `.env.example` must list every variable with a comment-free placeholder and its default; optional keys
  (`TAVILY_API_KEY`, `WEB_RISK_API_KEY`, data.gov.in key) stay empty. Behaviour with a key missing must be graceful:
  the check is skipped and the result says it could not run, never an error and never a silent pass.
- A seed/demo script using ONLY fictional companies and `.example` domains, so the demo has sample offers (a clean one, a
  payment-demand one, a spoofed `.eml`) without external services.
- A verification checklist (`docs/DEMO_CHECKLIST.md`) the owner can tick through on 12 Dec, one line per feature.

## 4. Do NOT build (decided; do not revisit without the owner)

ML scorer or embeddings; Gemini/LLM extraction; Apify or any scraping service; SimHash cross-scan duplicate detection;
sending chat handles (Telegram/WhatsApp) to external searches; a Redis result cache; `/api/v1` endpoint versioning;
retrieval of stored reports by id; WhatsApp bot; browser extension; LinkedIn automation of any kind.

## 5. Final report (end of your work)

Commits (one per item), test results (backend, frontend, eval), CI result, for each item whether it is done, partly done or
not done and why, anything you could not verify (no keys, no network), and every judgment call to review. Be explicit about
what you did not run.
