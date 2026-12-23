"""The readers: one file in, one `ParsedArtifact` out, no model call.

Reading is the cheap, repeatable layer that runs before any model spend, and a
provider outage must not be an outage in reading. NOTHING A CANDIDATE SENT IS
EVER RUN, installed or built: programs are read as text, office files and
notebooks are opened as data, and macros are never opened at all.

NO PATTERN HERE LOOKS AT ONE CHARACTER MANY TIMES. Runs are bounded, two
neighbouring classes never share a character, and `\\s` is not used where it
could run over line ends. A file is still read in a process that can be stopped
(`reading`), because the libraries below make no such promise.

A reader takes the bytes and returns `Findings`: each one says what was seen in
the reader's OWN words, where in the file it was seen, and separately carries
any words that came from the file (`names`, `excerpt`), so a consumer can always
tell the two apart. `formats.FORMATS` names the reader of each format;
`READERS` at the bottom is where those names resolve.

`parse_file` is total. A damaged or hostile file costs that file, with the
reason recorded, and never the project.
"""
from __future__ import annotations

import csv
import io
import json
import logging
import re
import struct
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import IO, Any, Callable, Iterable
from xml.etree import ElementTree

from app.services.projects import archive_safety, invisible_text
from app.services.projects.formats import (
    FAMILY_SOURCE,
    FORMATS,
    Classification,
    classify,
    is_ci_path,
)
from app.services.projects.limits import ProjectLimits

logger = logging.getLogger(__name__)

#: Bumped whenever a reader changes what it finds. Stored in every record.
PARSER_VERSION = "project-reader-3"

# ── What a reader returns ────────────────────────────────────────────────────

UNIT_TECHNOLOGY = "technology"
UNIT_ARCHITECTURE = "architecture"
UNIT_IMPLEMENTATION = "implementation"
UNIT_TESTING = "testing"
UNIT_INFRASTRUCTURE = "infrastructure"
UNIT_DOCUMENTATION = "documentation"
UNIT_ENGINEERING = "engineering_domain"
UNIT_DATA = "data"

#: Every place a reader may name. A sheet or a section is placed by its number:
#: its own name is text from the file, and goes in `names`.
PLACE = re.compile(r"(?:line|page|slide|section|table|sheet|cell) \d{1,9}")

#: The statement of a finding from the project's own README.
README = "Project README"

#: Findings from a document. Their names are its headings, which are prose.
PROSE = frozenset({
    README, "Written document", "Document page", "Document section", "Presentation slide",
    "Notebook explanation",
})

MAX_NAMES = 12
MAX_NAME_CHARS = 60
MAX_EXCERPT_CHARS = 300
MAX_PDF_PAGES = 40
MAX_SECTIONS = 40
MAX_SHEETS = 20
MAX_SHEET_ROWS = 200
#: The most text taken from one PDF or Word file: far more than any resume or
#: report says. A small file can repeat one passage without end.
MAX_TEXT_CHARS = 1_000_000


@dataclass
class Finding:
    unit_type: str
    #: The reader's own words. Never text from the file.
    statement: str
    #: "line 12", "page 3", "sheet 2", or None. Never text from the file.
    location: str | None = None
    #: Short names from the file: functions, columns, headings, products.
    names: list[str] = field(default_factory=list)
    #: A short passage of the file's own prose.
    excerpt: str = ""

    def __post_init__(self) -> None:
        if self.location is not None and not PLACE.fullmatch(self.location):
            raise ValueError("a finding's place is the reader's own words")


@dataclass
class ParsedArtifact:
    path: str
    family: str
    label: str
    supported: bool
    size_bytes: int
    #: Why the file was not read, or what part of it was not.
    limitation: str | None = None
    findings: list[Finding] = field(default_factory=list)
    technologies: list[str] = field(default_factory=list)
    is_test: bool = False
    is_readme: bool = False
    #: Hidden-content scan (W9.2). Present for every document that was read, so
    #: "checked and clean" is never confused with "never checked".
    intake_scan: dict[str, Any] | None = None


class Unreadable(RuntimeError):
    """A reader's own refusal. The message is shown to the candidate."""


# ── Text helpers ─────────────────────────────────────────────────────────────


def printable(text: str) -> str:
    """One line of storable text: no control, zero-width or unpaired character.
    PostgreSQL refuses a NUL in JSONB, and a zero-width character is how text
    hides inside a name a person reads as ordinary."""
    joined = " ".join(str(text or "").split())
    return "".join(ch for ch in joined if ch.isprintable())


def _names(values: Iterable[Any]) -> list[str]:
    out: dict[str, None] = {}
    for value in values:
        name = printable(value)[:MAX_NAME_CHARS].strip()
        if name:
            out.setdefault(name, None)
        if len(out) >= MAX_NAMES:
            break
    return list(out)


