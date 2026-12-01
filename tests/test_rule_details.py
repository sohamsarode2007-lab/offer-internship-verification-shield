"""Unit tests for individual rules: brand lookalikes and the extra payment phrases."""
import pytest

from app.services import domain_verification as dv, payment_detection as pd


# --- Brand lookalike rule ---------------------------------------------------

@pytest.mark.parametrize("domain", ["amazing.in", "tcsion.com", "careers.tcs.com", "iitbhu.ac.in", "nitw.ac.in"])
def test_not_lookalike(domain):
    assert dv.find_lookalike(domain) is None


@pytest.mark.parametrize("domain", ["lnfosys.com", "infosyss.com", "tcs-careers.in", "tcs.co.in"])
def test_is_lookalike(domain):
    assert dv.find_lookalike(domain) is not None


def test_tcsion_is_official():
    assert any(domain == "tcsion.com" for domain in dv.BRAND_OFFICIAL_DOMAINS["tcs"])
    assert dv.find_lookalike("tcsion.com") is None


# --- Extra payment phrases: one demand (fail) and one negated (pass) each ---

PAYMENT_PAIRS = [
    ("background check fee",
     "Please pay the background check fee of Rs 750 before onboarding.",
     "We do not charge any background check fee."),
    ("document verification fee",
     "A document verification fee of Rs 300 is payable before joining.",
     "There is no document verification fee for candidates."),
    ("onboarding fee",
     "Kindly clear the onboarding fee of Rs 1,200 to activate your account.",
     "We never collect an onboarding fee from interns."),
    ("laptop fee",
     "You must cover the laptop fee of Rs 2,500 before dispatch.",
     "We do not charge any laptop fee."),
    ("transfer Rs N",
     "Transfer Rs 999 to our account to confirm your slot.",
     "Candidates are never asked to transfer Rs 999 or any other amount."),
]


def _status(text):
    return pd.detect_payment_demand({"raw_text": text})["status"]


@pytest.mark.parametrize("name,demand,negated", PAYMENT_PAIRS, ids=[p[0] for p in PAYMENT_PAIRS])
def test_extra_phrase_demand_fails(name, demand, negated):
    assert _status(demand) == "fail"


@pytest.mark.parametrize("name,demand,negated", PAYMENT_PAIRS, ids=[p[0] for p in PAYMENT_PAIRS])
def test_extra_phrase_negated_passes(name, demand, negated):
    assert _status(negated) == "pass"


# --- Brands added after reading each company's own website --------------------

@pytest.mark.parametrize("domain", [
    "ltm.com", "ltimindtree.com", "careers.persistent.com", "jobs.hexaware.com", "mahindracareers.com",
    "jio.com", "careers.cisco.com", "flipkart.com",
])
def test_added_brands_official_domains_are_not_lookalikes(domain):
    assert dv.find_lookalike(domain) is None


@pytest.mark.parametrize("domain", [
    "ltm-careers.example", "flipcart.example", "swiggi.example", "hexawaer.example", "paytm-hr.example",
    "oracle-careers.example", "ibm-jobs.example", "persistent.example", "persistent-careers.example",
    "reliance-jobs.example",
])
def test_added_brands_are_matched_by_label_word_or_typo(domain):
    assert dv.find_lookalike(domain) is not None


@pytest.mark.parametrize("domain", [
    "emphasis.example", "inter.example", "client.example", "external.example", "alliance.example", "disco.example",
])
def test_edit_distance_exempt_brands_do_not_flag_ordinary_words(domain):
    assert dv.find_lookalike(domain) is None


def test_every_exempt_brand_is_in_the_table():
    assert dv.EDIT_DISTANCE_EXEMPT <= set(dv.BRAND_OFFICIAL_DOMAINS)
