"""Two adds at once cannot both be counted under a candidate's project limit."""
import inspect

from app.api import portal
from app.services import locks


def test_the_candidate_is_locked_before_the_projects_are_counted() -> None:
    source = inspect.getsource(portal.add_project)
    lock = source.index("locks.advisory_xact_lock(session, locks.PROJECT_INTAKE, candidate.id)")
    count = source.index("sa_func.count(CandidateProject.id)")
    insert = source.index("session.flush()")
    assert lock < count < insert


def test_the_lock_has_a_name_of_its_own() -> None:
    names = [value for key, value in vars(locks).items() if key.isupper() and isinstance(value, str)]
    assert names.count(locks.PROJECT_INTAKE) == 1
