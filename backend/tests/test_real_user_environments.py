"""A-22: production guards apply whenever real users are served.

`Settings.is_production` is the one switch the five guards read. It must be
true for `pilot` as well as `production`, and false for laptops and CI.
"""
from __future__ import annotations

import pytest

from app.core.config import Settings


@pytest.mark.parametrize("name", ["production", "pilot", " Pilot ", "PRODUCTION"])
def test_a_real_user_environment_is_production(name: str) -> None:
    assert Settings(environment=name, require_jwt_secret=False).is_production is True


@pytest.mark.parametrize("name", ["development", "test", "staging", ""])
def test_a_non_real_user_environment_is_not(name: str) -> None:
    assert Settings(environment=name).is_production is False


def test_pilot_is_held_to_the_production_jwt_refusal() -> None:
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(environment="pilot", require_jwt_secret=True, jwt_secret="")
