# Task: fill app/data/institutions.json with verified Indian institution domains

Read AGENTS.md first and follow it exactly (never invent data; `.example` for fictional domains; never loosen a test; work
on a NEW branch from the current branch; one commit per numbered item; run the full test suite and `eval/run_eval.py`;
push with a plain `git push`).

Context: `app/services/institution_match.py` fails a sender domain that is named like a listed institution but is not
that institution's domain (+25). It reads `app/data/institutions.json`, which has only IIT Hyderabad. The check only works
for institutions in the table.

1. Add entries for: all IITs, all IIMs, the 31 NITs, IIITs (Allahabad, Hyderabad, Bangalore, Delhi), IISc Bangalore,
   BITS Pilani, VIT Vellore, SRM, Manipal, Anna University, Delhi University, JNU, Jadavpur, Savitribai Phule Pune
   University, and the ISB. For each one OPEN THE INSTITUTION'S OWN WEBSITE and confirm the domain from the page (the
   page must name the institution). Record: `key` (the common short name, lowercase, e.g. "iitb"), `names` (short and
   full name, lowercase), `domains` (every registrable domain the institution's own site uses; include a second domain
   only if the site itself shows it, e.g. a redirect or its email domain), `verified_on` (today's date), `source`
   (the https URL you opened). Skip any institution whose site you cannot open, and list the skipped ones in the report.
   Do not take domains from memory, from search snippets, or from Wikipedia alone.
2. Keys of 4 characters or fewer match only as a whole word or label; keys of 5+ also match one letter away. Check each
   new key for a false-positive risk: a key that is an ordinary English word or a common abbreviation (for example "nit",
   "bits", "sastra") would flag unrelated domains. Where it would, keep only the full name in `names` and use a longer
   `key`, and record each decision in `docs/JUDGMENT_CALLS.md` as a new numbered entry marked open.
3. Add tests in `tests/test_institution_match.py` using a monkeypatched fictional table only (`.example` domains), plus
   one test that loads the real file and asserts that no two institutions share a domain, no `key` is shorter than 3
   characters, and every entry has all five fields with an https `source`.
4. Run the full suite and the eval; the eval must be unchanged apart from any new cases (derive expected results by
   hand first). Update CLAIMS.md's "Institution lookalike domains" entry with the number of institutions listed.
5. Report: commits, test and eval results, CI result, institutions skipped and why, judgment calls to review.
