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
in `data/demo/indicator_pepper.txt` on first run, seeds the simulated reports and checks with
`scripts/seed_demo_reports.py` (safe to repeat), builds the frontend if `frontend/dist` is missing,
and starts one server for the API and website. `data/demo/` is git-ignored; delete it to start
fresh (simulated reports are dated relative to the day they are first seeded).

The demo uses live DNS: the `.example` domains in the letters never resolve, so their domain check
fails, which is the correct live behaviour. There is no demo company registry.

## Walkthrough

Paste a letter's text (the same files are served at `/demo/<file>.txt` by a built frontend), or
upload the matching PDF.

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
| `registry_name_match_quillmere.txt` / `.pdf` | Letter quoting a CIN; no demo registry is loaded, so it is not matched |
| `registry_struck_off_tarnwick.txt` / `.pdf` | Letter quoting a CIN of a fictional struck-off company; not matched without a registry |
| `registry_cin_mismatch_halvorn.txt` / `.pdf` | Letter quoting another company's CIN; not matched without a registry |
| `scam_shared_upi_corvane.txt` / `.pdf` | Deposit demand to a UPI ID in the simulated reports |
| `scam_gmail_placement_desk.txt` | Onboarding charge from a gmail "placement desk" address in the simulated reports (no PDF) |
| `simulated_senders.csv` | The simulated VIT Pune reports |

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
