"""Every Postgres image CI and the local stacks run is pg17 and digest-pinned.

Production is Aurora PostgreSQL 17.11 (`infra/modules/database`). A test stack on
another major tests a database nobody deploys, and a tag (`:pg17`) moves under
an unchanged file, so the image is also pinned by digest. One sweep over every
compose file and the CI workflow, with a floor (so it cannot pass on an empty
scan) and a positive control (so the matcher is shown to reject what it must).
"""
from __future__ import annotations

import pathlib
import re

REPO = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"
COMPOSE_FILES = [REPO / "docker-compose.test.yml", REPO / "infra" / "docker-compose.yml"]

IMAGE_LINE = re.compile(r"^\s*image:\s*(\S*(?:pgvector|postgres)\S*)\s*$", re.MULTILINE)
PINNED_PG17 = re.compile(r"^pgvector/pgvector:pg17@sha256:[0-9a-f]{64}$")


def _postgres_images() -> list[tuple[pathlib.Path, str]]:
    found: list[tuple[pathlib.Path, str]] = []
    for path in [*COMPOSE_FILES, WORKFLOW]:
        text = path.read_text(encoding="utf-8")
        found += [(path, match) for match in IMAGE_LINE.findall(text)]
    return found


def test_every_postgres_image_is_pg17_pinned_by_digest() -> None:
    images = _postgres_images()
    # Floor: four CI service blocks (shards, harness, golden journey, previous
    # release) and two
    # compose files. A scan that finds fewer has stopped looking.
    assert len(images) >= 6, images
    bad = [f"{path.relative_to(REPO)}: {image}" for path, image in images if not PINNED_PG17.match(image)]
    assert not bad, "not a digest-pinned pg17 pgvector image:\n" + "\n".join(bad)


def test_one_digest_everywhere() -> None:
    """Two digests is two databases under one name."""
    digests = {image.split("@")[1] for _, image in _postgres_images()}
    assert len(digests) == 1, digests


def test_the_matcher_rejects_what_it_exists_to_reject() -> None:
    digest = "@sha256:" + "a" * 64
    assert PINNED_PG17.match("pgvector/pgvector:pg17" + digest)
    assert not PINNED_PG17.match("pgvector/pgvector:pg16" + digest)
    assert not PINNED_PG17.match("pgvector/pgvector:pg17")
    assert not PINNED_PG17.match("postgres:17" + digest)
    assert IMAGE_LINE.findall("    image: pgvector/pgvector:pg16\n") == ["pgvector/pgvector:pg16"]


def test_ci_turns_durability_off_first_in_each_database_job() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    jobs = [text[m.start():] for m in re.finditer(r"^    services:\n      postgres:", text, re.MULTILINE)]
    assert len(jobs) == 4, "expected the shards, harness, golden-journey and previous-release-journey jobs"
    for job in jobs:
        first_step = job[job.index("    steps:\n") :].split("      - ", 2)[1]
        assert "name: Turn off fsync, synchronous_commit and full_page_writes" in first_step
        for setting in ("fsync", "synchronous_commit", "full_page_writes"):
            assert f"ALTER SYSTEM SET {setting} = off" in first_step
        assert "pg_reload_conf()" in first_step


def test_the_test_stack_keeps_durability_off() -> None:
    text = (REPO / "docker-compose.test.yml").read_text(encoding="utf-8")
    for flag in ("fsync=off", "synchronous_commit=off", "full_page_writes=off"):
        assert f"-c {flag}" in text


def test_the_dev_stack_data_moved_to_a_new_volume() -> None:
    """PG17 cannot open a PG16 data directory: the old `pgdata` must not be reused."""
    text = (REPO / "infra" / "docker-compose.yml").read_text(encoding="utf-8")
    assert "pgdata17:/var/lib/postgresql/data" in text
    assert not re.search(r"^\s*-\s*pgdata:/var/lib/postgresql/data", text, re.MULTILINE)
    script = (REPO / "scripts" / "dev" / "upgrade-postgres.sh").read_text(encoding="utf-8")
    executed = script.split("cat <<EOF")[0]  # what follows is text printed for the user
    assert "cat <<EOF" in script and "docker volume rm" in script.split("cat <<EOF")[1]
    assert not re.search(r"^\s*(docker volume rm|docker volume prune|rm\s)", executed, re.MULTILINE)
