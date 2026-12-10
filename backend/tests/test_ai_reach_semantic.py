"""Change 7 regression tests for AI Reach ranking and shared breaker state."""

import asyncio
import logging
import uuid

import pytest

from app.core import kv
from app.services import bd_leads, embeddings, reach_embeddings, web_research


TITLES = (
    "Java Backend Developer",
    "Python Backend Developer",
    "MERN Stack Developer",
    "Full Stack Developer (.NET)",
    "React Frontend Developer",
    "Machine Learning Engineer",
    "AI / Generative AI Engineer",
    "Data Engineer",
    "Data Analyst",
    "DevOps / Cloud Engineer",
)
TENANTS = ("Sarkar Corp", "ACRM Corp", "Specter & Co.")
QUERIES = {
    "Java Developer": "Java Backend Developer",
    "Machine Learning Engineer": "Machine Learning Engineer",
    "React Frontend Developer": "React Frontend Developer",
    "Data Analyst": "Data Analyst",
    "DevOps Engineer": "DevOps / Cloud Engineer",
}


def _family_vector(value: str) -> tuple[float, ...]:
    normalized = bd_leads.normalize_role(value)
    families = (
        "java",
        "machine learning",
        "react frontend",
        "data analyst",
        "devops",
    )
    return tuple(1.0 if family in normalized else 0.0 for family in families)


def _catalogue() -> list[bd_leads.ReachCandidate]:
    return [
        bd_leads.ReachCandidate(
            job_id=uuid.uuid5(uuid.NAMESPACE_URL, f"{tenant}:{title}"),
            title=title,
            skills=(),
            vector=_family_vector(title),
            tenant_name=tenant,
            tenant_industry="Technology",
            website_domain=f"{tenant.casefold().replace(' ', '-')}.example.com",
            tenant_domain=None,
            jd_json={},
        )
        for tenant in TENANTS
        for title in TITLES
    ]


@pytest.mark.parametrize("query,expected", QUERIES.items())
def test_known_catalogue_role_ranks_first(query: str, expected: str) -> None:
    ranked = bd_leads.rank_role_candidates(
        query, _family_vector(query), _catalogue()
    )

    assert ranked
    assert ranked[0].candidate.title == expected
    assert [item.candidate.tenant_name for item in ranked[:3]] == sorted(TENANTS)
    assert {item.candidate.title for item in ranked[:3]} == {expected}


def test_irrelevant_results_are_not_used_as_padding() -> None:
    ranked = bd_leads.rank_role_candidates(
        "Ruby on Rails Developer",
        (0.0,) * len(QUERIES),
        _catalogue(),
    )
    assert ranked == []


@pytest.mark.asyncio
async def test_real_embedding_model_ranks_known_catalogue() -> None:
    """Ranking quality against the REAL model, not a stub.

    SKIPPED WITHOUT A CREDENTIAL, and the skip is the point rather than a
    concession. This is the only test in the suite that asserts semantic
    QUALITY -- that "Java Backend Developer" actually beats "Data Analyst" for
    a Java query -- and quality cannot be asserted against
    `embeddings._dev_fallback_vector`, whose vectors are deterministic hashes
    with no meaning at all.

    Before spec-doc5 Part B this ran on a CPU-local `fastembed` model baked into
    the image, so it could run offline; it now needs `VOYAGE_CONTEXT_4`, because
    the platform has one embedding model and it is a hosted one. A skip that
    says so is honest. Letting it run against the fallback and pass would be
    worse than not having the test: it would report that role search works when
    what it measured was a hash function.
    """
    if not embeddings.is_semantic():
        pytest.skip("VOYAGE_CONTEXT_4 unset: semantic quality cannot be measured "
                    "against the deterministic dev fallback")
    skills_by_title = {
        "Java Backend Developer": ("Java", "Spring Boot", "REST", "MySQL", "Docker"),
        "Python Backend Developer": ("Python", "FastAPI", "PostgreSQL", "Redis"),
        "MERN Stack Developer": ("MongoDB", "Express", "React", "Node.js"),
        "Full Stack Developer (.NET)": (".NET", "C#", "SQL Server"),
        "React Frontend Developer": ("React", "TypeScript", "Redux", "HTML", "CSS"),
        "Machine Learning Engineer": ("Python", "PyTorch", "TensorFlow", "ML"),
        "AI / Generative AI Engineer": ("LLMs", "RAG", "LangGraph", "Vector DBs"),
        "Data Engineer": ("Python", "Spark", "Airflow", "Kafka"),
        "Data Analyst": ("SQL", "Power BI", "Python", "Excel"),
        "DevOps / Cloud Engineer": ("AWS", "Docker", "Kubernetes", "Terraform"),
    }
    vectors = await reach_embeddings.embed_passages(
        [
            bd_leads.role_embedding_text(title, skills_by_title[title])
            for title in TITLES
        ]
    )
    candidates = [
        bd_leads.ReachCandidate(
            job_id=uuid.uuid5(uuid.NAMESPACE_URL, f"{tenant}:{title}"),
            title=title,
            skills=skills_by_title[title],
            vector=tuple(vectors[TITLES.index(title)]),
            tenant_name=tenant,
            tenant_industry="Technology",
            website_domain="example.com",
            tenant_domain=None,
            jd_json={},
        )
        for tenant in TENANTS
        for title in TITLES
    ]

    for query, expected in QUERIES.items():
        query_vector = await reach_embeddings.embed_query(
            bd_leads.role_embedding_text(query, ())
        )
        ranked = bd_leads.rank_role_candidates(query, query_vector, candidates)
        assert {item.candidate.title for item in ranked} == {expected}
        assert {item.candidate.tenant_name for item in ranked} == set(TENANTS)


