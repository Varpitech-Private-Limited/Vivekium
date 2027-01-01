"""One mobile number however it is typed (change document 2026-12-31, section 11)."""
from __future__ import annotations

import importlib.util
import pathlib

import pytest

from app.services.phone_numbers import canonical_mobile

ONE_NUMBER = [
    "9876543210", "+91 98765 43210", "098765 43210", "0091 98765 43210", "919876543210",
    "91 98765-43210", "+91-98765-43210", "(+91) 98765.43210", "+91 (0) 98765 43210",
    "0 91 98765 43210", "\u202a+91 98765 43210\u202c", "+91\u00a098765\u201143210", "  98765 43210  ",
    "tel:+919876543210", "Tel: 98765 43210", "98765 43210,", "+91 98765 43210;", "98765 43210.",
    "\uff0b91 98765 43210", "0091 (0) 98765 43210",
]
OTHER_COUNTRIES = {
    "+1 650 253 0000": "+16502530000",
    "+44 7911 123456": "+447911123456",
    "0044 7911 123456": "+447911123456",
    "+971 50 123 4567": "+971501234567",
    "+44 (0) 7911 123456": "+447911123456",
    "0044 (0)7911 123456": "+447911123456",
    "tel:+44 (0)7911-123456.": "+447911123456",
    # Ten digits after another country's code that look Indian stay that country's.
    "+62 98765 43210": "+629876543210",
}
REFUSED = [
    "", "   ", "abc", "12345", "1234567890", "5876543210", "98765432101", "+91 40 2345 6789",
    "+91 98765 4321", "+0123456789", "98765 43210 ext 5", "98765 43210, 91234 56789", "tel:", "+44 (0)",
    "++919876543210", "+", "9\u096e\u096d\u096c\u096b\u096a\u0969\u0968\u0967\u0966",
    "+1234567890123456", "98765\x0043210",
]


@pytest.mark.parametrize("typed", ONE_NUMBER)
def test_every_way_of_typing_one_indian_mobile_is_one_number(typed: str) -> None:
    assert canonical_mobile(typed) == "+919876543210"


@pytest.mark.parametrize(("typed", "number"), OTHER_COUNTRIES.items())
def test_another_countrys_number_is_kept_and_never_made_indian(typed: str, number: str) -> None:
    assert canonical_mobile(typed) == number


@pytest.mark.parametrize("typed", REFUSED)
def test_what_cannot_be_a_mobile_number_is_refused(typed: str) -> None:
    with pytest.raises(ValueError, match="Enter a mobile number"):
        canonical_mobile(typed)


def test_the_migration_reads_existing_numbers_the_same_way() -> None:
    path = pathlib.Path(__file__).parents[1] / "alembic/versions/0183_candidate_mobile.py"
    spec = importlib.util.spec_from_file_location("candidate_mobile_0183", path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    for typed in (*ONE_NUMBER, *OTHER_COUNTRIES):
        assert migration._canonical(typed) == canonical_mobile(typed)
    for typed in REFUSED:
        assert migration._canonical(typed) is None, typed