def _decode(data: bytes, limit: int) -> tuple[str, str | None]:
    """The text of a file and, when only part of it was read, a note."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = data[: limit * 4].decode("utf-16", errors="replace")
    else:
        if b"\x00" in data[:8192]:
            raise Unreadable("The file is not text, so it was not read.")
        head = data[: limit * 4]
        try:
            text = head.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            # A cut inside the last character is not a different encoding.
            whole = exc.start >= len(head) - 3 and len(head) < len(data)
            text = (
                head[: exc.start].decode("utf-8-sig") if whole
                else head.decode("cp1252", errors="replace")
            )
    if len(text) > limit or len(data) > limit * 4:
        return text[:limit], "This long file was read from the beginning, not to the end."
    return text, None


def _line_of(text: str, position: int) -> str:
    return f"line {text.count(chr(10), 0, position) + 1}"


# ── Technologies ─────────────────────────────────────────────────────────────

#: Dependency or import name (lowercased) to the name people use.
TECHNOLOGIES: dict[str, str] = {
    # Python
    "django": "Django", "flask": "Flask", "fastapi": "FastAPI",
    "sqlalchemy": "SQLAlchemy", "celery": "Celery", "pandas": "pandas",
    "numpy": "NumPy", "scipy": "SciPy", "torch": "PyTorch", "statsmodels": "statsmodels",
    "tensorflow": "TensorFlow", "keras": "Keras", "scikit-learn": "scikit-learn",
    "sklearn": "scikit-learn", "xgboost": "XGBoost", "transformers": "Transformers",
    "langchain": "LangChain", "pytest": "pytest", "alembic": "Alembic",
    "pydantic": "Pydantic", "matplotlib": "Matplotlib", "seaborn": "seaborn",
    "plotly": "Plotly", "streamlit": "Streamlit", "opencv-python": "OpenCV",
    "cv2": "OpenCV", "pyspark": "Apache Spark", "airflow": "Apache Airflow",
    "apache-airflow": "Apache Airflow", "dbt-core": "dbt", "openpyxl": "openpyxl",
    "simpy": "SimPy", "rclpy": "ROS", "rospy": "ROS",
    # JavaScript and TypeScript
    "react": "React", "next": "Next.js", "vue": "Vue.js", "@angular": "Angular",
    "angular": "Angular", "express": "Express", "@nestjs": "NestJS", "svelte": "Svelte",
    "jest": "Jest", "vitest": "Vitest", "@playwright": "Playwright", "cypress": "Cypress",
    "typescript": "TypeScript", "tailwindcss": "Tailwind CSS", "electron": "Electron",
    "three": "Three.js", "react-native": "React Native", "prisma": "Prisma",
    "graphql": "GraphQL", "redux": "Redux", "d3": "D3",
    # Data stores, messaging and cloud
    "postgres": "PostgreSQL", "pg": "PostgreSQL", "psycopg2": "PostgreSQL",
    "psycopg2-binary": "PostgreSQL", "psycopg": "PostgreSQL", "asyncpg": "PostgreSQL",
    "postgresql": "PostgreSQL", "mysql": "MySQL", "mysql2": "MySQL",
    "mongodb": "MongoDB", "mongoose": "MongoDB", "pymongo": "MongoDB",
    "redis": "Redis", "ioredis": "Redis", "kafka-python": "Kafka", "kafka": "Kafka",
    "kafka-clients": "Kafka", "confluent-kafka": "Kafka", "kafkajs": "Kafka",
    "amqplib": "RabbitMQ", "pika": "RabbitMQ", "rabbitmq": "RabbitMQ",
    "elasticsearch": "Elasticsearch", "sqlite3": "SQLite", "boto3": "AWS",
    "aws-sdk": "AWS", "@aws-sdk": "AWS", "aws": "AWS", "azurerm": "Microsoft Azure",
    "google": "Google Cloud", "firebase-admin": "Firebase", "firebase": "Firebase",
    "nginx": "NGINX", "stripe": "Stripe", "razorpay": "Razorpay",
    # Java, .NET, PHP, Ruby, Go, Rust, mobile
    "hibernate-core": "Hibernate", "junit": "JUnit", "junit-jupiter": "JUnit",
    "laravel": "Laravel", "symfony": "Symfony", "rails": "Ruby on Rails",
    "rspec": "RSpec", "gin": "Gin", "actix-web": "Actix Web", "rocket": "Rocket",
    "tokio": "Tokio", "flutter": "Flutter",
    # Statistics in R
    "tidyverse": "tidyverse", "ggplot2": "ggplot2", "dplyr": "dplyr", "shiny": "Shiny",
    # Embedded
    "freertos": "FreeRTOS", "wire": "Arduino I2C",
}


def technology_of(name: str) -> str | None:
    lowered = name.strip().lower()
    if lowered.startswith(("spring-boot", "org.springframework")):
        return "Spring Boot"
    for part in (lowered, lowered.split("/")[0], lowered.rsplit("/", 1)[-1]):
        if part in TECHNOLOGIES:
            return TECHNOLOGIES[part]
    return None


def _technologies(names: Iterable[str]) -> list[str]:
    return sorted({label for name in names if (label := technology_of(name))})


# ── Programs ─────────────────────────────────────────────────────────────────

_TEST_PATH = re.compile(
    r"(?:^|/)(?:tests?|__tests__|spec)(?:/|_|\.)|_test\.|\.test\.|\.spec\.|(?:^|/)test_", re.I
)

_IMPORTS = (
    re.compile(r"^[ \t]{0,80}import[ \t]{1,20}([\w.]{1,200})", re.M),
    re.compile(r"^[ \t]{0,80}from[ \t]{1,20}([\w.]{1,200})[ \t]{1,20}import", re.M),
    re.compile(r"""\brequire\([ \t]{0,20}['"]([^'"\n]{1,80})['"]"""),
    re.compile(r"""^[ \t]{0,80}(?:import|export)\b[^'"\n]{0,200}\bfrom[ \t]{1,20}['"]([^'"\n]{1,80})['"]""", re.M),
    re.compile(r"""^[ \t]{0,80}#include[ \t]{1,20}[<"]([\w./]{1,80})[>"]""", re.M),
    re.compile(r"^[ \t]{0,80}using[ \t]{1,20}([\w.]{1,80});", re.M),
    re.compile(r"^[ \t]{0,80}(?:library|require)\([ \t]{0,20}['\"]?([\w.]{1,60})", re.M),
)

_DEFINITIONS = (
    re.compile(
        r"^[ \t]{0,80}(?:(?:export|default|public|private|protected|static|final|abstract|async|"
        r"override|internal|virtual|pub|open|suspend|sealed|data)[ \t]{1,20}){0,5}"
        r"(?:def|fn|func|function|class|interface|struct|trait|enum|module|entity|contract|"
        r"program|subroutine|function_block)[ \t]{1,20}(?:\([^)\n]{0,80}\)[ \t]{0,20})?"
        r"([A-Za-z_]\w{1,60})",
        re.M | re.I,
    ),
    re.compile(
        r"^(?:export[ \t]{1,20})?(?:const|let|var)[ \t]{1,20}([A-Za-z_]\w{1,60})[ \t]{0,20}=[ \t]{0,20}"
        r"(?:async[ \t]{0,20})?(?:\([^)\n]{0,120}\)|\w{1,60})[ \t]{0,20}=>",
        re.M,
    ),
    re.compile(r"^([A-Za-z][\w.]{1,60})[ \t]{0,20}(?:<-|=)[ \t]{0,20}function[ \t]{0,20}\(", re.M),
    re.compile(r"^[ \t]{0,80}function[ \t]{1,20}[\w\[\]][\w\[\], ]{0,80}=[ \t]{0,20}([A-Za-z]\w{1,60})", re.M),
    re.compile(
        r"\bcreate[ \t]{1,20}(?:or[ \t]{1,20}replace[ \t]{1,20})?(?:table|view|function|procedure)[ \t]{1,20}"
        r"(?:if[ \t]{1,20}not[ \t]{1,20}exists[ \t]{1,20})?[\"`\[]?([\w.]{1,80})",
        re.I,
    ),
)

_ROUTES = (
    re.compile(r"@\w{1,40}\.(get|post|put|patch|delete|route)\([ \t]{0,20}['\"]([^'\"\n]{1,80})", re.I),
    re.compile(r"\b(?:app|router|server|api)\.(get|post|put|patch|delete)\([ \t]{0,20}['\"`](/[^'\"`\n]{0,80})", re.I),
    re.compile(r"@(Get|Post|Put|Patch|Delete|Request)Mapping\([^'\"\n]{0,40}['\"]([^'\"\n]{0,80})"),
    re.compile(r"\b(path|re_path)\([ \t]{0,20}r?['\"]([^'\"\n]{1,80})['\"][ \t]{0,20},"),
)

