"""The one bound the kept question formats still read, and the turn clock a
conversation in progress keeps running on."""
from __future__ import annotations

import dataclasses

import pytest

from app.core.config import get_settings
from app.services.assessment_formats import config as format_config


def test_the_reasoning_floor_reads_its_own_setting() -> None:
    assert (
        format_config.get_config().evaluation_min_reasoning_words
        == get_settings().assessment_evaluation_min_reasoning_words
    )


def test_the_family_clock_is_the_owners_table() -> None:
    """Appendix B section 3: prose three minutes, objective one, coding twenty."""
    settings = get_settings()
    assert settings.assessment_time_prose_seconds == 180
    assert settings.assessment_time_objective_seconds == 60
    assert settings.assessment_time_coding_seconds == 1200


def test_the_config_is_one_frozen_object_per_process() -> None:
    assert format_config.get_config() is format_config.get_config()
    with pytest.raises(dataclasses.FrozenInstanceError):
        format_config.get_config().evaluation_min_reasoning_words = 1
