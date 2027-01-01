"""One form for a phone number, so two ways of typing it compare as one.

Used wherever a number is stored to be compared: company registration, a
candidate's sign-up and Settings, and the mobile read from a resume.
"""
from __future__ import annotations

import re

__all__ = ["canonical_mobile", "canonical_phone"]

# Spaces, dashes and dots, and the invisible marks a number carries
# when it is pasted from a phone's contacts.
_SEPARATORS = re.compile(r"[\s\-.\u200b-\u200f\u2010-\u2015\u202a-\u202e\u2060-\u2069\ufeff]")
# "+44 (0) 7911 123456": the zero is for calls inside the country only.
_TRUNK_ZERO = re.compile(r"^((?:\+|00)[0-9]{1,3})\(0\)")
_E164 = re.compile(r"\+[1-9][0-9]{7,14}")
_INDIAN_MOBILE = re.compile(r"[6-9][0-9]{9}")

REFUSED = "Enter a mobile number with its country code, for example +91 98765 43210."


def canonical_phone(value: str) -> str:
    """E.164 (`+` and 8 to 15 digits), or ValueError with a sentence.

    A bare ten-digit number beginning 6 to 9 is an Indian mobile and gains
    `+91`; a leading `0` or `91` before one is dropped the same way. Anything
    else must already carry its country code.
    """
    # ASSUMPTION: the customers are Indian entities (2026-09-10), so a number
    # typed without a country code is read as an Indian mobile. Every other
    # country is accepted with its `+` code.
    raw = _SEPARATORS.sub("", value or "").replace("\uff0b", "+")
    raw = re.sub(r"^tel:", "", raw, flags=re.IGNORECASE).rstrip(",;:")
    raw = re.sub(r"[()]", "", _TRUNK_ZERO.sub(r"\1", raw))
    if raw.startswith("00"):
        raw = "+" + raw[2:]
    if not raw.startswith("+"):
        digits = raw.lstrip("0")
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        if _INDIAN_MOBILE.fullmatch(digits):
            raw = "+91" + digits
    if not _E164.fullmatch(raw):
        raise ValueError(REFUSED)
    return raw


def canonical_mobile(value: str) -> str:
    """`canonical_phone`, refusing an Indian number that is not a mobile.

    `+91 (0) 98765 43210` is the same number as `+91 98765 43210`. Another
    country's number is kept as typed: its mobile ranges are not known here.
    """
    number = canonical_phone(value)
    if number.startswith("+91"):
        national = number[3:].lstrip("0")
        if not _INDIAN_MOBILE.fullmatch(national):
            raise ValueError(REFUSED)
        number = "+91" + national
    return number
