"""scripts/run_demo_server.py: fixed answers for the 5 fictional company domains, NXDOMAIN for every other
.example name (no network call), and every non-.example lookup live."""
import dns.exception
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


OTHER_EXAMPLE_NAMES = ["emberlake-hr-desk.example", "iitb-internships.example", "corvanestaffing.example",
                       "pune-tech-hiring.example", "_dmarc.corvanestaffing.example",
                       "www.emberlakeanalytics.example", "EmberLake-HR-Desk.Example.", "example"]


@pytest.mark.parametrize("name", ["gmail.com", "_dmarc.gmail.com", "iitb.ac.in", "example.com", "notexample"])
def test_every_non_example_name_goes_to_the_live_resolver(live_calls, name):
    with pytest.raises(dns.resolver.NXDOMAIN):
        dv._resolver.resolve(name, "MX")
    assert live_calls == [("dns", name, "MX")]


@pytest.mark.parametrize("rtype", ["MX", "TXT", "A"])
@pytest.mark.parametrize("name", OTHER_EXAMPLE_NAMES)
def test_every_other_example_name_is_nxdomain_without_a_network_call(live_calls, name, rtype):
    with pytest.raises(dns.resolver.NXDOMAIN):
        dv._resolver.resolve(name, rtype)
    assert live_calls == []


@pytest.fixture
def timing_out_network(monkeypatch):
    def timeout(name, rtype, *args, **kwargs):
        raise dns.exception.Timeout()

    monkeypatch.setattr(dv._resolver, "resolve", timeout)
    run_demo_server.install_demo_dns()


@pytest.mark.parametrize("rtype", ["MX", "TXT"])
@pytest.mark.parametrize("name", OTHER_EXAMPLE_NAMES)
def test_other_example_names_are_nxdomain_when_the_live_resolver_times_out(timing_out_network, name, rtype):
    with pytest.raises(dns.resolver.NXDOMAIN):
        dv._resolver.resolve(name, rtype)


@pytest.mark.parametrize("domain", FIVE)
@pytest.mark.parametrize("query", [("{d}", "MX"), ("{d}", "TXT"), ("_dmarc.{d}", "TXT"), ("{d}", "A")])
def test_demo_domains_keep_fixed_answers_when_the_live_resolver_times_out(timing_out_network, domain, query):
    name, rtype = query[0].format(d=domain), query[1]
    assert _answer(dv._resolver.resolve, name, rtype) == _answer(make_fixture_dns(FIVE), name, rtype)


def test_non_example_names_still_time_out_live(timing_out_network):
    with pytest.raises(dns.exception.Timeout):
        dv._resolver.resolve("gmail.com", "MX")


def test_registration_date_is_none_for_every_example_name(live_calls):
    assert dv._whois_creation_date("emberlakeanalytics.example") is None
    assert dv._rdap_creation_date("halvornfintech.example") is None
    assert dv._whois_creation_date("emberlake-hr-desk.example") is None
    assert dv._rdap_creation_date("iitb-internships.example") is None
    assert live_calls == []
    assert dv._whois_creation_date("gmail.com") == "live-whois"
    assert dv._rdap_creation_date("example.com") == "live-rdap"
    assert live_calls == [("whois", "gmail.com"), ("rdap", "example.com")]


def test_banner_text():
    assert run_demo_server.BANNER == ("DEMO: fixed DNS answers for 5 fictional .example domains; every other "
                                      ".example domain answers 'does not exist'; all other lookups are live.")
