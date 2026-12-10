"""Live web-search lookup: decision step, what is sent, budget, failure, and scoring effect."""
import pytest

from app.services import request_budget, risk_scoring, web_lookup as wl

D = "brightvale.example"


def hit(url, title="", content=""):
    return {"url": url, "title": title, "content": content}


def test_two_other_sites_reporting_the_domain_fail_the_check_and_list_links():
    reports = [hit("https://forum-a.example/t/1", "brightvale.example scam warning", ""),
               hit("https://news-b.example/x", "Complaints", "Many candidates say brightvale.example is fraud")]
    r = wl.assess(D, None, [], reports)
    assert r["status"] == "fail" and "forum-a.example" in r["details"] and "2 different websites" in r["details"]


@pytest.mark.parametrize("reports", [
    [hit("https://forum-a.example/t/1", "brightvale.example scam warning", "")],                       # one site only
    [hit("https://forum-a.example/1", "brightvale.example scam", ""), hit("https://forum-a.example/2", "brightvale.example fraud", "")],  # same site twice
    [hit("https://a.example/1", "Scam news today", "nothing about it"), hit("https://b.example/1", "Fraud", "unrelated")],  # not naming it
    [hit("https://brightvale.example/blog", "We warn about scam emails", "brightvale.example")],       # its own site
    [hit("https://a.example/1", "Brightvale is a great employer", "brightvale.example reviews")],       # no scam word
])
def test_other_results_do_not_fail_the_check(reports):
    assert wl.assess(D, None, [], reports)["status"] != "fail"


def test_company_name_match_needs_every_word_and_the_own_site_gives_a_pass():
    name = "Brightvale Labs Pvt Ltd"
    reports = [hit("https://a.example/1", "Brightvale Labs scam", ""), hit("https://b.example/1", "Brightvale Labs fraud?", "")]
    assert wl.assess("other.example", name, [], reports)["status"] == "fail"
    assert wl.assess("other.example", name, [], [hit("https://a.example/1", "Brightvale scam", ""), hit("https://b.example/1", "Brightvale fraud", "")])["status"] != "fail"
    assert wl.assess(D, None, [hit("https://brightvale.example/about")], [])["status"] == "pass"


@pytest.fixture
def calls(monkeypatch):
    sent = []
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    monkeypatch.delenv("WEB_LOOKUP", raising=False)
    monkeypatch.setattr(request_budget, "_state", {})
    monkeypatch.setattr(wl, "_search", lambda q, **options: sent.append((q, options)) or {"results": []})
    return sent


def facts(company):
    return {"company_name": {"value": company}}


def test_only_the_domain_and_a_legal_suffixed_company_name_are_sent(calls):
    wl.lookup(facts("Brightvale Labs Pvt Ltd"), "hr.brightvale.example")
    assert len(calls) == 2 and all("brightvale.example" in q for q, _ in calls)
    assert any("Brightvale Labs Pvt Ltd" in q for q, _ in calls)
    assert all("include_answer" not in options for _, options in calls)
    assert any(options.get("search_depth") == "advanced" and options.get("topic") == "news" for _, options in calls)
    calls.clear()
    wl.lookup(facts("Priya Sharma"), "brightvale.example")      # no legal suffix: the name is not sent
    assert calls and not any("Priya" in q for q, _ in calls)


def test_legal_company_name_is_searched_without_a_sender_domain(calls):
    result = wl.lookup(facts("Brightvale Labs Pvt Ltd"), None)
    assert result["check_name"] == "web_lookup"
    assert len(calls) == 2
    assert all("Brightvale Labs Pvt Ltd" in query for query, _ in calls)
    assert all("@" not in query for query, _ in calls)


@pytest.mark.parametrize("domain", ["gmail.com", "infosys.com", None, "not a domain"])
def test_free_mail_known_employer_and_missing_domains_are_not_searched(calls, domain):
    assert wl.lookup(facts(None), domain) is None and calls == []


def test_missing_key_is_reported_and_switch_off_skips(calls, monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY")
    missing = wl.lookup(facts(None), D)
    assert missing["status"] == "insufficient_information"
    assert "could not run" in missing["details"]
    assert calls == []
    monkeypatch.setenv("TAVILY_API_KEY", "k"); monkeypatch.setenv("WEB_LOOKUP", "0")
    assert wl.lookup(facts(None), D) is None and calls == []


def test_the_daily_budget_stops_lookups(calls, monkeypatch):
    monkeypatch.setenv("WEB_SEARCH_DAILY_BUDGET", "3")
    results = [wl.lookup(facts(None), D) for _ in range(3)]
    assert [r is not None for r in results] == [True, True, True] and len(calls) == 2
    assert results[1]["status"] == "insufficient_information"
    assert "budget is exhausted" in results[1]["details"]


def test_a_failed_search_leaves_the_check_out(calls, monkeypatch):
    def boom(q, **options): raise TimeoutError("x")
    monkeypatch.setattr(wl, "_search", boom)
    result = wl.lookup(facts(None), D)
    assert result["status"] == "insufficient_information"
    assert "timed out during the general company search" in result["details"]


WEB = {"check_name": "web_lookup", "status": "fail", "score": 0.0, "details": "x"}
FOREIGN = {"check_name": "foreign_contact_number", "status": "fail", "score": 100.0, "details": "x"}
BASE = [{"check_name": "domain_verification", "status": "insufficient_information", "details": "none"},
        {"check_name": "payment_detection", "status": "pass", "score": 100.0, "details": "none"}]


def total(extra, base=BASE):
    return risk_scoring.calculate_risk_score(base + extra, facts={})


def test_web_reports_add_15_and_alone_never_make_it_high_risk():
    assert total([])["overall_risk_score"] == 40
    assert total([WEB])["overall_risk_score"] == 55
    crossing = total([WEB, FOREIGN])            # 40 + 15 + 10 = 65 would cross only because of the web signal
    assert crossing["overall_risk_score"] == 60 and crossing["risk_band"] != "high risk"


def test_a_payment_demand_still_forces_high_risk_with_it():
    pay = [{"check_name": "payment_detection", "status": "fail", "score": 0.0, "details": "fee"}]
    res = risk_scoring.calculate_risk_score([BASE[0]] + pay + [WEB], facts={})
    assert res["risk_band"] == "high risk"


def test_a_pass_result_adds_nothing():
    assert total([{"check_name": "web_lookup", "status": "pass", "score": 100.0, "details": "x"}])["overall_risk_score"] == 40


def test_web_search_runs_only_when_the_request_allows_online_lookups(api_client, monkeypatch):
    calls = []
    monkeypatch.setattr(wl, "lookup", lambda facts, domain: calls.append(domain))
    body = {"text": "Offer from Quillmere Analytics Limited. Contact hr@quillmere.example."}
    api_client.post("/analyze", data=body)
    assert calls == []
    api_client.post("/analyze", data={**body, "link_lookups": "true"})
    assert calls == ["quillmere.example"]


def test_config_reports_whether_web_search_is_available(api_client, monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "k")
    monkeypatch.setenv("WEB_LOOKUP", "1")
    assert api_client.get("/config").json()["web_lookup"] is True
    monkeypatch.setenv("WEB_LOOKUP", "0")
    assert api_client.get("/config").json()["web_lookup"] is False


def test_one_analysis_sends_exactly_two_searches_and_spends_three_credits(calls):
    wl.lookup(facts("Quillmere Analytics Limited"), D)
    assert len(calls) == 2
    assert sorted(opts.get("search_depth", "basic") for _, opts in calls) == ["advanced", "basic"]
    assert wl.CREDITS_PER_ANALYSIS == 3
