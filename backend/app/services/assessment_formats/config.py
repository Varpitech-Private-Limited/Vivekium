"""The one bound the answer evaluators share, from Settings. Frozen, cached."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.core.config import get_settings

__all__ = ["FormatConfig", "get_config"]


@dataclass(frozen=True)
class FormatConfig:
    evaluation_min_reasoning_words: int


@lru_cache(maxsize=1)
def get_config() -> FormatConfig:
    return FormatConfig(
        evaluation_min_reasoning_words=get_settings().assessment_evaluation_min_reasoning_words,
    )
