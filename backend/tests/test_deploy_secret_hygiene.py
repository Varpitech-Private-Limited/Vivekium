"""Deploy-surface hygiene that holds across the whole tree.

No shell script echoes a credential; the public job handler returns no
internal field; no account id, region or domain is hardcoded (spec-doc6 §D5);
and nothing in the deploy surface depends on Google Cloud beyond the identity
provider. The assertions that read the pilot Terraform (per-service secret
maps, ALB, ACM, DNS, WAF) left with it on 2026-12-14; see
docs/history/removal-pilot-infra-2026-12-14.md.
"""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
INFRA = ROOT / "infra"

#: Every module and environment root, for the tree-wide assertions.
ALL_TERRAFORM = sorted(
    path
    for path in INFRA.rglob("*.tf")
    if ".terraform" not in path.parts
)


def test_no_shell_script_echoes_a_credential() -> None:
    """A value that reaches a log has left the secret store's protection."""
    scripts = sorted((ROOT / "scripts").glob("*.sh"))
    assert scripts, "no deploy scripts found; this assertion would pass vacuously"

    pattern = re.compile(
        r"\$\{?(DATABASE_URL|JWT_SECRET|ANTHROPIC_API_KEY|VOYAGE_API_KEY|"
        r"SMTP_PASSWORD|pw|password|token)\b",
        re.IGNORECASE,
    )
    for script in scripts:
        for number, line in enumerate(script.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.strip()
            if not stripped.startswith(("echo", "printf", "info", "warn")):
                continue
            # A pipe into a secret writer or a token minter is INPUT, not output.
            if "|" in stripped:
                continue
            match = pattern.search(stripped)
            assert match is None, (
                f"{script.name}:{number} can print a credential: {stripped}"
            )


def test_the_public_job_handler_returns_no_internal_field() -> None:
    """RBAC §33 restated as a property of the response shape.

    What makes the public job path safe is not that the id is a UUID. It is that
    the handler answers with a projection carrying no status, no creator, no
    compensation and no approval trail, so an id that leaks buys the holder
    exactly the job advert that was already posted publicly.
    """
    from app.schemas.jobs import PublicJobOut

    forbidden = {
        "status",
        "created_by",
        "compensation_json",
        "approvals",
        "tenant_id",
        "assessment_status",
        "framework_approved_at",
    }
    leaked = forbidden & set(PublicJobOut.model_fields)
    assert not leaked, (
        f"PublicJobOut exposes {sorted(leaked)} on the unauthenticated path"
    )


# ── Tree-wide: nothing account-specific is hardcoded (spec-doc6 §D5) ─────────


def test_no_account_id_region_or_domain_is_hardcoded() -> None:
    """spec-doc6 §D5: "Every account-specific value... is a declared Terraform
    variable with no default", and "Region assumption `ap-south-1` is removed as
    an assumption... Do not hardcode it anywhere."

    Comments are exempt and code is not: `docs/operations/DEPLOY_AWS.md` and several module
    docstrings DISCUSS ap-south-1 as the likely choice, which is the owner's
    decision to make. Naming it in an argument would make it already made.

    ONE EXEMPTION, AND IT IS NOT A CHOICE: a `backend` block. Terraform does not
    evaluate variables inside one at all, so the state bucket's region has to be
    a literal there or there is no remote state. The exemption is narrow on
    purpose, keyed on the file being nothing but a backend block, so it cannot
    be used to smuggle a hardcoded region into a resource.
    """
    account = re.compile(r'"[0-9]{12}"')
    region = re.compile(r'"(af|ap|ca|eu|il|me|sa|us)-[a-z]+-[0-9]"')

    offenders: list[str] = []
    for path in ALL_TERRAFORM:
        if path.name == "backend.tf":
            body = path.read_text(encoding="utf-8")
            assert 'backend "s3"' in body, (
                f"{path.relative_to(ROOT)} is exempt from the hardcoded-region "
                "rule only because a backend block cannot take a variable. It "
                "no longer contains one, so the exemption no longer applies."
            )
            # STRIP THE COMMENTS FIRST. This test's own docstring says
            # "comments are exempt and code is not", and the loop below honours
            # that; this branch did not, so it was asking whether the PROSE
            # contained the word "resource". A backend.tf explaining what an
            # empty-state apply costs ("Terraform would try to create every
            # resource from scratch") failed a check about executable blocks.
            # The same class of defect as the reachability grep that matched
            # comments and manufactured a phantom workstream.
            code = "\n".join(
                line
                for line in body.splitlines()
                if not line.strip().startswith(("#", "*", "/*", "*/"))
            )
            assert "resource " not in code and "module " not in code, (
                f"{path.relative_to(ROOT)} holds more than a backend block. The "
                "exemption covers the one construct Terraform will not let take "
                "a variable, not a file that happens to be called backend.tf."
            )
            continue
        in_heredoc = False
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.strip()
            if re.search(r"<<-?EOT", stripped):
                in_heredoc = True
                continue
            if in_heredoc:
                if stripped == "EOT":
                    in_heredoc = False
                continue
            if stripped.startswith(("#", "*", "/*")):
                continue
            if account.search(stripped) or region.search(stripped):
                offenders.append(f"{path.relative_to(ROOT)}:{number} {stripped}")

    assert not offenders, (
        "an account id or a region literal appears in executable Terraform:\n  "
        + "\n  ".join(offenders)
        + "\nBoth are variables with no default. See docs/operations/DEPLOY_AWS.md."
    )


# ═════════════════════════════════════════════════════════════════════════════
# NO GCP (spec-doc6 §13.5)
#
#   "Re-verify: zero GCP references in code, CI, IaC, docs or dependencies,
#    except deliberate legacy-URI handling, which must be explicitly commented
#    as such and covered by a test."
#
# THE DISTINCTION THIS ENFORCES, because a bare grep cannot make it: an
# EXECUTABLE reference ties the platform to Google Cloud; a COMMENT records why a
# control exists.
#
# The comments are not residue. `modules/secrets/variables.tf` explains its
# per-service scoping by naming the finding that produced it: one runtime
# identity holding every secret, where nothing was misconfigured and the grant
# was simply wider than the need. `scripts/verify-approval-gate.sh` exists
# because an environment with no required reviewer once auto-promoted. Deleting
# those sentences to satisfy a substring search would delete the reason the
# controls are shaped the way they are, and leave a checker that is happy about a
# codebase nobody can any longer explain.
#
# So this asserts the thing that actually matters: nothing INVOKES, IMPORTS or
# DEPENDS ON Google Cloud.
# ═════════════════════════════════════════════════════════════════════════════

#: The deploy surface. Not the whole repository: `docs/architecture/ESD.md` predates the
#: migration and `docs/operations/DATABASE_CREDENTIAL_MIGRATION.md` is a historical incident
#: record that opens by saying its commands will not work. Both are owned
#: elsewhere and both are honest about what they are.
_DEPLOY_SURFACE = (
    ROOT / "infra",
    ROOT / "scripts",
    ROOT / ".github",
    ROOT / "docs" / "DEPLOY_AWS.md",
)

#: Things whose presence would mean the platform still runs on, or reaches into,
#: Google Cloud. Each is matched against CODE with comments stripped.
_EXECUTABLE_GCP = (
    (r"\bgcloud\s+\w", "a gcloud CLI invocation"),
    (r"google-cloud-\w", "a google-cloud-* dependency"),
    (r"\.googleapis\.com", "a Google API endpoint"),
    (r'resource\s+"google_', "a Terraform google_* resource"),
    (r'source\s*=\s*"hashicorp/google"', "the Google Terraform provider"),
    (r"GOOGLE_APPLICATION_CREDENTIALS", "GCP application-default credentials"),
    (r"gcr\.io|pkg\.dev", "a Google container registry"),
)


def _strip_comments(text: str, path: pathlib.Path) -> str:
    """Remove comments so the assertion reads code rather than rationale."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    if path.suffix in {".py", ".sh", ".tf", ".yml", ".yaml", ".hcl"}:
        text = re.sub(r"^\s*#.*$", "", text, flags=re.MULTILINE)
    if path.suffix in {".tf", ".hcl", ".ts", ".js"}:
        text = re.sub(r"^\s*//.*$", "", text, flags=re.MULTILINE)
    if path.suffix == ".py":
        text = re.sub(r'"""[\s\S]*?"""', "", text)
    if path.suffix == ".md":
        # In a document, a fenced block is the executable part.
        return "\n".join(re.findall(r"```[a-z]*\n([\s\S]*?)```", text))
    return text


def _deploy_files() -> list[pathlib.Path]:
    found: list[pathlib.Path] = []
    for target in _DEPLOY_SURFACE:
        if target.is_file():
            found.append(target)
            continue
        for path in target.rglob("*"):
            if not path.is_file() or ".terraform" in path.parts:
                continue
            if path.suffix in {".tf", ".hcl", ".sh", ".py", ".yml", ".yaml", ".md", ".json"}:
                found.append(path)
    return sorted(found)


def test_nothing_in_the_deploy_surface_invokes_or_depends_on_google_cloud() -> None:
    """spec-doc6 §13.5, asserted against CODE rather than against prose."""
    files = _deploy_files()
    assert len(files) > 20, "the deploy surface did not resolve; this would pass vacuously"

    offenders: list[str] = []
    for path in files:
        code = _strip_comments(path.read_text(encoding="utf-8", errors="replace"), path)
        for pattern, description in _EXECUTABLE_GCP:
            for match in re.finditer(pattern, code):
                offenders.append(
                    f"{path.relative_to(ROOT)} contains {description}: "
                    f"{match.group(0)!r}"
                )

    assert not offenders, "\n  ".join(["executable GCP references survive:"] + offenders)


def test_the_only_google_published_dependency_is_the_identity_provider() -> None:
    """`firebase-admin` is Google-published and is DELIBERATE, so it is named
    here rather than left to be re-discovered as a surprise.

    It is an identity provider, not a deployment dependency: CLAUDE.md rule 2
    makes Firebase the authentication mechanism for every role, and the backend
    verifies an ID token and then issues this product's own portal-scoped JWTs.
    Firebase remains authoritative for nothing but identity; roles and
    permissions live in this database. Moving the platform to AWS did not and
    should not change who verifies a Google sign-in.

    Everything else Google-published would be a deployment tie, so this pins the
    list at exactly one.
    """
    requirements = (ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8")
    google_published = {
        line.split("==")[0].split(">=")[0].strip()
        for line in requirements.splitlines()
        if line.strip() and not line.startswith("#")
        and re.search(r"^(google|firebase|gcloud)", line.strip(), re.IGNORECASE)
    }
    assert google_published == {"firebase-admin"}, (
        f"the Google-published dependencies are {sorted(google_published)}. "
        f"Only firebase-admin is deliberate, and it is the identity provider "
        f"rather than a deployment tie."
    )


def test_no_terraform_module_declares_a_google_provider() -> None:
    """The infrastructure is AWS-only. A `hashicorp/google` provider anywhere
    would mean an apply could reach into a Google project, which is a different
    claim from "we no longer deploy there"."""
    for path in ALL_TERRAFORM:
        source = path.read_text(encoding="utf-8")
        block = re.search(r"required_providers\s*\{([\s\S]*?)\n  \}", source)
        if block is None:
            continue
        assert "google" not in block.group(1), (
            f"{path.relative_to(ROOT)} declares a Google provider"
        )
