# Local demo checklist — 12 Dec 2026

- [ ] Start the local app with `scripts/run_local.ps1` and confirm the page and `/health` load.
- [ ] Generate the three fictional samples with `python scripts/seed_demo.py`.
- [ ] Check the clean fictional offer and review the evidence checklist.
- [ ] Check the payment-demand sample and confirm it is high risk.
- [ ] Upload the spoofed `.eml` sample and review sender-authentication results as untrusted input.
- [ ] Add one missing item and confirm the new result reflects the combined offer.
- [ ] Check an offer with no company identifier and review the abstention/manual-review outcome.
- [ ] Confirm a missing data.gov.in key is reported as skipped or unavailable, not as a pass.
- [ ] Confirm a missing Google Web Risk key is reported as unavailable while other link checks are described accurately.
- [ ] Review the LLPIN snapshot wording and ODC-BY attribution when a local snapshot is configured.
- [ ] Review that 1930 and cybercrime.gov.in appear once on a high-risk result.
- [ ] Check the result page at desktop width and 390 px width.

VIT Pune placement cell (simulated data; see `fixtures/demo/README.md`):

- [ ] Start the demo with `run_demo.bat` or `run_demo.ps1` (sets `DEMO_MODE=1` and seeds the simulated reports).
- [ ] Paste `fixtures/demo/scam_shared_upi_corvane.txt`; confirm High risk and, directly under "Reports from other
      job seekers", "This UPI ID (careerd•••@ybl) has been flagged in 6 reports from VIT Pune students (simulated
      demo data)."
- [ ] Paste `fixtures/demo/scam_gmail_placement_desk.txt`; confirm the email warning with 12 reports.
- [ ] Open **Placement cell**; confirm the "Demo data: ... not real student reports." banner, the "Simulated" tags,
      the disputed sender, and that the 2-report sender (at `talentbridge-jobs.example`) is absent.
- [ ] Click **Export warning list**; confirm the CSV has masked values only and says `simulated demo data`.
- [ ] Tell the audience the reports are simulated and every company and address is fictional.
- [ ] Without `DEMO_MODE=1` (`scripts/run_local.ps1`), confirm the placement cell page shows no simulated senders and
      no banner.
- [ ] Verify that no offer text, filenames, candidate details, or email headers appear in saved records or logs.
- [ ] Stop the frontend and backend processes after the demo.
