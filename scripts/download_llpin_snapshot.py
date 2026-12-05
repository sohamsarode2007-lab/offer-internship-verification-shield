"""Download the public LLP registrations snapshot to the local, ignored data directory."""

import csv
import io
import urllib.request
from pathlib import Path

from app.services.llpin_snapshot import DEFAULT_PATH, RESOURCE_ID, SOURCE_URL

DOWNLOAD_URL = ("https://ckandev.indiadataportal.com/dataset/91d60f24-6a02-4d98-b8f4-2a4c6478c013/"
                f"resource/{RESOURCE_ID}/download/limited_liability_partnershipllps_company_registrations_new.csv")


def main() -> int:
    request = urllib.request.Request(DOWNLOAD_URL, headers={"User-Agent": "offer-verification-shield/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        content = response.read(30 * 1024 * 1024 + 1)
    if len(content) > 30 * 1024 * 1024:
        raise SystemExit("Snapshot is larger than the 30 MiB safety limit")
    fields = next(csv.reader(io.StringIO(content.decode("utf-8-sig"))))
    normalized = {f.strip().casefold() for f in fields}
    if not ({"llpin", "llp identification number"} & normalized) or not ({"llp_name", "llp name"} & normalized):
        raise SystemExit("Downloaded file does not have the expected LLPIN and LLP name columns")
    DEFAULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_PATH.write_bytes(content)
    print(f"Saved local snapshot to {DEFAULT_PATH}; source: {SOURCE_URL}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
