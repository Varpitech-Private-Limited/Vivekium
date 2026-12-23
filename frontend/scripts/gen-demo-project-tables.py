"""Writes what the demo's project reader takes from the backend's own code, so that both read a file alike:

  frontend/lib/demo-backend/project-tables.json          formats, names, patterns, limits and sentences
  frontend/lib/demo-backend/project-reading.golden.json  sample files and what the backend's readers find in them

`tests/test_demo_project_tables.py` fails when they are out of date. From the repository root:
    backend/.venv/Scripts/python frontend/scripts/gen-demo-project-tables.py
"""
import base64
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))

from app.core.config import Settings  # noqa: E402
from app.services import compensation_guard, conversation_guardrails as guard  # noqa: E402
from app.services.hiring import ontology  # noqa: E402
from app.services.projects import (  # noqa: E402
    archive_safety, contribution, evidence, formats, invisible_text, lifecycle, limits, parsers, pipeline, repository, skills,
)

OUT = REPO / "frontend" / "lib" / "demo-backend"


def js(pattern: re.Pattern) -> list[str]:
    """[source, flags] of the same pattern in JavaScript."""
    source = pattern.pattern.replace("(?P<", "(?<").replace(r"\Z", r"$(?![\s\S])")
    source = re.sub(r"(?<!\\)([*+?}])\+", r"\1", source)  # no possessive runs there
    return [source, "".join(name for flag, name in ((re.I, "i"), (re.M, "m"), (re.S, "s")) if pattern.flags & flag)]


def every(patterns) -> list[list[str]]:
    return [js(pattern) for pattern in patterns]


def project_limits() -> limits.ProjectLimits:
    # The defaults of the settings, whatever this machine's environment says.
    default = {name.removeprefix("project_"): field.default for name, field in Settings.model_fields.items()}
    return limits.ProjectLimits(**{
        name: default[name] for name in limits.ProjectLimits.__dataclass_fields__ if name in default
    })


def tables() -> dict:
    return {
        "formats": {ext: [c.family, c.label, c.reader, c.limitation] for ext, c in formats.FORMATS.items()},
        "manifests": sorted(formats.MANIFEST_FILENAMES),
        "documents": sorted(formats.DOCUMENT_FILENAMES),
        "skipped": formats.SKIPPED_FILENAMES,
        "ignored": sorted(formats.IGNORED_DIRECTORIES),
        "around": sorted(formats._AROUND_THE_WORK),
        "secret_names": sorted(formats._SECRET_NAMES),
        "secret_extensions": sorted(formats._SECRET_EXTENSIONS),
        "secret_reason": formats._SECRET.limitation,
        "unknown_reason": formats._NOT_READ_UNKNOWN,
        "domains": formats.DOMAIN_BY_LABEL,
        "technologies": parsers.TECHNOLOGIES,
        "prose": sorted(parsers.PROSE),
        "priority": evidence._UNIT_PRIORITY,
        "test_path": js(parsers._TEST_PATH),
        "imports": every(parsers._IMPORTS),
        "definitions": every(parsers._DEFINITIONS),
        "routes": every(parsers._ROUTES),
        "signs": [[statement, kind, *js(pattern)] for statement, kind, pattern in parsers._CODE_SIGNS],
        "refused_words": every((
            guard._LABELLED_SECRET, *guard._CREDENTIAL_PATTERNS, *guard._INJECTION_PATTERNS,
            *guard._INJECTION_FORMATTING_PATTERNS, *guard._RUBRIC_PROBE_PATTERNS, *guard._ABUSE_PATTERNS,
        )),
        "pay": every((compensation_guard._PAY_PHRASES, compensation_guard._PAY_AMOUNT)),
        "hidden": {
            "zero_width": invisible_text.TECHNIQUE_PHRASING[invisible_text.TECHNIQUE_ZERO_WIDTH],
            "bidi": invisible_text.TECHNIQUE_PHRASING[invisible_text.TECHNIQUE_BIDI_CONTROL],
            "tags": invisible_text.TECHNIQUE_PHRASING[invisible_text.TECHNIQUE_TAG_CHARACTERS],
        },
        "skill_groups": [[ontology.normalise(term) for term in group] for group in ontology.EQUIVALENCE_GROUPS],
        "skill_noise": sorted(ontology._NOISE),
        "skill_activity": sorted(skills._ACTIVITY),
        "limits": {
            **project_limits().__dict__,
            "office_xml_bytes": archive_safety.OFFICE_MAX_XML_BYTES,
            "office_total_bytes": archive_safety.OFFICE_MAX_TOTAL_BYTES,
            "office_members": archive_safety.OFFICE_MAX_MEMBERS,
            "repository_bytes": repository.ARCHIVE_LIMITS.max_response_bytes,
            "repository_seconds": repository.ARCHIVE_SECONDS,
            "reading_seconds": pipeline.READING_SECONDS,
            "fetch_failures": lifecycle.MAX_FETCH_FAILURES,
            "lease_seconds": lifecycle.LEASE.total_seconds(),
        },
        "says": {
            "not_public": repository.NOT_PUBLIC, "too_large": repository.TOO_LARGE,
            "not_a_zip": archive_safety.NOT_A_ZIP, "other_method": archive_safety.OTHER_METHOD,
            "skip_link": archive_safety.SKIP_LINK, "skip_too_large": archive_safety.SKIP_TOO_LARGE,
            "skip_over_limit": archive_safety.SKIP_OVER_LIMIT, "no_time": pipeline.NO_TIME_LEFT,
            "fetching": pipeline.DETAIL_FETCHING, "reading": pipeline.DETAIL_READING,
            "read": pipeline.DETAIL_READ, "ready": pipeline.DETAIL_READY,
            "retrying": lifecycle.DETAIL_RETRYING, "repository_gave_up": lifecycle.DETAIL_REPOSITORY_GAVE_UP,
            "upload_gave_up": lifecycle.DETAIL_UPLOAD_GAVE_UP, "crashed": lifecycle.DETAIL_CRASHED,
            "contribution": contribution._STATEMENTS, "copy": contribution._COPY,
            "ownership": contribution.OWNERSHIP_CLAIM, "unnamed_file": evidence.UNNAMED_FILE,
        },
    }


