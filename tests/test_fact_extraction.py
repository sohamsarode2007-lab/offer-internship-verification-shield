from app.services.fact_extraction import extract_facts




def test_contact_email_in_a_single_paragraph_that_starts_with_dear_is_found():
    facts = extract_facts("Dear candidate, Acme Works offers you an internship. Please reply to hr@acmeworks.example to accept.")
    assert facts["sender_email"]["value"] == "hr@acmeworks.example"
    assert facts["domain"] == "acmeworks.example"


def test_address_inside_the_salutation_or_a_to_line_is_still_the_candidates():
    assert extract_facts("Dear priya.s@acmeworks.example, welcome aboard.")["sender_email"]["value"] is None
    assert extract_facts("To: priya.s@acmeworks.example\nWelcome aboard.")["sender_email"]["value"] is None
    both = extract_facts("Dear priya.s@acmeworks.example,\nContact hr@acmeworks.example for joining.")
    assert both["sender_email"]["value"] == "hr@acmeworks.example"


def test_unpunctuated_dear_line_does_not_strip_contact_email():
    facts = extract_facts("Dear candidate please reply to hr@acmeworks.example to accept.")
    assert facts["sender_email"]["value"] == "hr@acmeworks.example"