#: What a program does, by the signs of it in the text: words, kind, pattern.
#: A sign is evidence that the subject is present, never that it is done well.
_CODE_SIGNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("Sign-in or access control code", UNIT_IMPLEMENTATION, re.compile(
        r"\b(?:jwt|oauth2?|passport|authenticat\w{0,8}|authoriz\w{0,8}|login_required|bcrypt|argon2|csrf)\b", re.I)),
    ("Database queries", UNIT_IMPLEMENTATION, re.compile(
        r"\bselect[ \t\n].{1,300}?\bfrom\b|\binsert[ \t]{1,20}into\b|\bcreate[ \t]{1,20}table\b|\bfindOne\b|"
        r"objects\.filter|session\.(?:query|execute)|\bprisma\.\w", re.I)),
    ("Input validation", UNIT_IMPLEMENTATION, re.compile(
        r"\b(?:BaseModel|Validator|validate_\w{1,40}|z\.object|Joi\.|@Valid|ModelForm)\b")),
    ("Asynchronous or parallel work", UNIT_IMPLEMENTATION, re.compile(
        r"\b(?:async[ \t]{1,20}(?:def|function)|await|go[ \t]{1,20}func|threading|multiprocessing|tokio|"
        r"std::thread|CompletableFuture|Promise\.all)\b")),
    ("Error handling", UNIT_IMPLEMENTATION, re.compile(
        r"\b(?:except|catch|rescue)\b|\btryCatch\(|\brecover\(|\bResult<")),
    ("Calls to another service over HTTP", UNIT_IMPLEMENTATION, re.compile(
        r"\b(?:requests\.(?:get|post)|httpx\.|axios\b|HttpClient|fetch\(['\"`]http)")),
    ("Machine learning model training", UNIT_IMPLEMENTATION, re.compile(
        r"train_test_split|nn\.Module|\bmodel\.(?:fit|compile)\(|GridSearchCV|cross_val_score")),
    ("Statistical analysis", UNIT_ENGINEERING, re.compile(
        r"\b(?:glm|lm|aov|t\.test|chisq\.test)\(|ttest_|\bOLS\(|\bproc[ \t]{1,20}(?:reg|glm|means|freq)\b|"
        r"^[ \t]{0,80}regress[ \t]", re.I | re.M)),
    ("Data cleaning and transformation", UNIT_IMPLEMENTATION, re.compile(
        r"\.(?:groupby|merge|pivot_table|dropna|fillna|drop_duplicates)\(|\bgroup_by\(|\bmutate\(")),
    ("Numerical simulation", UNIT_ENGINEERING, re.compile(
        r"\b(?:ode45|ode23|solve_ivp|odeint|fsolve|simulink|femm|finite[ \t]{1,20}element)\b", re.I)),
    ("Clocked digital logic", UNIT_ENGINEERING, re.compile(
        r"\b(?:always_ff|posedge|negedge|rising_edge|falling_edge)\b", re.I)),
    ("Sensor or device control", UNIT_ENGINEERING, re.compile(
        r"\b(?:digitalWrite|digitalRead|analogRead|analogWrite|pinMode|Wire\.begin|HAL_GPIO\w{0,20})\b")),
    ("Machine tool movements", UNIT_ENGINEERING, re.compile(r"^(?:N\d{1,9}[ \t]{1,20})?G0?[0123][ \t]{1,20}[XYZF]", re.M)),
)


def _imports_in(text: str) -> list[str]:
    found: dict[str, None] = {}
    for pattern in _IMPORTS:
        for match in pattern.findall(text):
            name = str(match).lower()
            root = name if name.startswith("org.springframework") else re.split(r"[/.]", name)[0]
            if root:
                found.setdefault(root, None)
    return list(found)[:80]


def _program(text: str, label: str, path: str, *, where: str | None = None) -> tuple[list[Finding], list[str], bool]:
    """The findings, technologies and test flag of one program's text."""

    def location(position: int) -> str:
        return where or _line_of(text, position)

    is_test = label not in {"CSS", "SQL"} and bool(_TEST_PATH.search(path.replace("\\", "/")))
    defined = sorted(
        ((m.start(1), m.group(1)) for pattern in _DEFINITIONS for m in pattern.finditer(text)),
    )
    names = _names(name for _, name in defined if not name.startswith("__"))
    start = location(defined[0][0]) if defined else where
    findings: list[Finding] = []
    if is_test:
        findings.append(Finding(UNIT_TESTING, f"Automated tests in {label}", start, names))
    else:
        findings.append(Finding(UNIT_IMPLEMENTATION, f"{label} source code", start, names))
    routes = sorted(
        ((m.start(), m.group(1), m.group(2)) for pattern in _ROUTES for m in pattern.finditer(text)),
    )
    if routes and not is_test:
        findings.append(Finding(
            UNIT_ARCHITECTURE, "REST API endpoints", location(routes[0][0]),
            _names(
                target if verb.lower() in {"route", "path", "re_path", "request"}
                else f"{verb.upper()} {target}"
                for _, verb, target in routes
            ),
        ))
    for statement, unit_type, pattern in _CODE_SIGNS:
        match = pattern.search(text)
        if match and not is_test:
            findings.append(Finding(unit_type, statement, location(match.start())))
    return findings, _technologies(_imports_in(text)), is_test


def _read_source(path: str, data: bytes, cls: Classification, limits: ProjectLimits) -> ParsedArtifact:
    text, note = _decode(data, limits.max_text_chars_per_file)
    if not text.strip():
        raise Unreadable("The file is empty.")
    if len(text) > 5000 and len(text) / (text.count("\n") + 1) > 1000:
        raise Unreadable("This file is generated or compressed code, so it was not read.")
    findings, technologies, is_test = _program(text, cls.label, path)
    return _artifact(path, data, cls, findings, note, technologies=technologies, is_test=is_test)


# ── Dependency and build files ───────────────────────────────────────────────

_REQUIREMENT = re.compile(r"[<>=!~\[;#@ ]")


def _load_yaml(text: str) -> Any:
    import yaml  # noqa: PLC0415 -- a resume never needs it, and each start of the reader is waited for

    try:
        return yaml.safe_load(text)
    except (yaml.YAMLError, ValueError, RecursionError):
        return None


def _keys(value: Any) -> list[str]:
    return [str(key) for key in value] if isinstance(value, dict) else []


