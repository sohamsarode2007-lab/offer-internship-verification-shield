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
- [ ] Verify that no offer text, filenames, candidate details, or email headers appear in saved records or logs.
- [ ] Stop the frontend and backend processes after the demo.
