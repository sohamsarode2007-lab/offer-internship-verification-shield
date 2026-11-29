from app.services.plausibility import bond_clause_note, ctc_math_note


def test_ctc_math_note_flags_mismatched_monthly_and_annual():
    note = ctc_math_note("Stipend: Rs. 10,000 / month. Annual CTC: 6 LPA.")
    assert note is not None and "do not add up" in note


def test_ctc_math_note_allows_consistent_monthly_and_annual():
    assert ctc_math_note("Salary: Rs. 50,000 / month. Annual CTC: 6 LPA.") is None


def test_bond_clause_note_flags_training_bond():
    note = bond_clause_note("Selected candidates must sign a 2-year training bond.")
    assert note is not None and "bond" in note.lower()


def test_bond_clause_note_ignores_normal_offer():
    assert bond_clause_note("We are pleased to offer you a Software Intern role.") is None
