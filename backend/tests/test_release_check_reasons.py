"""The release check says why a question stayed unconfirmed, without a model's words."""
from app.scripts.release_samples import reason_label, why_unconfirmed


def test_only_the_codes_opening_of_a_reason_is_kept() -> None:
    assert reason_label("an independent reader found it ambiguous: the model said secret") == (
        "an independent reader found it ambiguous"
    )
    assert reason_label("an independent reader took it for Managerial work; ask for a decision") == (
        "an independent reader took it for Managerial work"
    )


def test_reasons_are_counted_by_section() -> None:
    result = {"why_missing": {
        "question-3": "an independent reader chose a different answer; make exactly the right options defensible",
        "question-4": "an independent reader chose a different answer; make it clear",
        "case-2": "an independent reader found it ambiguous: words a model wrote",
    }}
    said = why_unconfirmed(result)
    assert said == (
        "case-2/an independent reader found it ambiguous=1,"
        "question-3/an independent reader chose a different answer=1,"
        "question-4/an independent reader chose a different answer=1"
    )
    assert "words a model wrote" not in said
    assert why_unconfirmed({"why_missing": {}}) == "none"