def _dependencies(name: str, text: str) -> list[str]:
    """The declared dependencies of one manifest. A malformed file raises."""
    if name in {"package.json", "composer.json"}:
        payload = json.loads(text)
        return [
            dep
            for key in ("dependencies", "devDependencies", "require", "require-dev")
            for dep in _keys(payload.get(key))
        ]
    if name == "requirements.txt":
        lines = (line.strip() for line in text.splitlines())
        return [_REQUIREMENT.split(line, maxsplit=1)[0] for line in lines if line and line[0] not in "-#"]
    if name in {"pyproject.toml", "cargo.toml", "pipfile"}:
        import tomllib  # noqa: PLC0415 -- as in `_load_yaml`

        payload = tomllib.loads(text)
        project = payload.get("project") or {}
        poetry = ((payload.get("tool") or {}).get("poetry") or {})
        listed = list(project.get("dependencies") or [])
        for group in (project.get("optional-dependencies") or {}).values():
            listed.extend(group)
        for group in (payload.get("dependency-groups") or {}).values():
            listed.extend(item for item in group if isinstance(item, str))
        tables = [
            payload.get("dependencies"), payload.get("dev-dependencies"),
            payload.get("packages"), payload.get("dev-packages"),
            poetry.get("dependencies"), poetry.get("dev-dependencies"),
            *[(group or {}).get("dependencies") for group in (poetry.get("group") or {}).values()],
        ]
        return [_REQUIREMENT.split(str(item), maxsplit=1)[0] for item in listed] + [
            key for table in tables for key in _keys(table) if key.lower() != "python"
        ]
    if name in {"pubspec.yaml", "environment.yml"}:
        payload = _load_yaml(text)
        payload = payload if isinstance(payload, dict) else {}
        listed = payload.get("dependencies")
        if isinstance(listed, list):
            return [_REQUIREMENT.split(item, maxsplit=1)[0] for item in listed if isinstance(item, str)]
        return _keys(listed) + _keys(payload.get("dev_dependencies"))
    if name == "go.mod":
        modules = re.findall(r"^[ \t]{0,20}(?:require[ \t]{1,20})?([\w./-]{3,200})[ \t]{1,20}v\d", text, re.M)
        return [module for module in modules if "." in module]
    if name == "pom.xml":
        return re.findall(r"<artifactId>([\w.-]{1,100})</artifactId>", text)
    if name.startswith("build.gradle"):
        coordinates = re.findall(
            r"""\b(?:implementation|api|compileOnly|runtimeOnly|testImplementation)[ \t]{0,20}(?:\([ \t]{0,20})?['"]([\w.:-]{1,160})""",
            text,
        )
        return [(c.split(":") + [c])[1] if ":" in c else c for c in coordinates]
    if name == "gemfile":
        return re.findall(r"^[ \t]{0,20}gem[ \t]{1,20}['\"]([\w-]{1,80})", text, re.M)
    if name in {"setup.py", "setup.cfg", "mix.exs", "description"}:
        return re.findall(r"""['"{:\n][ \t]{0,20}:?([A-Za-z][\w.-]{1,60})[ \t]{0,20}(?=[<>=~,'"])""", text)[:80]
    return []


def _read_manifest(path: str, data: bytes, cls: Classification, limits: ProjectLimits) -> ParsedArtifact:
    text, note = _decode(data, limits.max_text_chars_per_file)
    name = cls.label
    try:
        dependencies = _dependencies(name, text)
    except (ValueError, AttributeError, TypeError) as exc:  # JSON and TOML errors are ValueErrors
        raise Unreadable("This dependency file is malformed, so it could not be read.") from exc
    findings: list[Finding] = []
    technologies = _technologies(dependencies)
    if dependencies:
        findings.append(Finding(UNIT_TECHNOLOGY, "Declared dependencies", None, _names(dependencies)))
    if name.startswith("dockerfile"):
        bases = re.findall(r"^FROM[ \t]{1,20}([\w./:-]{1,80})", text, re.M | re.I)
        technologies = sorted({*technologies, "Docker", *_technologies(b.split(":")[0] for b in bases)})
        findings.append(Finding(UNIT_INFRASTRUCTURE, "Container build", "line 1", _names(bases)))
    elif "compose" in name and name.endswith((".yml", ".yaml")):
        payload = _load_yaml(text)
        services = _keys(payload.get("services")) if isinstance(payload, dict) else []
        images = re.findall(r"^[ \t]{1,40}image:[ \t]{0,20}['\"]?([\w./-]{1,80})", text, re.M)
        technologies = sorted({*technologies, "Docker", *_technologies(images)})
        findings.append(Finding(
            UNIT_ARCHITECTURE if len(services) > 1 else UNIT_INFRASTRUCTURE,
            "Several services run together" if len(services) > 1 else "Container setup",
            None, _names(services),
        ))
    elif name in {"makefile", "cmakelists.txt"}:
        targets = re.findall(
            r"^([A-Za-z][\w.-]{0,60})[ \t]{0,20}:(?!=)|add_(?:executable|library)\([ \t]{0,20}([\w-]{1,60})", text, re.M
        )
        findings.append(Finding(UNIT_INFRASTRUCTURE, "Build steps", None, _names(a or b for a, b in targets)))
    return _artifact(path, data, cls, findings, note, technologies=technologies)


# ── Settings, structured data and infrastructure ─────────────────────────────


def _read_config(path: str, data: bytes, cls: Classification, limits: ProjectLimits) -> ParsedArtifact:
    text, note = _decode(data, limits.max_text_chars_per_file)
    findings: list[Finding] = []
    technologies: list[str] = []
    resources = re.findall(r'^[ \t]{0,20}resource[ \t]{1,20}"([\w-]{1,80})"', text, re.M) + re.findall(
        r"^[ \t]{0,20}resource[ \t]{1,20}\w{1,60}[ \t]{1,20}'([\w./@-]{1,100})'", text, re.M
    )
    if is_ci_path(path):
        payload = _load_yaml(text)
        jobs = _keys(payload.get("jobs")) if isinstance(payload, dict) else []
        findings.append(Finding(UNIT_INFRASTRUCTURE, "Continuous integration workflow", None, _names(jobs)))
    elif cls.label in {"Terraform", "Bicep"}:
        technologies = sorted({cls.label, *_technologies(r.split("_")[0] for r in resources)})
        findings.append(Finding(
            UNIT_INFRASTRUCTURE, "Cloud infrastructure written as code", None, _names(resources)
        ))
    elif cls.label == "YAML" and re.search(r"^apiVersion:", text, re.M):
        technologies = ["Kubernetes"]
        findings.append(Finding(
            UNIT_INFRASTRUCTURE, "Kubernetes deployment", None,
            _names(re.findall(r"^kind:[ \t]{0,20}(\w{1,60})", text, re.M)),
        ))
    elif cls.label == "Process model":
        steps = re.findall(r"<(?:\w{1,40}:)?\w{0,60}[tT]ask\b[^<>]{0,300}?\bname=\"([^\"]{1,120})", text)
        findings.append(Finding(UNIT_ENGINEERING, "Business process model", None, _names(steps)))
    elif cls.label == "Map data":
        places = re.findall(r"<name>([^<]{1,120})</name>", text)
        findings.append(Finding(UNIT_ENGINEERING, "Map data", None, _names(places)))
    else:
        # A file cut at the reading limit no longer parses; its keys still show.
        payload = _load_yaml(text) if cls.label == "YAML" else None
        if cls.label == "JSON":
            try:
                payload = json.loads(text)
            except (ValueError, RecursionError):
                payload = None
        if isinstance(payload, dict) and ("openapi" in payload or "swagger" in payload):
            findings.append(Finding(
                UNIT_ARCHITECTURE, "REST API description", None, _names(_keys(payload.get("paths")))
            ))
        else:
            row = payload[0] if isinstance(payload, list) and payload else payload
            keys = _keys(row) or re.findall(r"^[ \t]{0,80}[\"']?([\w.-]{1,60})[\"']?[ \t]{0,20}[:=]", text, re.M)
            findings.append(Finding(UNIT_DATA, f"Structured data or settings in {cls.label}", None, _names(keys)))
    return _artifact(path, data, cls, findings, note, technologies=technologies)


# ── Documents and presentations ──────────────────────────────────────────────


@dataclass
class _Section:
    location: str | None
    heading: str
    #: Joined once at the end: adding to one long string copies it every time.
    parts: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "".join(self.parts)


