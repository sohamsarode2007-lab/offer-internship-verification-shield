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

- [ ] Start the demo with `run_demo.bat` or `run_demo.ps1` (sets `DEMO_MODE=1`, loads the fictional company register,
      seeds the simulated reports) and confirm it prints "DEMO: fixed DNS answers for 5 fictional .example domains;
      every other .example domain answers 'does not exist'; all other lookups are live."

Demo order (click the numbered **Demo letters (fictional)** buttons, or press keys 1–8 with the cursor outside the
text box; scores locked by `tests/test_demo_letter_scores.py`):

- [ ] 1. `legit_emberlake` (0, "No red flags found"): a genuine offer.
- [ ] 2. `demo_kothrud_gmail_small_firm` (50, insufficient evidence): a genuine small firm on Gmail, verify rather
      than accuse.
- [ ] 3. `registry_struck_off_tarnwick` (31, insufficient evidence; upload the PDF): the company is struck off.
- [ ] 4. `registry_cin_mismatch_halvorn` (31, insufficient evidence): the CIN belongs to another company.
- [ ] 5. `demo_fake_iit_placement` (75, high risk): no money asked, but it pretends to be a college.
- [ ] 6. `demo_emberlake_lookalike_bank` (95, high risk): copies a genuine company's name to get bank details.
- [ ] 7. `scam_fake_govt_scheme_fee` (100, high risk): fee, 24-hour deadline, Gmail.
- [ ] 8. `scam_gmail_placement_desk` (100, high risk): fee, flagged in 12 reports.
- [ ] 9. Placement cell page: the reported senders.
- [ ] Extras if time allows (the **More** buttons): `demo_quillmere_genuine` (0), `scam_shared_upi_corvane` (100),
      `demo_telegram_task_job` (100), `legit_brightpath_young_startup` (31).
- [ ] Confirm a normal build has no picker: `scripts/run_local.ps1` shows no "Demo letters (fictional)" row.

Checks on the simulated reports:

- [ ] Click **Corvane UPI deposit** (More); confirm High risk and, directly under "Reports from other
      job seekers", "This UPI ID (careerd•••@ybl) has been flagged in 6 reports from VIT Pune students (simulated
      demo data)."
- [ ] Click **8 Placement desk on Gmail**; confirm the email warning with 12 reports.
- [ ] Open **Placement cell**; confirm the "Demo data: ... not real student reports." banner, the "Simulated" tags,
      the disputed sender, and that the 2-report sender (at `talentbridge-jobs.example`) is absent.
- [ ] Click **Export warning list**; confirm the CSV has masked values only and says `simulated demo data`.
- [ ] Tell the audience the reports are simulated and every company and address is fictional.
- [ ] Without `DEMO_MODE=1` (`scripts/run_local.ps1`), confirm the placement cell page shows no simulated senders and
      no banner.
- [ ] Verify that no offer text, filenames, candidate details, or email headers appear in saved records or logs.
- [ ] Stop the frontend and backend processes after the demo.
