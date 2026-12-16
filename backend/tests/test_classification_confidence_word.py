"""FE-15: the classification review queue shows a word, never a number."""

import pytest

from app.services.stem_classification import confidence_word


@pytest.mark.parametrize(
    ("confidence", "word"),
    [(0.95, "High"), (0.80, "High"), (0.79, "Medium"), (0.60, "Medium"), (0.59, "Low"), (0.0, "Low")],
)
def test_confidence_word(confidence: float, word: str) -> None:
    assert confidence_word(confidence) == word
