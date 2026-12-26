"""The verification request to a previous employer: fixed copy, no model.

Owner, 2026-12-26: every platform email is fixed, formal corporate copy and no
model writes or personalises an email body. This request was model-written
behind a grounding gate until then; it is now the one template below, filled
from the employment the candidate stated. The recruitment team can still edit
the draft before it is sent, and their text goes out as written.

It decides nothing. It does not decide whether an employer confirmed anything,
it does not set a verification status, and it cannot reach the offer gate:
`bgv_workflow` counts rows and imports no router.

Candidate-provided facts are never asserted. The email says the candidate
STATED the details and asks whether they are accurate.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.prompts import fragments

_TEXT_FIELDS = (
    "candidate_name", "employer_name", "designation", "hr_name", "recruiter_team",
)


def normalise_fact(value: str) -> str:
    """A typed fact as the email may carry it: visible characters only, one
    line, and no angle bracket."""
    flat = " ".join(fragments.visible(str(value or "")).split())
    return flat.replace("<", "").replace(">", "").strip()


@dataclass(frozen=True)
class FactBlock:
    """Everything the email may say. Frozen, and built from rows.

    A free-form context dict is deliberately absent: the template has a slot
    for each field and for nothing else.
    """

    candidate_name: str
    employer_name: str
    designation: str
    started_on: date
    ended_on: date
    hr_name: str
    recruiter_team: str

    def __post_init__(self) -> None:
        # Normalised ONCE, here: the body and the subject both read this value,
        # so no value can carry a line break, a hidden character or a tag.
        for name in _TEXT_FIELDS:
            object.__setattr__(self, name, normalise_fact(getattr(self, name)))

    def period(self) -> tuple[str, str]:
        """The dates as the email prints them."""
        return (
            self.started_on.strftime("%d %B %Y"),
            self.ended_on.strftime("%d %B %Y"),
        )


def subject_for(facts: FactBlock) -> str:
    """What a busy HR contact reads in a list: the candidate and the company."""
    return (
        f"Employment verification request: {facts.candidate_name}, "
        f"{facts.employer_name}"
    )


def deterministic_body(facts: FactBlock, form_link: str | None = None) -> str:
    """The one body: formal, fixed, every stated fact, a request to confirm.

    `form_link` is `bgv_delivery.form_link_paragraph`, placed above the
    sign-off so the letter closes where a letter closes.
    """
    start, end = facts.period()
    link = f"{form_link}\n\n" if form_link else ""
    greeting = f"Dear {facts.hr_name}," if facts.hr_name else "Dear Sir or Madam,"
    return (
        f"{greeting}\n\n"
        f"{facts.candidate_name} has stated that they were employed at "
        f"{facts.employer_name} in the role of {facts.designation} from {start} "
        f"to {end}. "
        "As part of a background verification, we would be grateful if you "
        "could confirm whether these details are accurate.\n\n"
        "We would also appreciate confirmation that the employment ended in "
        "the usual way, including the applicable notice period and formal "
        "relieving where that applies.\n\n"
        "If any of the details above do not match your records, please let us "
        "know what differs. A reply to this email is sufficient; it reaches "
        "our recruitment team directly.\n\n"
        f"{link}Thank you for your assistance.\n\nKind regards,\n{facts.recruiter_team}"
    )
