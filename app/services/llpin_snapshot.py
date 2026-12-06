"""Optional local lookups in the India Data Portal's 2023–2024 LLP snapshot."""

import csv
import os
import re
from functools import lru_cache
from pathlib import Path

RESOURCE_ID = "bf07d1c7-3baa-47dc-a1e6-63ee50cc9cee"
SOURCE_URL = f"https://ckandev.indiadataportal.com/dataset/company-registrations/resource/{RESOURCE_ID}"
ATTRIBUTION = ("Contains information from Limited Liability Partnership(LLPs) Company Registrations, "
               "India Data Portal, available under the ODC Attribution License.")
LICENSE_URL = "https://opendatacommons.org/licenses/by/1-0/"
ATTRIBUTION_NOTICE = f"{ATTRIBUTION} Source: {SOURCE_URL} Licence: {LICENSE_URL}"
DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "llpin_snapshot.csv"


def normalize_name(value: str) -> str:
    words = re.findall(r"[a-z0-9]+", (value or "").casefold())
    while words and words[-1] in {"llp", "limited", "liability", "partnership", "private", "pvt", "ltd"}:
        words.pop()
    return " ".join(words)


@lru_cache(maxsize=2)
def _records(path: str, mtime_ns: int) -> dict[str, str]:
    with open(path, newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        fields = {str(f).strip().casefold(): f for f in (reader.fieldnames or [])}
        code_field = fields.get("llpin") or fields.get("llp identification number")
        name_field = fields.get("llp_name") or fields.get("llp name")
        if not code_field or not name_field:
            return {}
        return {str(row.get(code_field, "")).strip().upper(): str(row.get(name_field, "")).strip()
                for row in reader if row.get(code_field) and row.get(name_field)}


def lookup(llpin: str, claimed_name: str | None = None) -> dict | None:
    path = Path(os.getenv("LLPIN_SNAPSHOT_PATH", str(DEFAULT_PATH)))
    try:
        names = _records(str(path), path.stat().st_mtime_ns)
    except OSError:
        return None
    registered = names.get((llpin or "").strip().upper())
    if registered is None:
        return {"found": False, "message": "LLPIN not present in the 2023–2024 snapshot; this says nothing about current registration."}
    matches = bool(claimed_name and normalize_name(claimed_name) == normalize_name(registered))
    comparison = "name matches" if matches else "name differs" if claimed_name else "no claimed name to compare"
    return {"found": True, "name_matches": matches if claimed_name else None,
            "message": f"LLPIN found in the 2023–2024 snapshot; {comparison}. Registered name in snapshot: {registered}."}
