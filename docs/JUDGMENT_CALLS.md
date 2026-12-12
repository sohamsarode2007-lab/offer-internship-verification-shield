# Judgment calls to review

Decisions made while building the `india-upgrades` work that you may want to change. Each entry says
what was decided, why, the risk, and how to reverse it. New entries are added at the bottom as the
work continues; nothing here is final until you have reviewed it.

Status: **open** = not reviewed yet.

| # | Call | Status |
|---|------|--------|
| 1 | Udyam registry dataset skipped | open |
| 2 | data.gov.in live CIN lookup is opt-in, local snapshot first, fail-closed | open |
| 3 | Company-name match expands `Pvt.`/`Ltd.` before comparing | open |
| 4 | Registry status "inactive" matched by word stems; `Dormant` is not a failure | open |
| 5 | Registry industry-classification column is not used | open |
| 6 | Consent bumped to version 4; versions 1-3 rejected | open |
| 7 | Public trends page: one aggregate record, counts are checks | open |
| 8 | "students" replaced with "people" / "job seekers" in code, tests and docs | open |
| 9 | Disposable-mailbox list is short and curated | open |
| 10 | Employer advisories: TCS, Infosys, HCLTech; staffing-firm false positive accepted | open |
| 11 | PAN and Udyam are format checks only; existing weights reused | open |
| 12 | Payments-bank IFSC codes come from general knowledge, add no points | open |
| 13 | Internet Archive first-seen note is opt-in and untested against the live service | open |
| 14 | Portal link claims only "report the sender" | open |
| 15 | CI lint gate is pyflakes-only; audit covers `requirements.txt` only | open |
| 16 | Deployment (Render/Vercel) work deliberately left alone | open |
| 17 | Advisory scraper is semi-automated: a person approves every entry | open |
| 18 | Scam-chat wording rules: weights, tiers and the new trend category | open |
| 19 | A UPI link/QR in an offer always counts as a payment demand | open |
| 20 | Re-check is stateless (browser re-sends text); hint cards, ledger left as a table | open |
| 21 | Bulk data.gov.in sync; Infosys and HCLTech advisories added, Wipro and Cognizant not | open |
| 22 | Pay/phone/PDF-metadata notes are informational only; careers-page check not built | open |
| 23 | Eval set grown to 41; EC41 is a deliberate dangerous miss | open |

## 1. Udyam registry dataset skipped
- **Decided:** do not use the data.gov.in "List of MSME Registered Units under UDYAM" dataset.
- **Why:** it has no Udyam-number column and no enterprise-type column, so the only possible match is a
  company-name match inside a state, which collides on common names and cannot confirm a Udyam number.
- **Risk:** a letter that gives only a Udyam number gets format checks, not a registry check.
- **Reverse:** add a loader for the name/state/pincode columns and show a match as informational only.

## 2. data.gov.in live CIN lookup
- **Decided:** one lookup by CIN, only when `DATA_GOV_IN_API_KEY` is set, DEMO_MODE is off and the CIN is
  not in the local snapshot. 2.5 s timeout. The shared public sample key is never used. Any failure means
  "registry not checked", never "not found". Only CIN, name, status and registration date are read.
- **Why:** the endpoint answered a `filters[CIN]` query with exactly one row in your test; a failure must
  not look like evidence against a company.
- **Risk:** data.gov.in may block cloud IPs (not tested from a server). The data is a snapshot (the
  dataset was last updated 2026-10-13 when you tested), so a status may be out of date.
- **Reverse:** unset the key to disable it.

## 3. Company-name match expands legal suffixes
- **Decided:** `Pvt.`, `Pvt`, `Ltd.`, `Lmtd` become `Private`, `Limited` before names are compared.
- **Why:** registry names say `PRIVATE LIMITED`, letters say `Pvt. Ltd.`; the old comparison scored 85.7
  (needs 90) and called genuine companies "a different company", which adds risk points.
- **Risk:** low. Only legal-form words are expanded, so different names still fail (tested).

## 4. Inactive registry statuses
- **Decided:** a status containing `strik`, `struck`, `dissol`, `liquidat` or `amalgamat` fails the check;
  `Dormant` does not.
- **Why:** the real data uses wording like `Strike Off`, which the old exact list did not match, so a
  struck-off company passed. The wording list is partly from secondary sources, not the full data.
- **Risk:** a status I have not seen could be missed or over-matched. **Reverse:** edit `_INACTIVE_STEMS`.

## 5. Industry classification not used
- **Decided:** the registry's industry column is discarded.
- **Why:** your sample row for a large IT-services company carried a manufacturing (paper) classification.

## 6. Consent version 4
- **Decided:** the consent text changed (it named one college), so it is version 4. Versions 1-3 are
  rejected. Reports saved under version 3 no longer appear in the senders table.
- **Why:** changing consent wording without a new version would misrepresent what people agreed to.
- **Risk:** existing seeded demo data must be re-seeded. **Reverse:** not recommended.
- **Needs a legal read:** the text and the DPDP position were not reviewed by a lawyer.

## 7. Public trends page
- **Decided:** `/trends/*`, one internal aggregate record named "Public", no login, counts described as
  checks (not unique people), `<5` suppression kept.
- **Risk:** an open page with no login; it holds only aggregate counts and masked senders seen in 3+ reports.

## 8. Wording: "people" / "job seekers"
- **Decided:** replaced "students" in user-visible text, code, tests and docs to match a general audience.
- **Risk:** some prose in older docs may still read oddly; tell me where.

## 9. Disposable-mailbox list
- **Decided:** about 33 well-known throwaway-mail domains plus subdomains; fails the domain check before DNS.
  Reuses the existing +30 weight.
- **Risk:** it is not exhaustive and is not from a maintained feed. **Reverse:** edit `DISPOSABLE_EMAIL_DOMAINS`.

## 10. Employer advisories
- **Decided:** only TCS is listed, because it is the only employer page I actually opened. A letter naming
  TCS from another domain fails the domain check with wording attributed to TCS's page.
