# Demo documents and simulated VIT Pune reports

Everything in this folder is **synthetic**. Every company, scheme, person, registration number,
phone number, account number and `.example` domain is fictional, and every report is simulated:
no real student made it.

## Run the demo

From the repository root:

```bat
run_demo.bat
```

or in PowerShell:

```powershell
.\run_demo.ps1
```

Then open **http://127.0.0.1:8000**. Stop it with Ctrl+C.

The script needs `.venv` (Python 3.11 with `requirements-dev.txt`) and npm on PATH. It sets
`DEMO_MODE=1`, uses the SQLite database `data/demo/demo.sqlite3`, creates a random indicator pepper
in `data/demo/indicator_pepper.txt` on first run, loads the fictional company register
(`tests/fixtures/offers/company_registry.csv`, 13 made-up companies) into `data/demo_registry.sqlite3`
and points `MCA_DB_PATH` at it, seeds the simulated reports and checks with
`scripts/seed_demo_reports.py` (safe to repeat), builds the frontend with `VITE_DEMO=1` on every
run (this adds the demo letters picker), and starts one server for the API and website with
`scripts/run_demo_server.py`. `data/demo/` and `*.sqlite3` are git-ignored; delete `data/demo/` to
start fresh (simulated reports are dated relative to the day they are first seeded).

The demo build bundles the letter texts from this folder (`frontend/src/demoLetters.ts`), so a click
needs no network fetch and the texts cannot drift from these files. A normal build (no `VITE_DEMO`)
contains neither the picker nor any letter text; `frontend/src/build.test.ts` checks both builds.
After running the demo, `frontend/dist` is a demo build until the next normal `npm run build`.

