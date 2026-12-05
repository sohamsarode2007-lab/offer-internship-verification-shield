from app.services.domain_verification import classify_brand_domain


def test_known_brand_domain_is_listed_for_company():
    assert classify_brand_domain("Tata Consultancy Services", "careers.tcs.com") == ("listed_domain_match", "tcs")


def test_known_brand_domain_difference_is_informational_category():
    assert classify_brand_domain("Tata Consultancy Services", "hiring.example") == (
        "different_from_listed_domain", "tcs")


def test_unknown_company_cannot_be_verified_from_the_fallback_table():
    assert classify_brand_domain("Quillmere Analytics Limited", "quillmere.example") == ("cannot_verify", None)