- **Risk:** a staffing firm legitimately recruiting for TCS would be flagged (the wording says "not TCS's
  published domain", not "scammer"). The page was read through a summarising tool, so re-read it before
  quoting it in a demo. **Reverse:** remove the entry from `app/data/brand_advisories.json`.

## 11. PAN and Udyam format checks
- **Decided:** labelled `PAN:` values and `UDYAM-XX-00-0000000` numbers are format-checked; a company PAN
  must have holder type `C` and match the PAN inside a quoted GSTIN. Failures reuse +25, valid-but-unverified
  reuses +10. The Udyam state code is not checked (I do not have a verified list).
- **Risk:** a legitimate letter quoting a wrong PAN would be flagged. Result text says format only.

## 12. Payments-bank IFSC note
- **Decided:** bank codes AIRP, PYTM, FINO, IPOS add an informational sentence to a payment demand. No points.
- **Why:** a payment demand already forces high risk.
- **Risk:** the code list is from general knowledge, not an RBI download. **Please verify against RBI.**

## 13. Internet Archive first-seen note
- **Decided:** opt-in (`INFRA_AGE_LOOKUPS=1`), only when WHOIS gave no domain age, informational only.
- **Risk:** written from public documentation; never run against the live service from the build environment.

## 14. Portal link
- **Decided:** the result card links to the National Cyber Crime Reporting Portal for high-risk and
  insufficient-evidence results and claims only that the sender can be reported there.
- **Why:** I could not verify a "check suspect" lookup feature, so the UI does not promise one.

## 15. CI gates
- **Decided:** ruff runs pyflakes and syntax rules only; `pip-audit --strict` covers `requirements.txt`
  (not `requirements-dev.txt` or the frontend); the eval runs in CI and fails on a changed band.
- **Why:** a wider ruleset would touch many files; widen it deliberately.

## 16. Deployment left alone
- **Decided:** no Render/Vercel work, per your instruction. Known leftovers: uvicorn is started without
  `--proxy-headers` in the Dockerfile and rate limits are per-process, so a hosted deployment may rate-limit
  all users together.

## 17. Advisory scraper: automated reading, human approval
- **Decided:** `scripts/advisory_scraper.py fetch` reads only pages listed in `scripts/advisory_sources.json`,
  writes *candidates* (`approved: false`, empty `statement`), and `promote` merges only approved, validated
  entries into `app/data/brand_advisories.json`. Nothing it fetches changes scoring by itself.
- **Why:** an employer page that is rewritten, hijacked or mis-parsed must never silently change what the
  app tells job seekers, and a wrong "official domain" would wrongly flag genuine offers. Aliases (how a letter
  names the employer) are chosen by a person because guessing them risks matching the wrong company.
- **What it does for you:** re-reads the page, lists the own-domain e-mail addresses it finds, shows a diff
  against the stored entry (`changes_vs_current`) so you can spot a changed domain list, and suggests up to 3 short
  redacted sentences.
- **Safety rules built in:** https only, robots.txt obeyed (unreadable = skipped), contact-bearing User-Agent
  required, same-host redirects only, 1 MB / 10 s caps, 2 s between sources, phone numbers dropped and e-mail local
  parts removed at extraction.
- **Risks:** (a) whether a site's terms allow automated reading is a human check before adding it to the allowlist;
  (b) only short excerpts are kept, with the source URL, but copyright is your call; (c) the extractor is
  heuristic, so always read the page yourself before approving; (d) **never run against a live site from the build
  environment** (network blocked), so it is tested only with mocked pages.
- **Not built (on purpose):** crawling news sites or government portals, and any unattended scheduled run that
  would publish entries without review. Say if you want a scheduled "re-check and report changes" job instead.

## 18. Scam-chat wording rules
- **Decided:** new check `scam_text_patterns`. Strong tier (paid tasks, pay-to-withdraw) +30 and blocks the
  "likely legitimate" band; moderate tier (WhatsApp/Telegram-only recruiter, no-interview or easy-money wording)
  +15; both +40. It never forces "high risk" by itself; a letter with no identifiers and strong wording reaches
  70 through the existing "no registration number / no domain" points.
- **Why these weights:** the strong patterns describe the scam arrangement itself, while the moderate ones also
  appear in some genuine recruiter messages, so they are weaker.
- **Changed on purpose:** new trend category `task_or_chat_scam` (so the pinned category-set test changed), and the
  demo seed's synthetic weekly counts were rebalanced so the demo chart still shows most category cells.
  Real data is unaffected.
- **Risks:** English-only; phrase lists come from public descriptions of these scams, not from a dataset, so they
  will miss paraphrases; a genuine employer that recruits only over WhatsApp would get +15.
- **Reverse:** change `W_SCAM_*` in `risk_scoring.py`, or move a family between tiers in `scam_text.py`.

## 19. UPI link / QR code = payment demand
- **Decided:** any `upi://pay` or `upi://mandate` payload (typed, pasted, or decoded from a QR in an uploaded
  image) is a payment demand, so the result is "high risk". The payee address becomes a community indicator even
  when its handle is not on our known-handle list, because a upi:// payload is a payment destination by definition.
- **Why:** a genuine employer's offer has no reason to carry a payment QR for the candidate to pay.
- **Risk:** a genuine letter that includes a payment QR (for example an event fee a real college asks for)
  would be flagged high risk. That matches the project rule that a payment demand is never offset.
- **Not done:** QR inside PDFs, QR containing web links, and scanned phone photos at an angle; OpenCV's detector
  is decent, not perfect. No new dependency: OpenCV was already required.

## 20. Add-evidence re-check, stateless
- **Decided:** the browser keeps the first submission in memory and re-sends it with the extra text/file, so the
  server still stores nothing and no "session" exists. Hints come from which checks could not run, not from text.
- **Why:** a server-side draft of the offer would break the "we never store your offer" promise.
- **Trade-offs:** closing the tab loses the draft; one file per check (a new file replaces the old one); the
  evidence table was not turned into cards, only the hint cards are new.
- **Reverse / extend:** accepting several files means changing `/analyze` to take a list of files.

## 21. Bulk sync script and more employer advisories
- **Sync:** `scripts/sync_ogd_master.py` pages through the data.gov.in company master (0.5 s minimum between
  requests, page size capped at 1000, 3 tries per page, resumable with `--start-offset`) and keeps only CIN, name,
  status and registration date. Run it with `--max-pages 5` first. **Not run against the real API from here**
  (network blocked), and I have not confirmed the API's real maximum page size or whether it caps offsets, so the
  1000 cap is my assumption. I did not add the extra environment variables from your pasted list yet.
- **Advisories added (pages opened and read on 2026-11-17):** Infosys and HCLTech. Aliases are deliberately narrow
  ("Infosys Limited", not "Infosys", because Infosys BPM uses a different domain; "HCL Technologies", not "HCL",
  because HCL Infosystems and HCL Healthcare are different companies). HCLTech's page says offers may also come from
  its preferred recruitment partners, so the stored statement says so and a partner's domain would still be flagged
  as "not HCLTech's own", which is the same staffing-firm false positive as TCS.
- **Not added:** Wipro (its page refuses automated reading, so I could not read it) and Cognizant (the page hides
  its email addresses, so no domain is stated). Adding either from memory would break the no-invention rule.
- **Scraper allowlist unchanged:** I have not checked these sites' terms for automated reading, so they are not
  on `advisory_sources.json`. Entries were added by hand from the pages I read.

## 22. Plausibility notes (informational) and what was left out
- **Decided:** unusual pay, odd phone numbers and PDFs saved by online editors appear as notes with no score impact,
  and so have no weight in the scoring docstring.
- **Why:** each has many innocent causes (well-paid graduate schemes, numbers typed wrongly, people exporting from
  Canva), so counting them would flag genuine offers. If you want them to score, say which and by how much.
- **Thresholds are my guesses:** Rs 1,00,000 a month and 30 LPA for fresher/intern wording; the editor list
  (Canva, iLovePDF, Smallpdf, Sejda, PDFescape, PDF24, Photoshop, PDFfiller) is short and from general knowledge.
- **Not built:** (a) careers-page consistency (needs live web access and per-site parsing); (b) phone-number
  reputation lookups (no free reliable source); (c) logo and signature image checks (no dependable offline method).

## 23. Eval set grown from 22 to 41 cases
- **Decided:** 19 new hand-derived cases (EC23-EC41): six realistic genuine offers that must stay legitimate, the new
  rules firing, and two known-gap cases. All matched my hand calculation on the first run.
- **EC41 is a deliberate "dangerous miss":** a scam copying a real company's CIN with a passing domain looks genuine.
  The eval now reports "1 dangerous miss(es)" instead of 0. I kept it because hiding the limit would be dishonest;
  say if you would rather keep it out of the CSV and list it only in the README.
- **Limits:** the cases are still written by the same person (me) who wrote the rules, so they test that the rules
  do what I intended, not that they match real-world offers. A real evaluation needs offers collected independently
  and frozen before tuning (see the held-out rule in `eval/README.md`).

24. **Env-variable review note, verified against the code (open).**
- **Confirmed and done:** `GSTIN_REGISTRY_API_KEY` and `WHOIS_API_KEY` were read by no code, so they were removed
  from `.env.example`. Added optional `DATA_GOV_IN_BASE_URL` (https only), `MCA_LIVE_LOOKUP_TIMEOUT` and
  `INFRA_AGE_TIMEOUT` (both clamped to 0.5-10 s), a 0.5 s outbound throttle on live lookups, and an absolute
  `MCA_DB_PATH` plus a read-only `./data` mount in docker-compose.
- **Not accepted:** the claim that api.data.gov.in "died in Sep 2026". A web search found nothing supporting it and a
  live call worked in November. The host is now overridable, so a real move costs one env change.
- **Not added:** `MCA_STATE_CODES`. No evidence the API supports state filters on this resource, so it would be a guess.

25. **Hinglish/Hindi wording rules (open, needs a native-speaker review).**
- **Source:** Codex's unpushed draft, tightened. Its "deposit ... withdraw/unlock" rule flagged ordinary bank-intern and
  onboarding sentences as the strong tier, and Hindi negation after the phrase ("select nahi karte") was ignored.
- **Decided:** "deposit"/"unlock" dropped from the Hindi rules (recharge/top-up/"paise jama" only); a Hindi negation word
  shortly after a match in the same sentence cancels it; the danda (।) ends a sentence; a few Devanagari patterns added.
- **Known limit:** coverage is narrow. Everything not in the tests still abstains. EC40 moved from known gap to
  "high risk"; EC42-EC45 added (two guard against false alarms).

26. **Udyam "check it yourself" instead of automated verification (open).**
- **Decided:** no captcha solving and no agent or crawler on udyamregistration.gov.in. The captcha exists to stop
  automated look-ups, so we hand the person the number and the official link (a fixed constant) with honest wording.
- **Also decided:** zero score effect, hidden when a payment demand was found, shown only for a strictly valid format,
  number returned in the response only (not stored or logged).
- **Revisit:** a paid verification API (Surepass, Attestr, Zoop) if the team accepts sending each number to a third party.

27. **UPI handle no longer appears in check text (open, audit finding A1).**
- **Why a test changed:** `test_govt_scheme_payment_details_include_upi` asserted the raw handle was in the stored
  check details. That contradicts docs/PRIVACY_DESIGN.md ("raw ... UPI IDs ... are never stored"), so the test was
  rewritten to assert the opposite (instruction named, handle absent). The scoring result is unchanged.
- **Added:** tests/test_no_raw_upi_persisted.py checks the response and every analysis table for the handle.


28. **Migrations 005 and 007 made non-destructive (open, audit findings A3).**
- **005:** old observations are copied to `institution_observations_legacy` before the live table is emptied (they do not
  fit the consented-report model, so they stay out of the dashboard). `alembic check` ignores `*_legacy` archive tables.
- **007:** rows are marked simulated only when linked to a report carrying the demo seeder's marker, not because
  `is_demo` is true. Older unlinked demo rows are ambiguous and stay unmarked (they still count only in DEMO_MODE).
- **Limit:** databases that already ran 005/007 are unchanged; this protects fresh and older databases. Editing an
  applied migration is normally avoided, and is justified here only because the old behaviour destroyed or mislabelled data.

29. **End-to-end test wording updated after CI began running it (open, audit finding A7).**
- The Playwright test expected "Reported by 3+ students"; the product text became "Reported by 3+ people" in an earlier
  commit (dbe57b2) and the suite was not in CI, so nobody noticed. The test now matches the deliberate wording.
- Running it locally in the cloud sandbox is not possible (no matching browser build), so CI is the check for it.

30. **Rules B2 and B3 (open).**
- **Advance-fee wording (B2)** uses the existing strong tier (+30, blocks "likely legitimate"); no new weight. Patterns are
  directional on purpose ("we will send you a gift card" and "you will receive an OTP" do not match) and a negation cancels
  a match. Hand-derived eval cases EC46-EC50 include two false-alarm guards.
- **Link patterns (B3)** are informational (no score). A shortener or `@` in a link has many innocent uses, and a score
  would punish genuine recruiters. Redirect-following and TLS checks need network calls, so they sit with the optional,
  consented lookups (group C), not here.

31. **PDF forensics (B4) kept stateless and informational (open).**
- **No score:** edited or re-saved PDFs have many innocent causes; active content is rare in offer letters but still left
  informational until an independent test set shows how often it occurs in genuine ones.
- **Duplicate-PDF detection not built as a stored fingerprint:** remembering file hashes across users would be a new
  identifier store that docs/PRIVACY_DESIGN.md does not allow. Near-duplicate wording is already matched against
  consented community reports (MinHash shingles). Comparing files inside one multi-file check comes with B5.

32. **Multi-file intake (B5, part 1) (open).**
- **Joined, not scored per file:** a payment demand in any file makes the whole pack high risk, which matches how a person
  reads a pack. The cost is that one noisy file can colour the result.
- **.eml alone:** the sender-authentication check is about one message, so mixing an .eml with other files is refused (422)
  rather than guessed at. The existing "add more evidence" re-check still takes one file at a time.
- **Limits:** 5 files, 10 MB each, 50,000 characters of text in total.

33. **QR codes inside PDFs (B5, part 2) (open).**
    - **Scope:** the first 3 pages only, rendered in memory at 150 dpi, to bound time and memory. A UPI QR on page 4+
      is missed. Pages over the pixel limit are skipped.
    - **Fail-soft:** any render or decode error yields no QR lines; it never blocks an analysis.
    - **Same rule as images:** only `upi://` payloads are kept and count as a payment demand; other QR content is dropped.

34. **Careers-page check (B6) (open).**
    - **Informational only, off by default:** a page on a domain the sender controls is weak evidence, so it adds a
      sentence and never score. Absence is never reported.
    - **Wipro and Cognizant advisories not added:** Wipro's fraud page is blocked to automated readers
      (robots.txt), so I did not read it. Cognizant's page was read but names no official domain, so a
      domain-mismatch advisory would need an invented domain. Neither is listed; add them if you can confirm the
      domains by hand.

35. **Safety playbook (B7) (open).**
    - **Rule-based and fixed text:** steps are chosen from the checks found, never written from the offer. The old
      one-line portal note is kept for compatibility.
    - **"Call 1930" is a `tel:` link:** it helps on phones and does nothing on desktops. Say if you prefer plain text.
    - **Not covered:** no employer-specific reporting mailboxes (I would have to invent or hand-copy addresses),
      and no advice on chargebacks or bank-specific steps.

36. **Downloadable report (B8) (open).**
    - **Markdown, not PDF:** no new dependency and it opens anywhere; a PDF would need a library in the browser bundle.
      Say if you want a printable HTML or PDF version.
    - **Company name included** when the result shows one, since the report is for the person's own use or a complaint.
      Remove it if you would rather the file carried no names.
    - **Your edits (eb93c23, 5bc8719) were merged first;** I did not change them.

37. **Link lookups (group C) (open).**
    - **Web Risk only, no VirusTotal:** Web Risk's Lookup API is free to 100,000 calls a month (needs a Google Cloud
      project with billing enabled; no non-commercial clause appears on Google's pricing page). VirusTotal's free
      API is 500 requests a day, 4 a minute and barred from commercial products. Say if you want VirusTotal anyway.
    - **Informational, not scored:** "threat-listed" adds a note and the link safety step but no points, so no new
      weight needed. Scoring it later would need a documented weight, CLAIMS entry and trigger/non-trigger tests.
    - **One consent covers both** the Google lookup and the visit from our server, shown only if the operator turns
      the feature on. It is not remembered.
    - **Rebinding gap:** the public-address check and the connection resolve DNS separately. Fine for a small, opt-in
      feature; an egress proxy would close it.
    - **Uploads are in memory:** confirmed by search (no temp files or disk writes in the upload path), so no extra
      test was added, as you asked.

38. **Freshness panel and request budget (D) (open).**
    - **Thresholds:** 90 days for the registry snapshot and 180 for employer advisories are my guesses at "worth
      refreshing"; change `REGISTRY_STALE_DAYS` and `ADVISORY_STALE_DAYS` if you know better.
    - **Budget is per process and in memory:** it protects the free quota roughly, not exactly (restarts reset it,
      several workers each get their own). Only Web Risk is budgeted; the live registry lookup already has a 0.5 s throttle.
    - **Public endpoint:** `/sources` is unauthenticated and shows which optional lookups are on and the Web Risk
      usage count. It shows no keys. Say if you would rather hide the counts.

39. **Trust fixes after the external review (2026-11-24) (open).**
    - **Uploaded email headers are never proof.** A reported DMARC/DKIM pass is shown, never counted, and no longer
      lowers the score or supplies the external signal. Failures still count. Cost: a genuinely authenticated
      `.eml` (EC11) now lands in manual review instead of "likely legitimate". That is the intended trade: a forger
      can type a pass, so a pass cannot be evidence. EC11's expected band was re-derived by hand from the updated
      `risk_scoring.py` docstring, not edited to hide a failure; the old expectation is recorded in its basis text.
    - **A registry match needs a matching domain** (`identity_tie.py`: whole name, first distinctive word of 4+
      letters, or initials of 3+ words). Strict on purpose: real companies on unrelated or abbreviated domains
      (for example hcltech for "HCL Technologies") now get "verify manually". EC51 covers the caught case.
    - **EC41 stays a documented dangerous miss.** A scammer who registers a domain equal to the company's name
      passes this test. Closing that needs something we cannot check from text (who controls the domain).
    - **Seven existing tests or helpers were edited** because they encoded the old rule or built checks without a
      domain/company name: three about uploaded headers (test_audit_regressions, test_demo_documents,
      test_email_auth), one message string (test_community_reports), and three fixtures that now carry a matching
      domain and company (test_audit_regressions, test_scam_text, test_result_wording). No assertion about payment
      demands or wording was loosened; the only band changes are the two header cases above.

40. **Upload and request limits (open).**
    - **Numbers are my choices:** 52 MB request cap (5 x 10 MB plus form overhead), 60 native PDF pages, 90 s OCR
      deadline, 4 concurrent analyses, 3 s wait for a slot. Change them in `ingestion.py`, `email_auth.py` and the
      `MAX_REQUEST_BYTES` / `ANALYZE_CONCURRENCY` settings if your host is bigger or smaller.
    - **In-process limits are not isolation:** a worker process or container with a memory limit is still the
      right defence against a crafted file; these limits reduce the damage a single file can do.
    - **Concurrency is per process:** with N workers the real limit is N x 4.

41. **Outbound hardening (open).**
    - **My choices:** 8 s overall deadline for link checks, 5 link-checked analyses per connection per hour, a shared
      daily visit budget of 6000 (`LINK_VISIT_DAILY_BUDGET`). Change `LINK_CHECKS_PER_HOUR` if your users share an address
      (campus or office NAT would share one allowance).
    - **Per-process again:** budgets and allowances reset on restart and are per worker.
    - **Behind a proxy** the connection address seen by the app may be the proxy's; configure the host so the real
      client address reaches the app, or this cap applies to everyone together.
    - **Not run against real sites:** the pinned client is tested with mocked DNS and sockets only.

42. **Community reports and disputes hardening (open).**
    - **No true independence check exists.** Reporters are anonymous by design, so the gate is only "reports span 2
      different UTC days" (`MIN_DISTINCT_DAYS`). It stops a one-sitting burst, not a patient attacker. A real moderation
      queue would need a person doing the reviewing; I did not invent one.
    - **Template-wording matches are not gated** by the two-day rule (a single matching report still adds +25, as
      before). It can never produce high risk on its own, but one false report can flag lookalike letters.
    - **Numbers are my choices:** disputes active 90 days, deleted at 180; 3 open per address, 5 per indicator;
      `/indicators/stats` 30 per minute and `/disputes/verify` 10 per hour per address.
    - **Verification link changed:** emails now link to `/verify-dispute#token=...`; the old `GET /disputes/verify?token=`
      is gone. Links already emailed under the old format stop working (they expire in 24 h anyway).
    - **Test setup changed, assertions did not:** report fixtures now alternate today/yesterday so they meet the
      two-day gate; new tests cover the one-day burst (no points, not shown) and the two-day case.

43. **Privacy operations, deployment and dependencies (open).**
    - **Not run here:** the multi-stage Dockerfile (no container runtime in my environment), the Vercel headers, and the
      CSP in a real browser. Build the image once and click through every page before relying on them.
    - **CSP choices:** `style-src` keeps `'unsafe-inline'` (the page uses inline style attributes); scripts are `'self'`
      only. The Vercel copy allows `connect-src https:` because the backend address is not known to this repo;
      tighten it to the backend's address.
    - **HSTS** is opt-in (`HSTS_ENABLED=1`) on the app and always on in `vercel.json` (Vercel is https-only).
    - **Retention:** analysis rows 365 days (my choice; `ANALYSIS_RETENTION_DAYS`). Reverse-proxy logs are outside this repo.
    - **Dependencies:** `requirements.txt` keeps minimums (raised for python-multipart, pillow, pypdf, which I tested at
      the lock versions and the newest, not at the new floors); `requirements.lock` is exact and hashed for Python 3.11
      on Linux. Regenerate it with the command in its header; it does not cover Windows.
    - **CI:** read-only token, timeouts, run cancellation, and a second audit of the lock. I did not pin GitHub Actions
      to commit hashes.
    - **Downloads** now revoke the temporary link after 10 seconds instead of immediately.

44. **Copy and wording fixes (open).**
    - "Report this scam" is now "Share a suspected scam"; the .eml help no longer says we "verify who actually sent it"
      (a pass in an uploaded file is never counted). The mixed-.eml error now shows the server's own wording.
    - The upload label says "up to 5 files (PDF, image or .txt), or one .eml"; picking more than 5, or an .eml with other
      files, shows a note instead of silently dropping files.
    - **Left alone:** the `VITE_DEMO` sample buttons and "demo fixture" labels are off by default and point at files
      that no longer exist; I did not remove them because the frontend redesign will replace that screen.

45. **End-to-end tests rewritten (open).** The old browser test depended on demo samples, a synthetic company register
    and seeded reports, all removed on this branch, so it could not start. The new `frontend/playwright/app.spec.ts`
    uses no seeded data: it pastes a fictional fee-demanding offer (expects "High risk"), reports it, withdraws it,
    files a dispute, checks the trends and how-it-works pages, the .eml-with-other-files notice and the security
    headers, at desktop and phone width. It no longer takes screenshots into `docs/screenshots`, and it does not test the
    registry-match, struck-off or shared-sender cases (those are covered by backend tests and the eval).

46. **Community reporting stays on (decided by you).** There is no switch for it in the code; reporting is enabled
    whenever `INDICATOR_PEPPER` is set (without it, matching reports as "unavailable" and nothing is recorded). I did not add
    an off switch because you decided to keep it on; say if you want one as an emergency kill switch.

47. **Code-quality changes (open).**
    - The analysis pipeline moved out of the route into `app/services/offer_analysis.py` (read submission, run checks,
      store verdict) with a typed `CheckDict`; the route now only validates the request and maps errors to HTTP. Behaviour
      is unchanged (same tests, same eval).
    - Community lookup now loads each match's report in the same query (was one extra query per match) and fetches
      disputes in one query per indicator.
    - **One test assertion changed, on purpose:** `test_database_contains_no_raw_indicator_or_offer_text` asserted the
      digits "5000" were absent from stored rows, which fails by chance when those digits appear inside a timestamp or
      hash (about 1 run in 100). It now looks for "5000" as a whole word, which still catches any leaked amount.
    - **Not done:** the rest of the "typed evidence" idea (typing every check's extra keys) and dashboard-query tuning;
      not needed for correctness and I did not want to churn the scoring code before you review it.

48. **Rate limits behind a host (open).** Production start-up now requires `FORWARDED_ALLOW_IPS`, and the Docker command
    passes `--proxy-headers`, so visitors are told apart by their real address. Trusting `*` is only safe where the
    app cannot be reached except through the host's proxy; otherwise anyone could fake the header and dodge limits.
    Counters are still per process unless `RATE_LIMIT_STORAGE_URI` points at a shared store (Redis); the link-check
    allowance and daily budgets in `request_budget.py` stay per process (not moved to the shared store). Not tried against a real proxy.
    **Azure translation is not built:** it would send offer text to a third party, against the privacy rules, and the
    Hindi/Hinglish rules are written as native-language patterns instead.

49. **Review of Gemini's 20 audit commits (open).** Merged on top of my work; all tests, eval and end-to-end pass.
    - **Changes I accept:** GSTIN age claim limited to business-age wording; sentence split after "Ltd."/"Inc." before a
      capital letter; fee-suppression window narrowed to about 80 characters and "provide" removed; short offers no
      longer share one empty template signature; link-check TLS and landing-host fixes; IPv6 zone IDs and socket cleanup;
      one shared OCR deadline per submission; script/style text ignored in .eml HTML; batched community queries;
      rate limit checked before taking a worker slot; request-path purge throttled to once per 15 minutes per process
      (the hourly worker still runs); dead demo UI, unused scrapers and unused schemas removed.
    - **Behaviour change to know about:** in an uploaded .eml, a domain that appears only in a link in the letter (not a
      claimed sender email) no longer triggers the +15 "body domain differs from the From domain" signal. This avoids false
      alarms on Zoom or form links, but a letter that names only a website and no email address is no longer compared.
    - **A gap that survived the narrowing, now closed:** a stipend or salary mentioned within 80 characters still cancelled
      a fee ("stipend of 15000 and a laptop; you pay the BGV charges of 2000 rupees" passed). A nearby stipend no longer
      cancels a fee when the same stretch tells the candidate to pay; tests added for both directions.
    - **Deleted:** `scrape_reddit.py`, `scraper.py` and two collection scripts (hardcoded personal paths, unused by the
      app). They remain in git history if you want them back.
    - **Not changed (your call from Gemini's plan):** `community_alone_crossed_high` still caps community-only evidence at
      60 even when scam-chat wording also matched; I left that rule as written because the project rule says community
      evidence alone can never produce high risk and the scam-wording case needs a decision from you.
50. **Request for bank details or identity documents (open).** New check `personal_data_request`.
    - **Weights:** +20 when the text asks the candidate to send bank details (account number, IFSC, cancelled cheque,
      card or net-banking details); +10 when it asks for identity documents or certificates (Aadhaar, PAN, passport,
      voter ID, licence, photo, marksheets, original documents). Not added together: bank wins. Nothing here can reach
      high risk alone (the most it adds is 20); a payment demand still forces high risk.
    - **Always applied:** it does not depend on a payment demand, because scammers often collect documents first.
    - **Suppressions:** a request that is negated ("do not send ..."), or placed after joining ("bring originals on the
      day of joining"), does not count.
    - **False-positive risk, please review:** genuine HR letters sometimes ask for Aadhaar/PAN or bank details before
      the start date for payroll. That is why the weights are small and the wording says "usually ask only after an
      offer is accepted".
    - **Hindi/Hinglish patterns are narrow and need a native speaker to review.**
    - **Privacy:** the details name the families only (bank, documents); no offer text is echoed or stored.
    - Eval EC52 added; expected band (60, manual review) derived by hand before running.
51. **EasyOCR and PaddleOCR are now opt-in (open).** They cannot be interrupted once started, so a scanned image could hold
    a worker for as long as they like. They now run only with `HEAVY_OCR=1`; by default Tesseract (20 s hard limit per
    call, 90 s per submission) is the only image reader. Trade-off: if Tesseract is missing on a host and `HEAVY_OCR` is
    not set, image uploads return the existing "could not read" 422 instead of falling back. Production uses Tesseract
    (installed in CI and the Docker image), so nothing changes there. Tests cover off-by-default and opt-in.
52. **Credential requests are a third, stronger tier (open).** Passwords, PINs, OTPs, CVV and net-banking logins score +40 and are
    never cancelled by joining/onboarding wording (an earlier review showed "send your net-banking password after joining"
    produced no warning). Net-banking login moved out of the bank tier into this one. Asking verbs here exclude "enter" and
    "need", and "PIN code" (postal) is excluded, so a genuine portal message like "enter the OTP sent to your email" or an
    address request does not fire. Decided by the owner on 2026-11-28: this adds 40 and does not force high risk by itself; a payment demand
    still does that. If you want a credential request to force high risk too, it is a one-line change plus a rule in
    AGENTS.md. Eval EC53 added (80, high risk; derived by hand before running).
53. **Redis is now installable; two counters stay per process (open).** `redis` is in requirements.txt and the hashed lock
    (7.4.1; `limits` requires <8), and CI starts a Redis service for `tests/test_shared_rate_limit.py`, which proves two
    limiter instances share one count (skipped, not passed, when `REDIS_TEST_URL` is unset). The Web Risk daily budget
    and the per-client link-check allowance are still in memory per process; sharing them needs new code, so this is
    documented in the README rather than claimed fixed. Not yet checked: the Docker image with Redis on a real host.
54. **Per-check explanation text is no longer stored (open).** `check_results.details` now stays empty: those sentences can
    quote a submitted domain or registration number, which conflicted with a blanket "no identifiers stored" promise.
    The person still sees the full explanations in the response. Migration 011 clears the column for older rows. Nothing
    read that column back, so no feature is lost. Request-path purging (at most once per 15 minutes per process) is kept
    for now and is a candidate to remove when the hourly worker is the only purger, preparing for larger traffic.
55. **"Likely legitimate" is no longer the headline, and the evaluation rejects new dangerous misses (open, needs your call).**
    A review pointed out that a name-matching domain does not prove who owns it (EC41), so a green-sounding headline
    misleads. I chose the smaller of two fixes: the result page now says "No red flags found" with "Not proof: a copied
    registration number on a matching-looking domain would look the same. Confirm through the employer's own website
    before you pay or share documents". The returned band value stays "likely legitimate" so the API, eval and stored data
    do not change. `eval/run_eval.py` now exits 1 for any scam rated likely legitimate except EC41 (listed in
    `KNOWN_DANGEROUS_MISSES`). The stricter alternative (never produce this band without independent proof of domain
    ownership) has no independent source in this pipeline, so it would end the band entirely: 11 of the 19 legitimate eval
    cases would move to manual review. Frontend tests that asserted the old headline were changed to the new one on purpose.
56. **CodeQL alerts (open until merged).** The 8 alerts in the screenshot are on `main`. The two "workflow does not contain
    permissions" ones are already fixed on this branch (read-only `permissions:` at the top of ci.yml). The five
    polynomial-regex ones are fixed here: the account-number rule really did hang on a long run of spaces (checked: it timed
    out on 40,000 spaces), and the amount and abbreviation rules were rewritten to the same language without overlapping
    `\s*` groups (120,000 random strings gave identical matches before and after). The test-file alert was a set
    membership test flagged as a substring test; it now says so. CodeQL itself cannot run here, so confirm the alerts
    close after the merge and the next scan; new ones on other regexes are possible.

57. **Domain age now tries RDAP before WHOIS (open).** A domain-age check already existed (WHOIS, under 30 days fails), so
    this does not add a weight or change the score rules; it only improves how often a date is found. RDAP asks the
    registry's own server (found through IANA's bootstrap list) rather than a third-party redirector, so the domain is not
    handed to an extra company. Not added: any credit for an old domain, because a scammer can buy an aged domain.
    Unverified: coverage and rate limits of real registries (including .in); the sandbox had no network, so run
    `python -m scripts.live_checks` and tell me which of the four sample domains return a date. The in-memory cache is per
    process, like the other counters. Evaluation and tests disable RDAP so they stay offline.

58. **Campaign clustering through shared identifiers (open, needs your call).** A plain SQL join on the existing
    `community_indicators` table links reports that hold the same identifier. I did not add a graph database: this reads
    the same rows, adds no new personal data and no second purge path. Weight +15, below the +25 direct bucket, applied
    only when an identifier has exactly 2 reports on different days and the cluster reaches 4 reports. Honest weakness:
    this makes flagging cheaper for an attacker than the direct rule (2 reports that include a target identifier plus an
    already-large cluster, versus 3 reports). The damage is bounded: +15 at most, inside the 40 community cap, never high
    risk alone, and a company can dispute an identifier. One hop and a 30-identifier limit keep the query small. Reports
    stored under different key versions of the same identifier do not link. Tell me if you want the minimum raised to 3
    seed reports (which would make the rule inert, since 3 already scores directly).


59. **Correlated-signal cap tried and not adopted (open, needs your call).** "No registration number" (+20) and "no usable
    domain and no registration number" (+20) describe the same gap, so I tried capping the pair at +30. Measured result:
    EC32, EC46, EC47, EC48 and EC53 (strong task-scam or OTP wording with nothing to verify) fall from high risk to
    "verify manually", and four tests that pin those scores fail. The expected bands were derived from the scoring rules
    before the change, so I did not change them; the code change was reverted. The double count is real, but removing it
    makes the checker less firm on exactly the scams it exists to catch. Options: keep as is (recommended until an
    independently labelled set exists), or raise the strong-wording weight by the same 10 so those cases keep their band,
    which is a re-tuning that needs your decision.

60. **RDAP result for `.in` (reported by the owner, 2026-11-28).** The live check returned creation dates for `nixi.in` and
    `google.co.in`, so RDAP works for `.in` for at least those two. Two domains are not a coverage measure; other `.in`
    registrars' domains, rate limits under load and the data.gov.in and Web Risk checks (skipped: no keys) are still
    untested.

61. **Brand list widened from 13 to 42 brand names (open, needs your review).** Each added employer's website was opened and read on
    2026-12-01 to confirm the domain is the company's own; none of those pages named recruiter email domains, so
    "website domain" is what is recorded, not "recruiting domain". Left out on purpose: the banks (hdfcbank.com, icicibank.com
    and axisbank.com now redirect to hdfc.bank.in, icici.bank.in and axis.bank.in, so their domain sets are in flux; SBI and Kotak were not read), Airtel
    (only airtel.in was read), Zepto (page returned nothing), Zomato and Blinkit (not readable by the fetch tool; the Eternal
    page lists them as group brands, so only eternal.com is recorded), Tata (the group uses dozens of domains and a short
    list would fail real offers), CRED (cred.com may belong to someone else) and EY, SAP, L&T's "lnt" (too short or
    unverified). LTIMindtree redirects to ltm.com (rebrand, Feb 2026); both domains are listed. The edit-distance rule
    is switched off for eight brands (persistent, mphasis, cyient, eternal, reliance, mahindra, cisco, intel) because it
    would have flagged emphasis, client, external, alliance, disco and inter. Known remaining risk: a recruiter who writes
    from a domain that is not listed (for example Zoho's corporate mail domain) is called a lookalike only when the label
    is the brand plus extra words or a one-letter variant; other domains pass. Also, `email_auth` uses the same brand keys for
    display names in uploaded .eml files, so a display name that is just the word "Eternal" or "Persistent" from another
    domain adds +25 there.
62. **Foreign calling code on a domestic offer, +10 (open, needs your review).** New check `foreign_contact_number`
    (`app/services/contact_number.py`). It fires only when the offer looks Indian (rupee amount or an Indian company
    number) and the text has no Indian-format number at all. The weight is a guess, set low because overseas HR and
    remote roles are legitimate; it has not been measured against real offers. It does not use the TRAI 140/160 series or
    any lookup service (a carrier lookup would send a third party's phone number abroad). The row is left out of the
    result unless it fires, so it adds no "Not applicable" line to every result.
63. **Display-name rules replace the brand rule (open, needs your review).** The old +25 for a protected brand in an
    uploaded email's display name is gone; the rules in CLAIMS.md replace it. It uses a short set of role words
    (recruiting, hr, careers, talent, jobs, hiring, team and similar) to tell an organisation from a person's name, which is
    still a word list, but a stable one. The rules are my design from the research notes, with no published
    standard and untested thresholds. EC14 (an Amazon display name from an unrelated domain) still scores as before only
    because the display name matches none of the domain's letters.
64. **Live web search is on by default when a key is set (owner reviewed 2026-12-05; see entry 74).** The domain
    and (with a legal suffix) the company name are sent to Tavily on every check without a click. Tavily's terms bar
    storing or caching its content and I found no stated processing region, query-retention terms or DPA text, so nothing
    from results is stored or logged and the free tier should be assumed to log queries. Weight +15 is a guess. Fraud
    hits from a search are noisy (name collisions, complaint pages about genuine employers), so the effect is capped,
    needs 2 different reporting sites, and links are shown for the person to read. The budget is 30 credits a day (15 checks,
    about 900 credits a month on the free 1,000), per process.
65. **Institution matcher ships with 70 verified entries (open, needs your review).** `app/data/institutions.json` holds
    institutions whose own sites could be opened and named them. The +25 weight is a guess. The check
    reads the sender's domain only; it does not look at institution names in the letter's body.

66. **Every optional lookup is on by default (owner reviewed 2026-12-05; see entry 74).** `LINK_LOOKUPS`,
    `INFRA_AGE_LOOKUPS`, `CAREERS_PAGE_LOOKUPS`, `WEB_LOOKUP` and `RDAP_LOOKUPS` are on unless set to 0, false, off or no, and the link
    consent box is pre-ticked. This was your instruction for a GitHub-only project run locally. Link lookups therefore send
    minimised links to Google Web Risk without a click unless the person unticks the box; a pre-ticked box is weaker
    consent under DPDP than an unticked one. Tests set every switch to 0 so they stay offline.

67. **LLPIN snapshot results are informational and add no score (open, needs owner review).** The 2023–2024 India Data Portal snapshot has limited coverage and redacted fields. Exact LLPIN matches may show the snapshot name comparison; absence says nothing about registration. A name mismatch also adds no points because name variants and snapshot omissions cannot be distinguished reliably. Existing invalid LLPIN structure retains its existing +25. The downloaded CSV is local and git-ignored; displayed snapshot-derived information carries ODC-BY attribution.

68. **Institution table uses directly verified pages (open, needs owner review).** The table has 70 entries, dated 2026-12-05. An entry is included only when an institution-hosted page loaded and named the institution. Keys with common-word collision risk use longer forms (BITS Pilani, VIT Vellore, Delhi University, Indian School of Business). IIT Kharagpur, IIT Jodhpur, IIT Gandhinagar, IIT Goa, IIT Bhilai, NIT Durgapur, NIT Tiruchirappalli, NIT Raipur, NIT Manipur, NIT Andhra Pradesh, NIT Arunachal Pradesh, NIT Puducherry, IIM Bangalore, IIM Lucknow, IIM Rohtak and IIM Bodh Gaya were not added because the own-site page failed, timed out, or did not confirm the name. SRM, Jadavpur University and IIIT Delhi were not confirmed during this verification and remain absent.

69. **Careers-page name matching is informational only (open, needs owner review).** The check fetches only the sender domain's home and common careers paths using the existing bounded, pinned public-address HTTPS client. A page containing the claimed company name or CIN does not establish who controls the site, so it adds no score.

70. **No report graph is exposed (open, needs owner review).** Stored indicator rows can be joined to individual reports internally, but the current public design masks indicators and suppresses counts below five. A graph of report-level links would expose relationships not currently shown and could make small groups identifiable. Aggregate graph links cannot be calculated from the public aggregate response without adding a new endpoint and carefully designed suppression. No graph was added.

71. **Eval and weight sensitivity are lookup-free (open, needs owner review).** These local deterministic rule checks turn off link, infrastructure-age, careers, web-search, and RDAP lookups and clear the data.gov.in, Web Risk, and Tavily keys. Domain DNS and age are replaced by local mocks. The regular app defaults remain unchanged.

72. **Known employer domain tiers remain table-backed (open, needs owner review).** The code does not query Wikidata or use a Wikidata snapshot. Wikidata's P856 official-website property is CC0 structured data, but it does not itself prove which domain sends recruitment email and no reviewed local snapshot is present. The registry lookups used here do not return a company website field. Tavily search is a live third-party source and sends a company/domain query; a search hit is not domain ownership evidence. The app therefore labels only a match or difference against the existing 42-key table, and calls all other cases unverifiable. References: https://www.wikidata.org/wiki/Property:P856 and https://www.wikidata.org/wiki/Wikidata:Licensing.

73. **Audit findings not acted on (open, needs your review).** From an outside audit: the report dialog's three `report-title`
    ids are in mutually exclusive branches, so only one is in the page at a time; the withdraw and dispute inputs sit inside
    their `<label>` elements, which labels them; the insufficient-evidence bar has a platinum outline, so it is visible.
    Not built: composite database indexes and a SQL rewrite of `top_senders` (the sender rule needs per-report dates and
    dispute state, and the data is small), dropping the unused `offers` columns (a schema change for no user benefit),
    deleting the planning `.docx` files (yours to decide), and a spoken "Copied" notice (the result section is already a
    polite live region).

74. **Legal review status (owner statement, 2026-12-05).** The owner reports that a lawyer looked at the project and had
    no objection. No written opinion is in the repository and the scope of the review is not recorded, so this file
    cannot say which points it covered. Entries 64 and 66 are marked reviewed on that basis. The wording in
    `docs/PRIVACY_DESIGN.md` ("Honest limits and legal review") is unchanged. Add the lawyer's written opinion, or
    its date and scope, here when available.

75. **Research suggestions (six): what was built and what was not (open, needs your review).** Built: the data-sources panel now
    covers the institution table and LLP snapshot with dates and coverage limits, the per-check freshness text no longer
    carries a hand-typed date, the README says no accuracy rate is claimed, and each check in the Evidence table and the downloaded report now states how fresh its data is and what its result does not establish (`limits` in `evidence_meta`). Already present: per-check source,
    freshness and confidence, per-evidence next steps in the checklist, and result advice to confirm the employer through contact details found independently (`build_user_guidance`); the dispute and withdraw pages are the correction path. Not built: a human review queue before
    reports become public (public output is already limited to aggregate thresholds; a queue needs new storage and a
    reviewer), and links to employers' own offer checkers (a hand-kept table of URLs, which this project is moving
    away from; the URLs were not opened here). Revisit if a reviewer or a verified employer list becomes available.

76. **Audit findings fixed or answered (open, needs your review).**
    Fixed: reports from older consent versions no longer affect scoring (this also drops them from indicator matching,
    so any future consent bump stops all older reports counting); web search now needs the same per-check box as link
    lookups, and the box names Tavily (the box stays pre-ticked, as you decided); resolved disputes are kept 12 months
    after resolution and only unresolved ones are deleted at 180 days; a new dispute is stored once per accepted key
    version (disputes made before this change cover only the key version current at the time); registrable domains
    come from the Public Suffix List (including its hosting-provider section, so each github.io or blogspot.com site is separate) through the `publicsuffixlist` package; the home page now mentions
    the anonymous trend count; the unverified-file wording for reported authentication failures.
    Not changed: a reported authentication failure still scores +30, because the only person who can put a failure into
    an uploaded file is the person uploading it, and it is now labelled unverified. Scaling limits and the aggregate and
    poisoning limits are documented, not solved. Not run here: the Docker build, production proxy behaviour and live
    lookups.

77. **OCR readings are confirmed before the checks run (open, needs your review).** When the body and footer OCR
    passes read a website/email domain or a CIN/GSTIN differently, `/analyze` now stops after reading the document and
    returns `status: "needs_confirmation"` with the candidate values. No check runs and nothing is stored. The page asks
    the person to pick a candidate or type the printed value, then sends the request again with `confirmed_domain` /
    `confirmed_registration`, or with `skip_ocr_confirmation` to leave the disputed values out. Replaces the earlier
    flow, where the full result was shown first and the confirmation sat at the bottom of the result page. The two
    always-visible "Company website or email domain" and "Company CIN or GSTIN" fields on the result page were removed.
    Cost: the confirmed request reads the document again, so an upload that needs confirmation is OCR'd twice and
    spends two Cloud Vision calls if cloud OCR is on. Uploads whose readings agree, and pasted text, are read once.
    Only disagreement or a value seen in one pass triggers the prompt; a value both passes read the same way is not
    asked about, even if OCR got both wrong. Not run here: Tesseract, so no real image was read; the tests replace the
    OCR step.

78. **VIT Pune placement cell restored with simulated data (open, needs your review).** Branch
    `confirm-ocr-before-check`. Each point below is a choice you may want to change:
    - **Exact counts are disclosed.** From 3 reports on, the community check says "This UPI ID (careerd•••@ybl) has
      been flagged in 6 reports from VIT Pune students." The privacy design previously said details use buckets only
      and never disclose exact counts. Anyone holding a letter that names a reported indicator now learns its exact
      count. Scoring and the "Why" row still use the 3+/10+ buckets.
    - **`DEMO_MODE=1` is allowed in production.** The startup check that refused it was removed so the VIT Pune demo
      can be deployed. A production deployment with it set shows simulated reports to every visitor (always labelled).
    - **Consent version 5 drops version-4 reports.** Matching and the page count only the current consent version, so
      every real report given under version 4 stops counting. Reverse by accepting 4 alongside 5 in `lookup_community`,
      `top_senders` and the weekly counts.
    - **Seeded values in real namespaces.** `placement.desk.vit@gmail.com`, `careerdesk.fees@ybl`,
      `laptopkit.dispatch@okaxis` and `jobverify.payments@paytm` are made up, but those addresses could belong to real
      people. They are shown only masked and labelled "(simulated demo data)". Not checked against any real directory.
    - **The masked UPI form differs from the task text.** The task's example was `care••••@ybl`; the existing
      `masked()` gives `careerd•••@ybl` (first 7 characters). `masked()` was kept unchanged.
    - **"Why" row and complaint summary keep buckets** ("Reported in 3+ separate reports"); only the check details
      give the exact count.
    - ~~`/demo/*.txt` sample letters ship in every frontend build~~: superseded by #80 (removed; letters are
      bundled into the `VITE_DEMO=1` build only).
    - ~~No synthetic registry or demo DNS fixtures~~ and ~~no PDF for the gmail placement-desk letter~~: superseded
      by #79.
    - **On phones the senders table keeps a 680px minimum width** and scrolls sideways instead of wrapping each column.
    - **`/trends/*` kept as aliases** of `/placement-cell/*`, hidden from the OpenAPI schema.

79. **Demo letters, fixed demo DNS and the fictional company register in run_demo (open, needs your review).**
    - **Fixed DNS answers in the demo server.** `scripts/run_demo_server.py` patches the resolver in-process so only
      the 5 fictional company domains answer MX/SPF/DMARC and report no registration date; every other lookup is live.
      The patch lives in a script, not in the app, so the app itself has no demo-DNS code path. It prints a banner on
      the console, but the website does not say these domains' answers are fixed.
    - **The fictional register is loaded unlabelled.** As requested, `tests/fixtures/offers/company_registry.csv` is
      loaded without the SYNTHETIC label, so the site shows ordinary register wording ("Company registry match",
      "MCA registry pass" in the "Why" row, `registry_source: mca_csv`) for made-up companies. The presenter has to
      say the companies are fictional. Reverse by loading with a synthetic marker and showing it on the result.
    - **Scores locked by test.** `tests/test_demo_letter_scores.py` asserts band and score for the 12 letters (13 since #81) under the
      demo's DNS, register and seeded reports. The values were given by the owner; each matched on the first run, in
      tests and against the running demo.
    - **New PDFs and the header size.** `scripts/make_demo_pdfs.py` (restored) writes only missing PDFs unless
      `--force`, and now shrinks a header line that does not fit to the largest 0.5 pt step that does (15 pt for the
      IIT letter). The 7 existing PDFs regenerate byte-identically. The new PDFs are not in `tests/fixtures/offers`,
      so the CI-only OCR robustness test does not cover them.
    - **Link-check allowance during a demo.** Link lookups share an hourly per-connection allowance; after many
      checks in an hour the result says link checks were skipped. Seen while taking the demo screenshots. Changed by
      #81 (run_demo sets `LINK_CHECKS_PER_HOUR=500`).
    - The fixed-DNS rule above ("every other lookup is live") was narrowed by #81.

80. **One-click demo letters picker (open, needs your review).**
    - **Only in a `VITE_DEMO=1` build.** The picker and the letter texts are bundled from `fixtures/demo` with
      `import.meta.glob(..., '?raw')`; a normal build contains neither (`frontend/src/build.test.ts` builds both ways).
      To keep normal builds free of letter text, `frontend/public/demo/` and the backend's `/demo` mount were removed.
    - **`run_demo` rebuilds `frontend/dist` with `VITE_DEMO=1` on every start** (a few seconds). Afterwards that dist is
      a demo build: `scripts/run_local.ps1` or anything else serving `frontend/dist` shows the picker until the next
      normal `npm run build`.
    - **The picker also sits at the top of the result page**, so letters can be run back to back; a click clears the
      shown result and returns to the check page with the new letter while it runs.
    - **Number keys 1–8** are ignored in text fields, with Ctrl/Alt/Meta, while a check runs and while a dialog is open.
    - **A demo click waits for `/config`** before checking, so link and web lookups follow the same default as pressing
      "Check offer" (the pre-ticked box).
    - **Playwright now runs the backend through `scripts/run_demo_server.py` with the fictional register**, as run_demo
      does, and serves the demo build on a second Vite server (port 5174) for `demo.spec.ts`; `app.spec.ts` stays on
      the normal build. In CI this needs live DNS for every name except the 5 fictional domains (since #81: every
      non-`.example` name).

81. **Demo `.example` names answer NXDOMAIN in the demo server (open, needs your review).**
    - **Why it changed.** On a network whose resolver timed out or returned no nameservers, the live lookup for
      `emberlake-hr-desk.example` failed instead of answering NXDOMAIN, the domain check became
      "insufficient_information" and `demo_emberlake_lookalike_bank` scored 60 instead of 95.
    - **What `scripts/run_demo_server.py` does now.** The 5 fictional company domains keep their fixed answers; every
      other `.example` name (and its `_dmarc.` record) raises NXDOMAIN without a network call (RFC 2606 reserves
      `.example`, so this is the real answer); WHOIS/RDAP return None for every `.example` name without a network
      call. Every non-`.example` name stays live. App code is unchanged.
    - **Link-check allowance.** `run_demo.bat` / `run_demo.ps1` set `LINK_CHECKS_PER_HOUR=500` for the demo process
      only, so a demo run does not hit "Link checks were skipped because this connection has used its hourly
      allowance". The app default (5) is unchanged.
    - **13th letter scored.** `registry_name_match_quillmere` was added to `tests/test_demo_letter_scores.py` as
      likely legitimate, 0 (derived by hand: registry match Active −10, domain passes −10, no risk points, identity
      guard met), so all 13 letters in `fixtures/demo` are locked. `tests/test_demo_letters_bad_network.py` runs all
      13 through `install_demo_dns()` with every live DNS query timing out.
