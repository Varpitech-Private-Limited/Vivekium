"""Visibility into what an agent did: model-call traces, failure categories and spans.

The rule that shapes all of it: identifiers, counts and timings cross this
boundary, and content never does. A trace row or an exported span is far more
widely readable than the database it came from, and prompts carry a real
candidate's answers.
"""
from __future__ import annotations

