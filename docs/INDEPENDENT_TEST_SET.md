# Collecting an independent labelled test set

The current evaluation examples are author-written probes, not an accuracy sample. No independent labelled Indian job-scam dataset is included.

## Collection target

Collect at least 300 distinct offers before using the set to estimate performance. Include confirmed scams, confirmed legitimate offers, and unresolved cases; keep unresolved examples out of binary accuracy calculations. Include multiple sectors, languages, regions, offer channels, and scam patterns. Split by campaign or employer so near-duplicates cannot cross train/evaluation partitions.

## Labelling protocol

Two reviewers independently label each offer as scam, legitimate, or unresolved using a written evidence rubric. Reviewers record the basis and confidence without copying candidate identity or contact details into the dataset. A third reviewer resolves disagreements. Preserve the original label decisions and adjudication separately.

## Sources and consent

Use offers submitted with informed consent, public advisories whose reuse terms permit it, or records obtained through a documented lawful process. Do not scrape private groups or reuse personal messages without permission. Remove candidate names, email addresses, phone numbers, bank details, and unique identifiers before storage. Record source permissions, collection date, retention deadline, and withdrawal process.

## Evaluation

Freeze the set before tuning. Keep a campaign-separated holdout, publish the rubric and class counts, and report precision, recall, false-positive rate, confidence intervals, and unresolved cases. Do not claim representativeness beyond the collection sources.