@pytest.fixture
def closed_breaker(state_table):
    """The breaker is one pair of keys for the whole deployment, so each test
    starts and ends with it closed. Synchronous, past the module, so the
    fixture never runs an event loop of its own beside the test's."""

    def _close() -> None:
        for pk in (web_research._BREAKER_FAILURE_KEY, web_research._BREAKER_OPEN_KEY):
            kv._client().delete_item(  # noqa: SLF001
                TableName=kv._table(),  # noqa: SLF001
                Key={"pk": {"S": pk}, "sk": {"S": kv.NO_SUB}},
            )

    _close()
    yield
    _close()


@pytest.mark.usefixtures("closed_breaker")
async def test_shared_breaker_trips_surfaces_retry_and_resets() -> None:
    for _ in range(web_research._FAILURE_THRESHOLD):
        await web_research._record_failure()

    opened = await web_research._plan_node(
        {"ctx": type("Context", (), {"api_key": "configured"})()}
    )
    assert opened["status"] == "breaker_open"
    assert "retry automatically" in opened["message"]
    assert 0 < await web_research._breaker_retry_after() <= web_research._COOLDOWN_SECONDS

    assert await web_research._clear_breaker() is True
    recovered = await web_research._plan_node(
        {
            "ctx": type(
                "Context",
                (),
                {
                    "api_key": "configured",
                    "job_role": "Java Developer",
                    "city": "Pune",
                    "industry": "Technology",
                    "company": None,
                },
            )()
        }
    )
    assert recovered["status"] == "ok"
    assert recovered["queries"]


@pytest.mark.usefixtures("closed_breaker")
async def test_concurrent_failures_open_the_breaker() -> None:
    """Failures from many instances at once are each counted: the count is one
    atomic add, so racing writers cannot all read the same total and leave the
    breaker closed."""
    await asyncio.gather(
        *(web_research._record_failure() for _ in range(web_research._FAILURE_THRESHOLD))
    )
    assert await web_research._breaker_retry_after() > 0


@pytest.mark.usefixtures("closed_breaker")
def test_the_breaker_counts_across_event_loops() -> None:
    """Three failures recorded in three separate loops open the breaker, which
    a fourth loop can read: the company-profile agent runs each invocation
    under its own loop, and a loop-bound client once stopped counting there."""
    for _ in range(web_research._FAILURE_THRESHOLD):
        asyncio.run(web_research._record_failure())
    assert asyncio.run(web_research._breaker_retry_after()) > 0


async def test_a_store_outage_leaves_the_breaker_closed(monkeypatch, caplog) -> None:
    """Fails open, and says so: a search is never refused because the
    breaker's own store could not answer."""
    async def _refuse(*_args, **_kwargs):
        raise kv.KvUnavailable("get_item: ServiceUnavailable")

    for name in ("get", "add", "set", "delete"):
        monkeypatch.setattr(kv, name, _refuse)
    with caplog.at_level(logging.WARNING, logger="app.services.web_research"):
        await web_research._record_failure()
        assert await web_research._breaker_retry_after() == 0
        assert await web_research._clear_breaker() is False
    messages = [r.getMessage() for r in caplog.records]
    for event in ("breaker_write_failed", "breaker_read_failed", "breaker_reset_failed"):
        assert any(event in m for m in messages), (event, messages)


def test_quota_is_distinct_from_timeout_and_unavailable() -> None:
    response = type("Response", (), {"status_code": 429})()
    quota_error = type("ProviderError", (Exception,), {})("quota")
    quota_error.response = response

    assert web_research._provider_failure(quota_error) == "quota_exhausted"
    assert web_research._provider_failure(TimeoutError()) == "timeout"
    assert web_research._provider_failure(RuntimeError()) == "unavailable"
