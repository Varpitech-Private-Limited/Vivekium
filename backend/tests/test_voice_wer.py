"""Word error rate (Humalligence I3), hand computed, and the consent check."""
from __future__ import annotations

import json

import pytest

from app.scripts import voice_wer as v


def test_wer_by_hand() -> None:
    """Reference "the cat sat on the mat" (6 words), hypothesis "the cat sit on mat now":
    sat->sit is 1 substitution, the second "the" is 1 deletion, "now" is 1 insertion.
    WER = 3 / 6 = 0.5."""
    assert v.edit_distance("the cat sat on the mat".split(), "the cat sit on mat now".split()) == 3
    assert v.wer("The cat sat on the mat.", "the cat sit on mat now") == 0.5


def test_case_and_punctuation_are_not_errors() -> None:
    assert v.wer("Hello, World!", "hello world") == 0.0
    assert v.wer("a b", "") == 1.0


def test_the_pooled_figure_sums_edits_over_reference_words() -> None:
    """s1: 3 edits over 6 words; s2: 1 substitution over 4 words. Pooled 4 / 10."""
    manifest = {"samples": [
        {"id": "s1", "consent": True, "consent_ref": "form-1", "reference": "the cat sat on the mat",
         "hypothesis": "the cat sit on mat now"},
        {"id": "s2", "consent": True, "consent_ref": "form-2", "reference": "one two three four",
         "hypothesis": "one two tree four"},
    ]}
    out = v.report(manifest)
    assert out == {"samples": 2, "pooled_wer": 0.4, "per_sample": {"s1": 0.5, "s2": 0.25}}
    assert "cat" not in json.dumps(out)


def test_a_sample_without_consent_refuses_the_whole_run(tmp_path, capsys) -> None:
    manifest = {"samples": [
        {"id": "s1", "consent": True, "consent_ref": "form-1", "reference": "a", "hypothesis": "a"},
        {"id": "s2", "consent": True, "consent_ref": "", "reference": "b", "hypothesis": "b"},
        {"id": "s3", "reference": "c", "hypothesis": "c"},
    ]}
    with pytest.raises(v.ConsentRefused, match="s2, s3"):
        v.report(manifest)
    path = tmp_path / "m.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    assert v.main(["--manifest", str(path)]) == 2
    assert "nothing was measured" in capsys.readouterr().err
