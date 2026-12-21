"""Autofill My Profile from the candidate's parsed main resume (owner 2026-12-21).

Reuses what `resume_parsing` already stored on the main resume's Profile
(`parsed_fields_json`, `resume_text`): no model is called here. The result is
a SUGGESTION in the profile form's own keys, passed through
`candidate_profile_form.clean_answers` so it can only ever hold what the form
would accept. Nothing is saved: the candidate reviews the filled form, fills
what the resume did not say, and saves.

Pay is never suggested: the parse redacts compensation before extraction, and
the candidate states it themselves.
"""
from __future__ import annotations

import re
from typing import Any

from app.services import candidate_profile_form as profile_form
from app.services.resume_parsing import extract_full_name

__all__ = ["suggest"]

#: Education row by the first pattern its degree text matches. Order matters:
#: "post graduate diploma" is post graduation, not a diploma.
_EDUCATION_ROWS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("class_x", re.compile(r"\b(class\s*x|10th|ssc|sslc|matriculation|secondary school)\b", re.I)),
    ("class_xii", re.compile(r"\b(class\s*xii|12th|hsc|intermediate|higher secondary|puc)\b", re.I)),
    ("post_graduation", re.compile(
        r"\b(master|m\.?\s?tech|m\.?\s?e\b|mba|m\.?\s?sc|m\.?\s?com|m\.?\s?a\b|mca|pgdm|post\s*grad|ph\.?\s?d)", re.I
    )),
    ("graduation", re.compile(
        r"\b(bachelor|b\.?\s?tech|b\.?\s?e\b|b\.?\s?sc|b\.?\s?com|b\.?\s?a\b|bca|bba|graduat)", re.I
    )),
    ("diploma", re.compile(r"\b(diploma|vocational|iti)\b", re.I)),
    ("certifications", re.compile(r"\bcertif", re.I)),
)


def _month_date(value: Any) -> str | None:
    """"2021-04" to "2021-04-01" for a date input; anything else None."""
    match = re.fullmatch(r"(\d{4})-(\d{2})", str(value or "").strip())
    return f"{match.group(1)}-{match.group(2)}-01" if match else None


def _experience(years: Any) -> str | None:
    if isinstance(years, bool) or not isinstance(years, (int, float)) or years < 0:
        return None
    if years == 0:
        return "Fresher"
    whole = int(years)
    months = round((years - whole) * 12)
    parts = [f"{whole} Years"] if whole else []
    if months:
        parts.append(f"{months} Months")
    return " ".join(parts)


def _education(entries: Any) -> dict[str, dict[str, str]]:
    rows: dict[str, dict[str, str]] = {}
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        degree = str(entry.get("degree") or "").strip()
        row = next((key for key, pattern in _EDUCATION_ROWS if pattern.search(degree)), "others")
        if not degree or row in rows:
            continue
        cells = {"course": degree}
        if entry.get("institution"):
            cells["institute"] = str(entry["institution"])
        if entry.get("year"):
            cells["year_of_passing"] = str(entry["year"])
        rows[row] = cells
    return rows


def suggest(parsed_fields: dict[str, Any] | None, resume_text: str | None) -> dict[str, Any]:
    """Profile form answers the resume supports, in the form's own keys."""
    parsed = parsed_fields or {}
    raw: dict[str, Any] = {}
    if name := extract_full_name(resume_text or ""):
        raw["declaration_full_name"] = name
    if experience := _experience(parsed.get("total_experience_years")):
        raw["total_experience"] = experience
    jobs = [job for job in parsed.get("employment_history") or [] if isinstance(job, dict)]
    # The current job (no end date) when there is one, otherwise the first.
    latest = next((job for job in jobs if not job.get("end")), jobs[0] if jobs else None)
    if latest:
        raw["last_company_name"] = latest.get("company")
        raw["last_designation"] = latest.get("title")
        raw["date_of_joining"] = _month_date(latest.get("start"))
        raw["date_of_leaving"] = _month_date(latest.get("end"))
        raw["currently_employed"] = not latest.get("end")
    raw["education"] = _education(parsed.get("education"))
    return profile_form.clean_answers({k: v for k, v in raw.items() if v not in (None, "")})