`scripts/run_demo_server.py` prints "DEMO: fixed DNS answers for 5 fictional .example domains; every
other .example domain answers 'does not exist'; all other lookups are live." Only
`emberlakeanalytics.example`, `brightpathedtech.example`, `quillmeresoftware.example`,
`tarnwicklogistics.example` and `halvornfintech.example` answer MX, SPF and DMARC. Every other
`.example` name (such as a scam letter's made-up domain) answers "does not exist" (NXDOMAIN) without a
network lookup, so a slow or filtering network cannot change a letter's score. WHOIS/RDAP report no
registration date for any `.example` name. Every non-`.example` name goes to the real resolver.
`run_demo` also sets `LINK_CHECKS_PER_HOUR=500` for the demo process, so repeated letters are not cut off
by the hourly link-check allowance. The fictional register is loaded as an ordinary
company list (not labelled synthetic), so its matches read like any register match: tell your
audience the companies are fictional.

## Demo order

On the check page, under the text box, **Demo letters (fictional)** has one button per letter: one
click fills in the letter, runs the check and shows the result; click the next button to run the
next letter (the old result is cleared first). Keys **1–8** run the numbered letters when the cursor
is not in a text field. You can still paste a letter's text or upload its PDF. Scores are locked by
`tests/test_demo_letter_scores.py`.

| Key | Button |
|---|---|
| 1 | Emberlake: genuine offer |
| 2 | Kothrud: small firm on Gmail |
| 3 | Tarnwick: struck-off company |
| 4 | Halvorn: borrowed CIN |
| 5 | Fake IIT placement cell |
| 6 | Emberlake HR Desk: lookalike |
| 7 | Government scheme fee |
| 8 | Placement desk on Gmail |
| More | Quillmere genuine, Corvane UPI deposit, Telegram task job, BrightPath startup |

| # | Letter | Score | Story |
|---|---|---|---|
| 1 | `legit_emberlake` | 0, likely legitimate ("No red flags found") | A genuine offer: register match, Active, domain works, no fee |
| 2 | `demo_kothrud_gmail_small_firm` | 50, insufficient evidence | A genuine small firm on Gmail: verify rather than accuse |
| 3 | `registry_struck_off_tarnwick` | 31, insufficient evidence | The company is struck off (show the PDF upload) |
| 4 | `registry_cin_mismatch_halvorn` | 31, insufficient evidence | The CIN belongs to another company (Ashcombe Data Labs) |
| 5 | `demo_fake_iit_placement` | 75, high risk | No money asked, but it pretends to be a college (not iitb.ac.in) |
| 6 | `demo_emberlake_lookalike_bank` | 95, high risk | Copies a genuine company's name to get bank details; domain flagged in 5 reports |
| 7 | `scam_fake_govt_scheme_fee` | 100, high risk | Fee, 24-hour deadline, Gmail |
| 8 | `scam_gmail_placement_desk` | 100, high risk | Fee, sender flagged in 12 reports |
| 9 | **Placement cell** page | | The reported senders (see below) |

Extras if time allows:

| Letter | Score | Story |
|---|---|---|
| `demo_quillmere_genuine` | 0, likely legitimate | Genuine offer that mentions bank details for joining day without asking for them now |
| `scam_shared_upi_corvane` | 100, high risk | Security deposit to a UPI ID flagged in 6 reports |
| `demo_telegram_task_job` | 100, high risk | Telegram paid-task scam; its email and UPI ID are each flagged in 3 reports |
| `legit_brightpath_young_startup` | 31, insufficient evidence | Genuine-looking young startup with no registration number |

Screenshots of the 8 letters and the placement cell page, taken from the running demo:
`docs/screenshots/demo-<letter>.png` and `docs/screenshots/demo-placement-cell.png`.

## Walkthrough of the simulated reports

1. **Corvane internship** (`scam_shared_upi_corvane.txt`): a security deposit by UPI to
   `careerdesk.fees@ybl`. Result: 100, High risk. Directly under "Reports from other job seekers"
   it shows: "This UPI ID (careerd•••@ybl) has been flagged in 6 reports from VIT Pune students
   (simulated demo data)." The raw UPI ID is never shown.
2. **Campus placement desk** (`scam_gmail_placement_desk.txt`): an onboarding charge, with queries
   sent to `placement.desk.vit@gmail.com`. Result: 100, High risk, and "This email address
   (pl•••@gmail.com) has been flagged in 12 reports from VIT Pune students (simulated demo data)."
3. Click **Share a suspected scam** to show the consented report flow (consent version 5 tells the
   student that the VIT Pune placement cell page shows the details in masked form).
4. Open **Placement cell**. The banner says the reports are simulated. "Senders targeting VIT Pune
   students" lists 9 senders, each tagged "Simulated" with "Flagged in N reports from VIT Pune
   students": `careerd•••@ybl` has 6 (7 if you reported it in step 3). The sender with only 2
   reports is not shown, and `nimbuslearn-hiring.example` is marked "Disputed by the company,
   under review".
5. Click **Export warning list** to download the list as CSV (masked forms only, with a
   `simulated` column).
6. **How it works**: what each check does and does not prove.

## Files

| File | Pattern it demonstrates |
|------|-------------------------|
| `legit_emberlake.txt` / `.pdf` | Established private company: valid-structure GSTIN + CIN, company domain, explicit no-fee statement |
| `legit_brightpath_young_startup.txt` / `.pdf` | Genuine-looking young startup with no GST registration |
| `scam_fake_govt_scheme_fee.txt` / `.pdf` | Fake government scheme demanding a "refundable" verification fee via bank/UPI, with urgency |
| `registry_name_match_quillmere.txt` / `.pdf` | CIN matches an Active company with the same name in the fictional register |
| `registry_struck_off_tarnwick.txt` / `.pdf` | CIN belongs to a fictional company whose register status is Struck Off |
| `registry_cin_mismatch_halvorn.txt` / `.pdf` | Offer claims one company but quotes the CIN of a different fictional company |
| `scam_shared_upi_corvane.txt` / `.pdf` | Deposit demand to a UPI ID in the simulated reports |
| `scam_gmail_placement_desk.txt` / `.pdf` | Onboarding charge from a gmail "placement desk" address in the simulated reports |
| `demo_kothrud_gmail_small_firm.txt` / `.pdf` | Genuine-sounding small studio that has no company email yet |
| `demo_fake_iit_placement.txt` / `.pdf` | Fake institute placement cell on a lookalike domain, asking for name, college and CGPA, no fee |
| `demo_emberlake_lookalike_bank.txt` / `.pdf` | Lookalike of Emberlake asking for bank, Aadhaar and PAN details before joining |
| `demo_telegram_task_job.txt` / `.pdf` | Telegram paid-task scam with an activation fee by UPI |
| `demo_quillmere_genuine.txt` / `.pdf` | Genuine Quillmere offer; bank details collected in person on joining day |
| `simulated_senders.csv` | The simulated VIT Pune reports |

The PDFs are generated from the `.txt` files by `scripts/make_demo_pdfs.py` (reportlab, A4; only
missing PDFs unless `--force`). `tests/test_demo_documents.py` checks that each PDF scores exactly like
its `.txt`.

The PDFs have a real text layer, so PDF uploads need no OCR. Image uploads need Tesseract OCR
installed locally.

## Simulated reports (`simulated_senders.csv`)

10 fictional senders, 53 reports, spread over the last 12 weeks in campaign-like waves
(`WEEKLY_REPORTS` in `app/services/demo_seed.py` sums to the same total):

| Key | Type | Reports | Notes |
|---|---|---|---|
| `gmail_placement_desk` | email | 12 | gmail "placement desk" impersonator |
| `quillmere_lookalike` | domain | 9 | lookalike `.example` domain |
| `upi_careerdesk` | UPI | 6 | security deposit (Corvane letter) |
| `upi_laptopkit` | UPI | 5 | training or kit fee |
| `emberlake_lookalike` | domain | 5 | lookalike `.example` domain |
| `phone_recruiter` | phone | 4 | fake phone `+91 98765 43210` |
| `disputed_domain` | domain | 4 | disputed by the company |
| `upi_jobverify` | UPI | 3 | registration fee |
| `campus_drive_email` | email | 3 | `.example` address |
| `below_threshold` | email | 2 | never shown (below 3 reports) |

With `DEMO_MODE=1` and an `INDICATOR_PEPPER`, `scripts/seed_demo_reports.py` writes them exactly
like consented reports (peppered HMAC, masked form, week, category, current consent version, trend
observation), flagged `is_demo`. It also seeds 500 simulated checks (week, band and category only)
so the weekly chart and category table are populated. Seeding is idempotent and refuses to run
without `DEMO_MODE=1`.

Without `DEMO_MODE=1` the simulated rows are invisible everywhere. With it, real and simulated
reports both count, and every place that shows simulated rows labels them (banner, "Simulated"
tag, "(simulated demo data)").

The gmail, `@ybl`, `@okaxis` and `@paytm` values use made-up local parts in real namespaces; they
are only ever shown masked and labelled simulated.
