"""scripts/run_demo_server.py: fixed answers for the 5 fictional company domains only; every other lookup is live."""
import dns.resolver
import pytest

from app.services import domain_verification as dv
from conftest import DEMO_FIXTURE_DOMAINS, make_fixture_dns
from scripts import run_demo_server

FIVE = DEMO_FIXTURE_DOMAINS.split(",")


@pytest.fixture
def live_calls(monkeypatch):
    calls = []

    def live_resolve(name, rtype, *args, **kwargs):
        calls.append(("dns", str(name), rtype))
        raise dns.resolver.NXDOMAIN()

    monkeypatch.setattr(dv._resolver, "resolve", live_resolve)
    monkeypatch.setattr(dv, "_whois_creation_date", lambda d: calls.append(("whois", d)) or "live-whois")
    monkeypatch.setattr(dv, "_rdap_creation_date", lambda d: calls.append(("rdap", d)) or "live-rdap")
    run_demo_server.install_demo_dns()
    return calls


def _answer(resolve, name, rtype):
    try:
        result = resolve(name, rtype)
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer) as e:
        return type(e).__name__
    return [getattr(r, "strings", "record") for r in result]


def test_the_five_domains_are_exactly_the_test_fixture_domains():
    assert run_demo_server.DEMO_DOMAINS == set(FIVE)


@pytest.mark.parametrize("domain", FIVE)
@pytest.mark.parametrize("query", [("{d}", "MX"), ("{d}", "TXT"), ("_dmarc.{d}", "TXT"), ("{d}", "A")])
def test_demo_domains_answer_like_the_test_fixture(live_calls, domain, query):
    name, rtype = query[0].format(d=domain), query[1]
    assert _answer(dv._resolver.resolve, name, rtype) == _answer(make_fixture_dns(FIVE), name, rtype)
    assert live_calls == []                                                # never sent to the real resolver


@pytest.mark.parametrize("name", ["gmail.com", "emberlake-hr-desk.example", "iitb-internships.example",
                                  "_dmarc.corvanestaffing.example", "www.emberlakeanalytics.example"])
def test_every_other_name_goes_to_the_live_resolver(live_calls, name):
    with pytest.raises(dns.resolver.NXDOMAIN):
        dv._resolver.resolve(name, "MX")
    assert live_calls == [("dns", name, "MX")]


def test_registration_date_is_none_only_for_the_five(live_calls):
    assert dv._whois_creation_date("emberlakeanalytics.example") is None
    assert dv._rdap_creation_date("halvornfintech.example") is None
    assert live_calls == []
    assert dv._whois_creation_date("gmail.com") == "live-whois"
    assert dv._rdap_creation_date("emberlake-hr-desk.example") == "live-rdap"
    assert live_calls == [("whois", "gmail.com"), ("rdap", "emberlake-hr-desk.example")]


def test_banner_text():
    assert run_demo_server.BANNER == ("DEMO: fixed DNS answers for 5 fictional .example domains; "
                                      "all other lookups are live.")