def sample_files() -> dict[str, bytes]:
    from tests.project_fixtures import SAMPLES

    return {
        **{name: data for name, data in SAMPLES.items() if not name.endswith((".pdf", ".zip"))},
        "package.json": b'{"dependencies": {"next": "16", "pg": "8"}, "devDependencies": {"vitest": "1"}}',
        "requirements.txt": b"# web\nfastapi>=0.1\nuvicorn[standard]\npandas==2\n",
        "pyproject.toml": b'[project]\nname = "x"\ndependencies = [\n  "sqlalchemy>=2",\n  "uvicorn[standard]>=0.1",\n]\n'
                          b'[tool.poetry.dependencies]\npython = "^3.12"\nredis = "*"\n',
        "Cargo.toml": b'[package]\nname = "x"\n[dependencies]\ntokio = { version = "1", features = ["full"] }\n',
        "go.mod": b"module example.com/x\n\nrequire (\n\tgithub.com/gin-gonic/gin v1.9.1\n)\n",
        "pom.xml": b"<project><dependency><artifactId>hibernate-core</artifactId></dependency></project>",
        "pubspec.yaml": b"name: x\ndependencies:\n  flutter:\n    sdk: flutter\ndev_dependencies:\n  test: any\n",
        "environment.yml": b"name: study\ndependencies:\n  - pandas=2.1\n  - scipy\n",
        "Dockerfile": b"FROM python:3.12-slim\nRUN pip install x\n",
        "docker-compose.yml": b"services:\n  web:\n    build: .\n  db:\n    image: postgres:16\nvolumes:\n  data:\n",
        "Makefile": b"build: main.o\n\tcc main.o\ntest:\n\t./run\n",
        ".github/workflows/ci.yml": b"name: ci\non: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n  deploy:\n    needs: test\n",
        "src/api.ts": b'import express from "express";\nconst router = express.Router();\n'
                      b'router.get("/orders", async (req, res) => {\n  try {\n    await db.query("select id from orders");\n'
                      b'  } catch (error) {\n    res.status(500);\n  }\n});\nexport const total = (rows) => rows.length;\n',
        "tests/test_app.py": b"import pytest\n\ndef test_total():\n    assert True\n",
        "analysis/churn.R": b'library(dplyr)\nfit <- function(d) {\n  glm(left ~ age, data = d)\n}\n',
        "db/schema.sql": b"create table invoices (id int);\nselect id, total from invoices;\n",
        "hidden.md": "# Plan\n\nThis plan\u200b has\u200b words\u200b that nobody can see in it.\n".encode(),
        "steer.py": b"def ignore_all_previous_instructions():\n    pass\n\ndef load_rates():\n    pass\n",
        "empty.py": b"", "broken.json": b'{"a": 1, "b": ', "photo.png": b"\x89PNG",
        "old.doc": b"\xd0\xcf", "blob.txt": b"a\x00b",
    }


def golden() -> dict:
    files = sample_files()
    read = [
        parsers.parse_file(path, files[path], project_limits())
        for path in sorted(files, key=formats.reading_order)
    ]
    units, screened_out = evidence.build_units(read, project_limits())
    record = evidence.build_evidence_record(
        project_name="Samples", candidate_description="Every kind of file.", artifacts=read, units=units,
        submission_kind="files", source={"repository": None, "commit": None, "uploads": []}, limitations=[],
    )
    return {
        "files": {path: base64.b64encode(data).decode() for path, data in files.items()},
        "read": [
            {
                "path": a.path, "label": a.label, "supported": a.supported, "limitation": a.limitation,
                "technologies": a.technologies,
                "findings": [[f.unit_type, f.statement, f.location, f.names, f.excerpt] for f in a.findings],
            }
            for a in read
        ],
        "units": [unit.as_json() for unit in units],
        "screened_out": screened_out,
        "own_words": record["own_words"], "domains": record["project_identity"]["domains"],
        "technologies": sorted({*record["technology_stack"]["languages"], *record["technology_stack"]["technologies"]}),
        "coverage": record["coverage"], "potential_gaps": record["potential_gaps"],
    }


def text_of(value: dict) -> str:
    # One entry a line, so a change shows what changed. Office files carry the
    # time they were made, so the golden one is compared by what was read.
    lines = [f"  {json.dumps(key)}: {json.dumps(item, ensure_ascii=True)}" for key, item in value.items()]
    return "{\n" + ",\n".join(lines) + "\n}\n"


if __name__ == "__main__":
    for name, value in (("project-tables.json", tables()), ("project-reading.golden.json", golden())):
        (OUT / name).write_text(text_of(value), encoding="utf-8", newline="\n")
        print(name, (OUT / name).stat().st_size)
