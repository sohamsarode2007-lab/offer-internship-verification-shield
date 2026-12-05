"""Display-name checks that need no brand table."""
import pytest

from app.services import email_auth as ea

PASS_HEADER = "mx.example; spf=pass; dkim=pass header.d={d}; dmarc=pass header.from={d}"


def check(display, domain, company=None, auth="pass"):
    header = PASS_HEADER.format(d=domain) if auth == "pass" else f"mx.example; dmarc=fail header.from={domain}"
    parsed = {"sender_domain": domain, "display_name": display, "reply_domain": None, "auth_headers": [header]}
    facts = {"company_name": {"value": company}, "sender_email": {"value": None}}
    return ea.verify_sender_authentication(parsed, facts)


def points(display, domain, **kw):
    return check(display, domain, **kw)["risk_points"]


@pytest.mark.parametrize("display,domain", [
    ("Recruiting <hr@legit.example>", "legit.example"),
    ("Priya Sharma", "brightvale.example"),                      # a person's name has no organisation word
    ("Brightvale Careers", "brightvale.example"),                # domain carries the name
    ("Brightvale Labs Pvt Ltd", "brightvalelabs.example"),
    ("HR Team", "brightvale.example"),                           # role words only
    ("Priya Sharma HR", "gmail.com"),                            # free mail, no company claim in the letter
    ("Anita Rao hr@brightvale.example", "brightvale.example"),   # address inside the name matches the From domain
])
def test_these_display_names_add_nothing(display, domain):
    assert points(display, domain) == 0


@pytest.mark.parametrize("display,domain,company", [
    ("Brightvale Recruiting", "imposter.example", None),                 # organisation word, unmatched domain
    ("Brightvale Careers", "gmail.com", "Brightvale Labs Pvt Ltd"),      # free mail using the letter's company name
])
def test_organisation_names_the_domain_does_not_match_add_25(display, domain, company):
    r = check(display, domain, company)
    assert r["risk_points"] == 25 and "organisation" in r["details"]


def test_a_different_address_inside_the_display_name_adds_25():
    r = check("hr@brightvale.example", "imposter.example")
    assert r["risk_points"] == 25 and "address or website" in r["details"]
    assert points("See www.brightvale.example now", "imposter.example") == 25


def test_the_organisation_rule_does_not_double_count_a_failed_authentication():
    both = check("Brightvale Recruiting", "imposter.example", auth="fail")["risk_points"]
    alone = check("Priya Sharma", "imposter.example", auth="fail")["risk_points"]
    assert both == alone


def test_a_reported_authentication_failure_is_described_as_unverified():
    from app.services import email_auth as ea
    parsed = {"sender_domain": "acme.example", "display_name": "", "reply_domain": None,
              "auth_headers": ["mx.example; spf=fail; dkim=fail header.d=acme.example; dmarc=fail"]}
    out = ea.verify_sender_authentication(parsed, {})
    assert out["status"] == "fail"
    assert "not verified" in out["details"] and "as reported" in out["details"]
