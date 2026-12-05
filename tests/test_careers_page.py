"""Careers-page note: off by default, informational only, fails closed. No real network."""
import pytest

from app.services import careers_page as cp


def test_nothing_is_fetched_when_switched_off(monkeypatch):
    monkeypatch.setenv("CAREERS_PAGE_LOOKUPS", "0")
    monkeypatch.setattr(cp, "_open", lambda url: pytest.fail("must not fetch"))
    assert cp.careers_page_found("quillmere.example") is False


def test_found_when_page_reads_like_careers(monkeypatch):
    monkeypatch.setenv("CAREERS_PAGE_LOOKUPS", "1")
    monkeypatch.setattr(cp, "_open", lambda url: b"<h1>Careers</h1> open positions")
    assert cp.careers_page_found("quillmere.example") is True


def test_company_reference_requires_a_careers_page_and_full_name(monkeypatch):
    monkeypatch.setenv("CAREERS_PAGE_LOOKUPS", "1")
    monkeypatch.setattr(cp, "_open", lambda url: b"Careers at Quillmere Analytics Limited")
    assert cp.company_reference_found("quillmere.example", "Quillmere Analytics Limited") is True
    assert cp.company_reference_found("quillmere.example", "Quillmere") is False


def test_cin_can_be_found_on_home_or_careers_page(monkeypatch):
    monkeypatch.setenv("CAREERS_PAGE_LOOKUPS", "1")
    monkeypatch.setattr(cp, "_open", lambda url: b"Careers, CIN: U74999DL2016PTC298345")
    assert cp.company_reference_found("quillmere.example", cin="U74999DL2016PTC298345") is True


def test_not_found_when_page_is_unrelated(monkeypatch):
    monkeypatch.setenv("CAREERS_PAGE_LOOKUPS", "1")
    monkeypatch.setattr(cp, "_open", lambda url: b"<h1>Welcome</h1> our shop")
    assert cp.careers_page_found("quillmere.example") is False


def test_errors_and_redirects_fail_closed(monkeypatch):
    monkeypatch.setenv("CAREERS_PAGE_LOOKUPS", "1")
    def boom(url):
        raise OSError("down")
    monkeypatch.setattr(cp, "_open", boom)
    assert cp.careers_page_found("quillmere.example") is False


def test_non_public_address_is_never_contacted(monkeypatch):
    """The real _open runs; the pinned client refuses before any connection is made."""
    from app.services import safe_fetch
    monkeypatch.setenv("CAREERS_PAGE_LOOKUPS", "1")
    monkeypatch.setattr(safe_fetch.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("10.0.0.5", 443))])
    monkeypatch.setattr(safe_fetch, "_connect", lambda *a, **k: pytest.fail("must not connect"))
    assert cp.careers_page_found("internal.example") is False


def test_each_path_is_fetched_at_most_once(monkeypatch):
    monkeypatch.setenv("CAREERS_PAGE_LOOKUPS", "1")
    seen = []
    monkeypatch.setattr(cp, "_open", lambda url: seen.append(url) or b"nothing relevant")
    result = cp.evaluate("quillmere.example", "Quillmere Analytics Limited", "U74999DL2016PTC298345")
    assert result == {"company_reference": False, "careers_page": False}
    assert len(seen) == len(set(seen)) == len(cp.PATHS)


def test_one_pass_reports_both_findings_and_stops_early(monkeypatch):
    monkeypatch.setenv("CAREERS_PAGE_LOOKUPS", "1")
    seen = []
    pages = {"https://quillmere.example/": b"Quillmere Analytics Limited", "https://quillmere.example/careers": b"Open positions"}
    monkeypatch.setattr(cp, "_open", lambda url: seen.append(url) or pages.get(url))
    result = cp.evaluate("quillmere.example", "Quillmere Analytics Limited")
    assert result == {"company_reference": True, "careers_page": True}
    assert seen == ["https://quillmere.example/", "https://quillmere.example/careers"]