class _HtmlText(HTMLParser):
    """The text a person would read, with headings marked as Markdown."""

    _SILENT = {"script", "style", "template", "noscript"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._silent = 0

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in self._SILENT:
            self._silent += 1
        elif tag in {"h1", "h2", "h3"}:
            self.parts.append("\n# ")
        elif tag in {"p", "div", "li", "br", "tr", "section"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SILENT:
            self._silent = max(0, self._silent - 1)
        elif tag in {"h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._silent:
            self.parts.append(data)


_RTF_TOKEN = re.compile(r"\\([a-z]{1,32})(-?\d{1,10})? ?|\\'([0-9a-fA-F]{2})|\\([^a-z])|([{}])|([^\\{}]+)")
_RTF_SILENT = frozenset({"fonttbl", "colortbl", "stylesheet", "info", "pict", "object", "generator", "themedata"})


def _rtf_text(text: str) -> str:
    out: list[str] = []
    silent: list[bool] = [False]
    for word, _number, code, symbol, brace, plain in _RTF_TOKEN.findall(text):
        if brace == "{":
            silent.append(silent[-1])
        elif brace == "}":
            if len(silent) > 1:
                silent.pop()
        elif symbol == "*" or word in _RTF_SILENT:
            silent[-1] = True
        elif silent[-1]:
            continue
        elif word in {"par", "line", "sect", "page"}:
            out.append("\n")
        elif word in {"tab", "cell"}:
            out.append(" ")
        elif code:
            out.append(bytes([int(code, 16)]).decode("cp1252", errors="replace"))
        elif plain:
            out.append(plain.replace("\r", "").replace("\n", ""))
    return "".join(out)


#: Markup a reader of the rendered page never sees: tags, badges and link targets.
_MARKUP = (
    (re.compile(r"</?[a-zA-Z][^<>]{0,500}>"), " "),
    (re.compile(r"!\[[^\]\n]{0,200}\](?:\([^)\n]{0,500}\)|\[[^\]\n]{0,80}\])"), " "),
    (re.compile(r"\[([^\]\n]{1,200})\](?:\([^)\n]{0,500}\)|\[[^\]\n]{0,80}\])"), r"\1"),
    (re.compile(r"[*_`]{2,3}"), ""),
)


def _plain(text: str) -> str:
    for pattern, replacement in _MARKUP:
        text = pattern.sub(replacement, text)
    return text


def _without_comments(text: str) -> str:
    """The text a reader of the page sees. The line ends stay, so every place
    is still right, and a comment nobody closed hides the rest, as it does on
    the page."""
    kept: list[str] = []
    at = 0
    while (start := text.find("<!--", at)) >= 0:
        end = text.find("-->", start + 4)
        end = len(text) if end < 0 else end + 3
        kept += (text[at:start], " ", "\n" * text.count("\n", start, end))
        at = end
    return "".join(kept) + text[at:]


_LATEX_HEADING = re.compile(r"\\(?:chapter|section|subsection)\*?\{([^}\n]{2,160})\}")


def _heading(line: str) -> str:
    """The words of a Markdown or LaTeX heading, or nothing."""
    line = line.rstrip(" \t#")
    if match := _LATEX_HEADING.fullmatch(line):
        return match.group(1)
    words = line.lstrip("#")
    if not 1 <= len(line) - len(words) <= 4 or words[:1] not in {" ", "\t"}:
        return ""
    words = words.strip()
    return words if 2 <= len(words) <= 160 else ""


def _text_sections(text: str) -> list[_Section]:
    """Split at headings; a text with none is split at its blank lines."""
    sections: list[_Section] = []
    lines = text.splitlines()
    for number, line in enumerate(lines, start=1):
        heading = _heading(line)
        underlined = (
            number < len(lines)
            and 2 <= len(line.strip()) <= 160
            and re.fullmatch(r"([=\-~^])\1{2,}", lines[number].strip()) is not None
        )
        if heading or underlined:
            sections.append(_Section(f"line {number}", heading or line))
        elif sections:
            sections[-1].parts.append(line + "\n")
        elif line.strip():
            sections.append(_Section(f"line {number}", "", [line + "\n"]))
    if len(sections) > 1 or not sections:
        return sections
    body = sections[0]
    position = 1
    pieces: list[_Section] = []
    for block in re.split(r"(\n[ \t]{0,80}\n)", body.text):
        if len(block.split()) >= 5:
            pieces.append(_Section(f"line {position}", body.heading if not pieces else "", [block]))
        position += block.count("\n")
    return pieces or sections


def _document(
    path: str, data: bytes, cls: Classification, sections: list[_Section],
    note: str | None, scan: invisible_text.IntakeScan, statement: str,
) -> ParsedArtifact:
    readme = path.replace("\\", "/").rsplit("/", 1)[-1].lower().startswith("readme")
    findings = []
    for section in sections:
        visible = invisible_text.scan_text(section.text).normalised_text
        heading = section.heading
        if cls.label == "Markdown":
            visible, heading = _plain(visible), _plain(heading)
        text, heading = printable(visible), _names([heading])
        if text or heading:
            findings.append(Finding(
                UNIT_DOCUMENTATION if cls.reader == "text" else UNIT_ENGINEERING,
                README if readme else statement,
                section.location, heading, _cut(text, MAX_EXCERPT_CHARS),
            ))
        if len(findings) >= MAX_SECTIONS:
            note = note or "Only the first part of this long document was read."
            break
    if not findings:
        raise Unreadable(
            "No text was found in this file. A scanned or picture-only document cannot be read."
        )
    note = " ".join(part for part in (note, scan.limitation(), scan.scan_limitation) if part) or None
    artifact = _artifact(path, data, cls, findings, note)
    artifact.is_readme = readme
    artifact.intake_scan = scan.as_json()
    return artifact


def _cut(text: str, limit: int) -> str:
    """At most `limit` characters, ending at a word."""
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0]


def _read_text(path: str, data: bytes, cls: Classification, limits: ProjectLimits) -> ParsedArtifact:
    text, note = _decode(data, limits.max_text_chars_per_file)
    if cls.label == "HTML":
        reader = _HtmlText()
        reader.feed(text)
        text = "".join(reader.parts)
    elif cls.label == "Rich text":
        text = _rtf_text(text)
    elif cls.label == "Markdown":
        text = _without_comments(text)
    scan = invisible_text.scan_text(text)
    return _document(path, data, cls, _text_sections(text), note, scan, "Written document")


class TextParts(list[str]):
    """The pieces of a text. Refuses the piece that makes it too long, so the
    whole is never built first and measured after."""

    def __init__(self) -> None:
        super().__init__()
        self._left = MAX_TEXT_CHARS

    def add(self, piece: str) -> None:
        self.spend(piece)
        self.append(piece)

    def spend(self, piece: str) -> None:
        self._left -= len(piece)
        self.check()

    def check(self) -> None:
        if self._left < 0:
            raise Unreadable("This file holds more text than the limit, so it was not read.")


def pdf_page_text(page: Any) -> str:
    """The text of one page, counted while it is read: one page can draw the
    same form again and again."""
    seen = TextParts()
    text = page.extract_text(visitor_text=lambda piece, *_place: seen.spend(piece or "")) or ""
    seen.check()  # the library catches what is raised inside a form
    return text


def _read_pdf(path: str, data: bytes, cls: Classification, limits: ProjectLimits) -> ParsedArtifact:
    from pypdf import PdfReader  # noqa: PLC0415 -- heavy import, parse path only

    pages = PdfReader(io.BytesIO(data)).pages
    sections = []
    used = 0
    for number, page in enumerate(pages[:MAX_PDF_PAGES], start=1):
        text = pdf_page_text(page)
        used += len(text)
        first, _, rest = text.strip().partition("\n")
        heading = first if len(first) <= 80 else ""
        sections.append(_Section(f"page {number}", heading, [rest if heading else text]))
        if used > limits.max_text_chars_per_file:
            break
    note = f"Only the first {len(sections)} pages were read." if len(pages) > len(sections) else None
    scan = invisible_text.scan_document(path, data, "\n".join(s.text for s in sections))
    return _document(path, data, cls, sections, note, scan, "Document page")


def _read_docx(path: str, data: bytes, cls: Classification, limits: ProjectLimits) -> ParsedArtifact:
    document = open_word(data)
    sections = [_Section(None, "")]
    used = 0
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        used += len(text)
        if used > limits.max_text_chars_per_file:
            break
        if (paragraph.style.name if paragraph.style is not None else "").startswith(("Heading", "Title")):
            sections.append(_Section(f"section {len(sections)}", text))
        else:
            sections[-1].parts.append(text + "\n")
    for number, table in enumerate(document.tables[:10], start=1):
        if table.rows:
            cells = filter(None, invisible_text.word_cells(table.rows[0]))
            header = " | ".join(cell.text.strip() for cell in cells)
            sections.append(_Section(f"table {number}", "", [f"Table with columns {header}"]))
    note = "Only the first part of this long document was read." if used > limits.max_text_chars_per_file else None
    scan = invisible_text.scan_document(path, data, "\n".join(s.text for s in sections))
    return _document(path, data, cls, sections, note, scan, "Document section")


class _NoDeclarations:
    """Reads XML and keeps nothing, unless it declares a document type.

    An entity can only be declared inside one, and the parser itself says when
    one starts, whatever the encoding and wherever it is written. Office files
    never have one."""

    def doctype(self, _name: str, _public: str | None, _system: str | None) -> None:
        raise Unreadable("This file declares its own XML entities, so it was not opened.")

    def close(self) -> None:
        return None


class _Tree(_NoDeclarations, ElementTree.TreeBuilder):
    close = ElementTree.TreeBuilder.close


def _parse_xml(source: IO[bytes], target: Any) -> Any:
    """The one place XML is parsed. Fed a little at a time, because a refusal
    is raised only at the end of what was fed."""
    parser = ElementTree.XMLParser(target=target)
    while piece := source.read(1024):
        parser.feed(piece)
    return parser.close()


def _xml(data: bytes) -> ElementTree.Element:
    return _parse_xml(io.BytesIO(data), _Tree())


def _check_word_parts(archive: zipfile.ZipFile) -> None:
    """python-docx parses XML with its own parser, so every part it may parse
    is checked here first. It goes by the declared type and not by the name."""
    for entry in _xml(archive.read("[Content_Types].xml")):
        part = _attribute(entry, "PartName") or "." + _attribute(entry, "Extension")
        kind = _attribute(entry, "ContentType").split(";")[0].strip().lower()
        if kind.endswith("xml") and not part.lower().endswith((".xml", ".rels")):
            raise Unreadable("A part of this document has the wrong name, so it was not opened.")
    for name in archive.namelist():
        if name.lower().endswith((".xml", ".rels")):
            with archive.open(name) as part_file:
                _parse_xml(part_file, _NoDeclarations())


def open_word(data: bytes) -> Any:
    """THE ONE WAY an uploaded Word file is opened: checked in full, then given
    to the library. Raises `Unreadable` or `ArchiveRejected`."""
    import docx  # noqa: PLC0415 -- heavy import, parse path only

    with archive_safety.open_office_file(data) as archive:
        _check_word_parts(archive)
    return docx.Document(io.BytesIO(data))


def _local(tag: Any) -> str:
    return str(tag).rsplit("}", 1)[-1]


def _attribute(element: ElementTree.Element, name: str) -> str:
    return next((v for k, v in element.attrib.items() if _local(k) == name), "")


def _read_pptx(path: str, data: bytes, cls: Classification, limits: ProjectLimits) -> ParsedArtifact:
    sections = []
    used = 0
    with archive_safety.open_office_file(data) as archive:
        slides = sorted(
            (int(m.group(1)), name)
            for name in archive.namelist()
            if (m := re.fullmatch(r"ppt/slides/slide(\d{1,5})\.xml", name))
        )
        for number, name in slides[:MAX_SECTIONS]:
            lines: list[str] = []
            for paragraph in _xml(archive.read(name)).iter():
                if _local(paragraph.tag) != "p":
                    continue
                line = "".join(run.text or "" for run in paragraph.iter() if _local(run.tag) == "t").strip()
                if line:
                    lines.append(line)
                    used += len(line)
                if used > limits.max_text_chars_per_file:
                    break
            if lines:
                sections.append(_Section(f"slide {number}", lines[0], ["\n".join(lines[1:])]))
            if used > limits.max_text_chars_per_file:
                break
    whole = len(slides) <= MAX_SECTIONS and used <= limits.max_text_chars_per_file
    note = None if whole else "Only the first slides of this long presentation were read."
    scan = invisible_text.scan_text("\n".join(f"{s.heading}\n{s.text}" for s in sections))
    return _document(path, data, cls, sections, note, scan, "Presentation slide")


def _read_odf(path: str, data: bytes, cls: Classification, limits: ProjectLimits) -> ParsedArtifact:
    with archive_safety.open_office_file(data) as archive:
        root = _xml(archive.read("content.xml"))
    if cls.label == "OpenDocument spreadsheet":
        findings, functions = [], Counter()
        tables = [e for e in root.iter() if _local(e.tag) == "table"][:MAX_SHEETS]
        for number, table in enumerate(tables, start=1):
            header: list[str] = []
            for row in [e for e in table.iter() if _local(e.tag) == "table-row"][:MAX_SHEET_ROWS]:
                cells = [e for e in row if _local(e.tag) == "table-cell"]
                texts = ["".join(cell.itertext()).strip() for cell in cells]
                header = header or ([t for t in texts if t] if sum(map(bool, texts)) > 1 else [])
                for cell in cells:
                    functions.update(_FUNCTION.findall(_attribute(cell, "formula")))
            findings.append(_sheet(number, _attribute(table, "name"), header))
        return _workbook(path, data, cls, findings, functions, None)
    sections = [_Section(None, "")]
    page = used = 0
    for element in root.iter():
        tag = _local(element.tag)
        if tag == "page":
            page += 1
            sections.append(_Section(f"slide {page}", ""))
        elif tag in {"h", "p"}:
            text = "".join(element.itertext()).strip()
            used += len(text)
            if used > limits.max_text_chars_per_file:
                break
            if tag == "h":
                sections.append(_Section(f"section {len(sections)}", text))
            elif page and not sections[-1].heading:
                sections[-1].heading = text
            else:
                sections[-1].parts.append(text + "\n")
    note = "Only the first part of this long document was read." if used > limits.max_text_chars_per_file else None
    scan = invisible_text.scan_text("\n".join(s.text for s in sections))
    statement = "Presentation slide" if page else "Document section"
    return _document(path, data, cls, sections, note, scan, statement)


# ── Spreadsheets and tables ──────────────────────────────────────────────────

_FUNCTION = re.compile(r"\b([A-Z][A-Z0-9.]{1,30})\(")


def _sheet(number: int, name: str, header: list[str]) -> Finding:
    return Finding(UNIT_DATA, "Spreadsheet sheet", f"sheet {number}", _names([name, *header]))


def _workbook(
    path: str, data: bytes, cls: Classification, findings: list[Finding],
    functions: Counter, note: str | None,
) -> ParsedArtifact:
    if functions:
        findings.insert(0, Finding(
            UNIT_ENGINEERING, "Spreadsheet formulas", None, _names(n for n, _ in functions.most_common(MAX_NAMES))
        ))
    if not findings:
        raise Unreadable("No sheet was found in this workbook.")
    return _artifact(path, data, cls, findings, note)


def _read_xlsx(path: str, data: bytes, cls: Classification, limits: ProjectLimits) -> ParsedArtifact:
    with archive_safety.open_office_file(data) as archive:
        members = set(archive.namelist())
        strings: list[str] = []
        if "xl/sharedStrings.xml" in members:
            strings = [
                "".join(t.text or "" for t in item.iter() if _local(t.tag) == "t")
                for item in _xml(archive.read("xl/sharedStrings.xml"))
            ]
        targets = {
            _attribute(rel, "Id"): _attribute(rel, "Target").lstrip("/")
            for rel in _xml(archive.read("xl/_rels/workbook.xml.rels"))
        }
        sheets = [e for e in _xml(archive.read("xl/workbook.xml")).iter() if _local(e.tag) == "sheet"]
        findings, functions, notes = [], Counter(), []
        for number, sheet in enumerate(sheets[:MAX_SHEETS], start=1):
            relation = next((v for k, v in sheet.attrib.items() if k.endswith("}id")), "")
            target = targets.get(relation, "")
            member = target if target.startswith("xl/") else f"xl/{target}"
            header, whole = _xlsx_rows(archive, member, strings, functions) if member in members else ([], True)
            findings.append(_sheet(number, sheet.get("name", ""), header))
            if not whole and not notes:
                notes.append(f"Only the first {MAX_SHEET_ROWS} rows of each sheet were read.")
        if any(name.startswith("xl/charts/") for name in members):
            findings.append(Finding(UNIT_ENGINEERING, "Spreadsheet charts"))
        if any(name.startswith("xl/pivotTables/") for name in members):
            findings.append(Finding(UNIT_ENGINEERING, "Pivot tables"))
        if "xl/vbaProject.bin" in members:
            notes.append("The macros in this workbook were not opened.")
    return _workbook(path, data, cls, findings, functions, " ".join(notes) or None)


class _EnoughRows(Exception):
    """The sheet has more rows than are read."""


class _SheetRows(_Tree):
    """One sheet, a row at a time: the column names, and the formulas counted
    on the way. A row is emptied once it is read."""

    def __init__(self, strings: list[str], functions: Counter) -> None:
        super().__init__()
        self.header: list[str] = []
        self._strings, self._functions, self._rows = strings, functions, 0

    def end(self, tag: str) -> ElementTree.Element:
        element = super().end(tag)
        name = _local(tag)
        if name == "f":
            self._functions.update(_FUNCTION.findall(element.text or ""))
        elif name == "row":
            if self._rows >= MAX_SHEET_ROWS:
                raise _EnoughRows
            self._rows += 1
            self.header = self.header or self._columns(element)
            element.clear()
        return element

    def _columns(self, row: ElementTree.Element) -> list[str]:
        values = []
        for cell in row:
            raw = "".join(t.text or "" for t in cell.iter() if _local(t.tag) in {"v", "t"})
            if cell.get("t") == "s" and raw.isdigit() and int(raw) < len(self._strings):
                values.append(self._strings[int(raw)])
            elif cell.get("t") in {"inlineStr", "str"}:
                values.append(raw)
        return values if len(values) > 1 else []


def _xlsx_rows(
    archive: zipfile.ZipFile, member: str, strings: list[str], functions: Counter
) -> tuple[list[str], bool]:
    """The column names of one sheet, and whether every row was read."""
    rows = _SheetRows(strings, functions)
    with archive.open(member) as handle:
        try:
            _parse_xml(handle, rows)
        except _EnoughRows:
            return rows.header, False
    return rows.header, True


def _read_delimited(path: str, data: bytes, cls: Classification, limits: ProjectLimits) -> ParsedArtifact:
    text, note = _decode(data, limits.max_text_chars_per_file)
    rows = csv.reader(io.StringIO(text), delimiter="\t" if cls.label == "TSV" else ",")
    try:
        header = next((row for row in rows if any(cell.strip() for cell in row)), [])
    except csv.Error as exc:
        raise Unreadable("This table could not be read as rows and columns.") from exc
    if not header:
        raise Unreadable("The file is empty.")
    return _artifact(path, data, cls, [Finding(UNIT_DATA, "Data table", "line 1", _names(header))], note)


# ── Notebooks ────────────────────────────────────────────────────────────────

#: The languages a notebook may say it is written in. Any other word in that
#: place is the file's own text and is not repeated.
_LANGUAGES = {cls.label.lower(): cls.label for cls in FORMATS.values() if cls.family == FAMILY_SOURCE}


def _read_notebook(path: str, data: bytes, cls: Classification, limits: ProjectLimits) -> ParsedArtifact:
    # Read whole: a notebook cut at a character limit is not JSON any more.
    payload = json.loads(data.decode("utf-8", errors="replace"))
    cells = payload.get("cells") or []
    declared = ((payload.get("metadata") or {}).get("kernelspec") or {}).get("language") or "python"
    language = _LANGUAGES.get(str(declared).lower(), "Notebook")
    findings: list[Finding] = []
    technologies: set[str] = set()
    seen: set[str] = set()
    used = 0
    for number, cell in enumerate(cells, start=1):
        source = cell.get("source") or ""
        text = "".join(source) if isinstance(source, list) else str(source)
        used += len(text)
        if used > limits.max_text_chars_per_file * 4:
            break
        if cell.get("cell_type") == "code":
            found, used_technologies, _ = _program(
                text, language, "notebook", where=f"cell {number}"
            )
            technologies.update(used_technologies)
            for finding in found:
                if finding.statement not in seen:
                    seen.add(finding.statement)
                    findings.append(finding)
        elif cell.get("cell_type") == "markdown":
            for section in _text_sections(_without_comments(text))[:2]:
                findings.append(Finding(
                    UNIT_DOCUMENTATION, "Notebook explanation", f"cell {number}",
                    _names([section.heading]), _cut(printable(section.text), MAX_EXCERPT_CHARS),
                ))
    if not findings:
        raise Unreadable("This notebook has no code and no text.")
    note = "Only the first part of this long notebook was read." if used > limits.max_text_chars_per_file * 4 else None
    return _artifact(path, data, cls, findings[:MAX_SECTIONS], note, technologies=sorted(technologies))


# ── Engineering design files: metadata only ──────────────────────────────────

_CAD_NOTE = "Only the names and structure in this design file were read, not its geometry."


def _read_cad(path: str, data: bytes, cls: Classification, limits: ProjectLimits) -> ParsedArtifact:
    findings: list[Finding] = []

    def add(statement: str, names: Iterable[Any]) -> None:
        listed = _names(names)
        if listed:
            findings.append(Finding(UNIT_ENGINEERING, statement, None, listed))

    if cls.label == "STL" and not data.lstrip()[:5].lower() == b"solid":
        if len(data) < 84 or len(data) < 84 + 50 * struct.unpack("<I", data[80:84])[0]:
            raise Unreadable("This STL file is damaged or incomplete.")
        findings.append(Finding(UNIT_ENGINEERING, "3D model mesh (STL)"))
        return _artifact(path, data, cls, findings, _CAD_NOTE)

    text, _note = _decode(data, limits.max_text_chars_per_file * 8)
    if cls.label == "STEP":
        add("Parts in a 3D model (STEP)", re.findall(r"=\s{0,20}PRODUCT\s{0,20}\(\s{0,20}'[^']{0,200}'\s{0,20},\s{0,20}'([^']{1,200})'", text))
        if "NEXT_ASSEMBLY_USAGE_OCCURRENCE" in text:
            findings.append(Finding(UNIT_ENGINEERING, "Assembly of several parts (STEP)"))
        add("3D model (STEP)", re.findall(r"FILE_SCHEMA\s{0,20}\(\s{0,20}\(\s{0,20}'([^']{1,80})", text))
    elif cls.label == "IGES":
        if re.search(r"^.{72}S[ \t]{0,20}\d{1,9}[ \t\r]{0,20}$", text, re.M):
            findings.append(Finding(UNIT_ENGINEERING, "3D model (IGES)"))
    elif cls.label == "STL":
        if "facet normal" in text:
            findings.append(Finding(UNIT_ENGINEERING, "3D model mesh (STL)"))
            add("Solid named in the model (STL)", re.findall(r"^[ \t]{0,20}solid[ \t]{1,20}(\S.{0,80})$", text, re.M))
    elif cls.label == "OBJ":
        add("3D model objects (OBJ)", re.findall(r"^[og][ \t]{1,20}(\S.{0,80})$", text, re.M))
        if not findings and re.search(r"^v[ \t]", text, re.M):
            findings.append(Finding(UNIT_ENGINEERING, "3D model mesh (OBJ)"))
    elif cls.label == "DXF":
        pairs = [line.strip() for line in text.splitlines()]
        kinds = Counter(b for a, b in zip(pairs[::2], pairs[1::2]) if a == "0" and b.isalpha())
        for frame in ("SECTION", "ENDSEC", "TABLE", "ENDTAB", "EOF", "LAYER"):
            kinds.pop(frame, None)
        add("Drawing entities (DXF)", (kind.lower() for kind, _ in kinds.most_common(MAX_NAMES)))
        add("Drawing layers (DXF)", (b for a, b in zip(pairs[::2], pairs[1::2]) if a == "8"))
    elif cls.label == "IFC":
        kinds = Counter(re.findall(r"=\s{0,20}IFC([A-Z]{3,60})\s{0,20}\(", text))
        built = {
            kind: count for kind, count in kinds.items()
            if re.match(r"WALL|SLAB|BEAM|COLUMN|DOOR|WINDOW|STAIR|ROOF|FOOTING|PILE|SPACE|"
                        r"PIPE|DUCT|REINFORC|RAMP|RAILING|BRIDGE|ROAD", kind)
        }
        add("Building model elements (IFC)", (k.lower() for k, _ in Counter(built).most_common(MAX_NAMES)))
        add("Building storeys (IFC)", re.findall(r"IFCBUILDINGSTOREY\('[^']{0,60}',[^,]{0,40},'([^']{1,80})'", text))
        add("Building model (IFC)", re.findall(r"FILE_SCHEMA\s{0,20}\(\s{0,20}\(\s{0,20}'([^']{1,40})", text))
    elif cls.label == "KiCad":
        add("Circuit components (KiCad)", re.findall(r'\(property "Value" "([^"]{1,60})"', text))
        add("Circuit nets (KiCad)", re.findall(r'\(net \d{1,6} "([^"]{1,60})"\)', text))
    if not findings:
        raise Unreadable("This design file has no names or structure that could be read.")
    return _artifact(path, data, cls, findings, _CAD_NOTE)


# ── The registry and the one entry point ─────────────────────────────────────


def _artifact(
    path: str, data: bytes, cls: Classification, findings: list[Finding], note: str | None,
    *, technologies: list[str] | None = None, is_test: bool = False,
) -> ParsedArtifact:
    return ParsedArtifact(
        path=path, family=cls.family, label=cls.label, supported=True, size_bytes=len(data),
        limitation=note, findings=findings, technologies=technologies or [], is_test=is_test,
    )


Reader = Callable[[str, bytes, Classification, ProjectLimits], ParsedArtifact]

READERS: dict[str, Reader] = {
    "source": _read_source,
    "manifest": _read_manifest,
    "config": _read_config,
    "text": _read_text,
    "pdf": _read_pdf,
    "docx": _read_docx,
    "pptx": _read_pptx,
    "odf": _read_odf,
    "xlsx": _read_xlsx,
    "delimited": _read_delimited,
    "notebook": _read_notebook,
    "cad": _read_cad,
}


def not_read(path: str, size: int, reason: str | None) -> ParsedArtifact:
    """A file that is on the record and was not read, with the reason."""
    cls = classify(path)
    return ParsedArtifact(
        path=path, family=cls.family, label=cls.label, supported=False, size_bytes=size,
        limitation=reason or cls.limitation or "This file was not read.",
    )


def parse_file(path: str, data: bytes, limits: ProjectLimits) -> ParsedArtifact:
    """Read one file. Total: a file that cannot be read comes back recorded."""
    cls = classify(path)
    reader = READERS.get(cls.reader or "")
    if reader is None:
        return not_read(path, len(data), cls.limitation)
    try:
        return reader(path, data, cls, limits)
    except (Unreadable, archive_safety.ArchiveRejected) as exc:
        return not_read(path, len(data), str(exc))
    except Exception as exc:  # noqa: BLE001 -- one damaged file is recorded, never the project
        logger.warning(
            "project_reader.file_unreadable reader=%s error=%s", cls.reader, type(exc).__name__
        )
        return not_read(
            path, len(data), "The file could not be read. It may be damaged or protected."
        )
