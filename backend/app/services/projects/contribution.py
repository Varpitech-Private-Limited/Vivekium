"""Who did the work: what can be seen, kept apart from what is claimed.

The candidate CLAIMS the project as their own by adding it. The public commit
history of a repository can support that claim, qualify it, or say nothing. It
never disproves it: a name on a commit is typed by whoever commits, work is
often committed from another account, and a ZIP carries no history at all.

Only the finding is stored. The names and addresses of other people in the
history are compared here and dropped.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

SOLE_AUTHOR = "sole_author"
ONE_OF_SEVERAL = "one_of_several"
NOT_NAMED = "not_named"
NO_HISTORY = "no_history"
NOT_AVAILABLE = "not_available"

_STATEMENTS: dict[str, str] = {
    SOLE_AUTHOR: "The recent public commit history names only the candidate.",
    ONE_OF_SEVERAL: "The recent public commit history names the candidate and other people.",
    NOT_NAMED: (
        "The recent public commit history does not name the candidate. The work may "
        "have been committed from another account."
    ),
    NO_HISTORY: "The project was uploaded as files, which carry no history of who did the work.",
    NOT_AVAILABLE: "GitHub did not give the commit history, so it could not be looked at.",
}
_COPY = "The repository is a copy of another one, so part of the work may be someone else's."
OWNERSHIP_CLAIM = "The candidate added this project as their own work."


def _tokens(name: str) -> frozenset[str]:
    folded = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().casefold()
    return frozenset(re.findall(r"[a-z0-9]{2,}", folded))


def _is_candidate(name: str, email: str, candidate_name: str, candidate_email: str) -> bool:
    if candidate_email and email.casefold() == candidate_email.casefold():
        return True
    theirs, ours = _tokens(name), _tokens(candidate_name)
    # One shared word is a common first name, not a person.
    return len(theirs & ours) >= 2 and (theirs <= ours or ours <= theirs)


def assess(
    authors: list[tuple[str, str]] | None,
    *,
    is_repository: bool,
    is_fork: bool | None,
    candidate_name: str,
    candidate_email: str,
) -> dict[str, Any]:
    if not is_repository:
        finding = NO_HISTORY
    elif not authors:
        finding = NOT_AVAILABLE
    else:
        people = [(n, e) for n, e in authors if not n.casefold().endswith("[bot]")]
        own = [_is_candidate(n, e, candidate_name, candidate_email) for n, e in people]
        finding = (
            NOT_NAMED if not any(own) else SOLE_AUTHOR if all(own) else ONE_OF_SEVERAL
        )
    statement = _STATEMENTS[finding]
    return {
        "finding": finding,
        "statement": f"{statement} {_COPY}" if is_fork else statement,
        "is_copy": is_fork,
        "ownership_claim": OWNERSHIP_CLAIM,
    }
