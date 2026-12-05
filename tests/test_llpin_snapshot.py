import csv

from app.services import llpin_snapshot


def _snapshot(path):
    with path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=["LLP Identification Number", "LLP Name"])
        writer.writeheader()
        writer.writerow({"LLP Identification Number": "AAA-1234", "LLP Name": "Quillmere Analytics LLP"})


def test_snapshot_match_uses_exact_llpin_and_normalized_name(tmp_path, monkeypatch):
    path = tmp_path / "snapshot.csv"
    _snapshot(path)
    monkeypatch.setenv("LLPIN_SNAPSHOT_PATH", str(path))
    result = llpin_snapshot.lookup("AAA-1234", "Quillmere Analytics Limited Liability Partnership")
    assert result["found"] is True
    assert result["name_matches"] is True
    assert "2023–2024 snapshot" in result["message"]


def test_snapshot_mismatch_and_absence_are_nonconclusive(tmp_path, monkeypatch):
    path = tmp_path / "snapshot.csv"
    _snapshot(path)
    monkeypatch.setenv("LLPIN_SNAPSHOT_PATH", str(path))
    mismatch = llpin_snapshot.lookup("AAA-1234", "Other Fictional Ventures LLP")
    absent = llpin_snapshot.lookup("BBB-5678", "Quillmere Analytics LLP")
    assert mismatch["name_matches"] is False
    assert "name differs" in mismatch["message"]
    assert absent["found"] is False
    assert "says nothing" in absent["message"]


def test_missing_snapshot_gracefully_skips(tmp_path, monkeypatch):
    monkeypatch.setenv("LLPIN_SNAPSHOT_PATH", str(tmp_path / "absent.csv"))
    assert llpin_snapshot.lookup("AAA-1234", "Quillmere Analytics LLP") is None


def test_displayed_result_carries_attribution_with_source_and_licence_links(tmp_path, monkeypatch):
    from app.services import fact_extraction as fe
    from app.services import gstin_verification as gv

    path = tmp_path / "snapshot.csv"
    _snapshot(path)
    monkeypatch.setenv("LLPIN_SNAPSHOT_PATH", str(path))
    facts = fe.extract_facts("Quillmere Analytics LLP offers you an internship. LLPIN AAA-1234.")
    details = gv.verify_gstin(facts)["details"]
    assert llpin_snapshot.ATTRIBUTION in details
    assert llpin_snapshot.SOURCE_URL in details
    assert llpin_snapshot.LICENSE_URL in details


def test_no_attribution_is_shown_when_the_snapshot_is_not_used(tmp_path, monkeypatch):
    from app.services import fact_extraction as fe
    from app.services import gstin_verification as gv

    monkeypatch.setenv("LLPIN_SNAPSHOT_PATH", str(tmp_path / "absent.csv"))
    facts = fe.extract_facts("Quillmere Analytics LLP offers you an internship. LLPIN AAA-1234.")
    assert llpin_snapshot.LICENSE_URL not in gv.verify_gstin(facts)["details"]
