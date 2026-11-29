# Design for approval: optional offer donation (NOT BUILT)

Status: a proposal for the owner to approve or change. Nothing here is implemented. Today the app stores no offer text, and
`docs/PRIVACY_DESIGN.md` stays the rule until this is approved and that file is updated.

## Why
The project has no independently labelled data. Without it we cannot measure accuracy, fit or check weights, or find the
scams the rules miss. A donation lets a student choose to help, and later say how the offer turned out.

## What a student sees
After a result, an unticked box:
"Let the project keep this offer to improve the checker. We remove your name, phone number, email address and bank details
first. You can delete it any time with a code we show you. Keeping it is optional and does not change your result."
A second, separate choice later (via the delete-code page): "Tell us how it turned out: it was a scam / it was genuine /
I don't know."

## What is kept, only when the box is ticked
- The offer text after automatic redaction of: personal names, emails, phone numbers, UPI IDs, account and Aadhaar/PAN
  numbers, URLs' query strings. Redaction runs before anything is written; the original is never stored.
- The result band and score, the rule version, the date (day only), and the optional outcome label.
- Not kept: file names, email headers, IP address, device details, anything about the student.
- Company names and the employer's contact domain stay (they are the thing being judged), unless the student unticks
  "keep the employer's name".

## Limits and the honest weakness
Automatic redaction misses things (names inside prose, nicknames, addresses). So: a student preview of exactly what will be
kept, with an edit box, before saving; redaction tests with synthetic examples; and a standing note that redaction is best
effort, not anonymisation.

## How long and how it is deleted
Kept for 12 months unless deleted sooner (proposal). Delete with the code shown on screen; deletion removes the row and
any derived rows. Backups follow the same expiry. A purge job removes expired rows daily and logs only counts.

## Who can see it
Project maintainers only, through a database role that cannot export other tables. Never published, never sold, never sent
to a third-party model. Use is limited to: building the labelled test set, checking rules, and fixing misses.

## DPDP points to settle before building
Notice wording and consent record (version, time, no identity); purpose limitation as written above; storage limitation
(12 months); the rights to withdraw and erase; breach handling; whether students under 18 are affected (the product's
audience includes them, and the Act has extra duties for children's data). Needs a lawyer's read; this document is not
legal advice.

## Build outline once approved
1. Consent text and a version constant; 2. redaction module with tests; 3. one new table (text, band, score, rule version,
day, outcome, delete-code hash, expiry); 4. endpoints: donate, preview, delete, label; 5. daily purge; 6. update
PRIVACY_DESIGN.md, CLAIMS.md and the privacy page first; 7. admin export of a labelled set with no student data.

## Decisions for the owner
Retention period; under-18 handling; whether outcome labels are asked at all; who holds the maintainer database role.
