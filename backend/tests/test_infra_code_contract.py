"""The code and the live infrastructure agree on names (TEST-11).

The suite records background work rather than running it, so a queue the code
sends to, a schedule left disabled or an alarm that watches a vendor the
product no longer uses would all pass every other test. This parses
`infra/production` and `infra/modules` as text, as `test_schedule_parity.py`
does: a plan needs an AWS account and this must hold in CI without one.

Secret VALUES are not in Terraform by design (the owner types them into
Parameter Store), so for the environment the check is: every setting that is
empty (or points at a laptop) by default is either wired by Terraform or listed
below with the reason it is not.
"""
from __future__ import annotations

import pathlib
import re

from app.core.config import Settings
from app.workers.registry import Queue

REPO = pathlib.Path(__file__).resolve().parents[2]
INFRA = REPO / "infra"


def _tf(folder: pathlib.Path) -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.tf")))


def test_every_queue_the_code_sends_to_exists_in_infra() -> None:
    declared = set(re.findall(r'^\s*"([\w-]+)"\s*=\s*\{\s*visibility_timeout_seconds', _tf(INFRA / "modules" / "queues"), re.M))
    assert declared, "no queues parsed: a parser that matches nothing passes by vacuum"
    assert {q.value for q in Queue} == declared


def test_production_nightly_schedules_are_enabled() -> None:
    block = re.search(r'module "schedules" \{(.*?)\n\}', _tf(INFRA / "production"), re.S)
    assert block, "infra/production: the schedules module moved or was removed"
    assert re.search(r"^\s*enabled\s*=\s*true\s*$", block.group(1), re.M), (
        "the nightly sweeps are disabled in production: the module default is false"
    )


def test_model_vendor_alarm_watches_the_routers_own_lines_not_bedrock() -> None:
    observability = _tf(INFRA / "modules" / "observability")
    router = (REPO / "backend" / "app" / "services" / "llm_router.py").read_text(encoding="utf-8")
    tokens = re.findall(r'"(llm_router\.[a-z_]+)"', observability)
    assert tokens, "no router tokens in the observability module"
    for token in tokens:
        assert f'"{token}' in router, f"{token} is no longer logged by the router"
    assert "AWS/Bedrock" not in observability, "A-32: Bedrock is withdrawn; its alarm can never fire"


_SECRET = "SecureString in Parameter Store, typed by the owner"
_LOCAL = "local development only; production does not read it"
_OWNER_FACT = "company fact typed by the owner into Parameter Store; no value is committed"
_OFF = "optional: the feature is off and says so while this is empty"

#: Settings Terraform deliberately does not supply, each with its reason. A new
#: setting lands here only with one; otherwise wire it in infra/production.
NOT_IN_TERRAFORM: dict[str, str] = {
    "DATABASE_URL": "functions use DB_IAM_USER, DB_ENDPOINT and DB_NAME",
    "REDIS_URL": "functions use TABLE_NAME (DynamoDB)",
    "DYNAMODB_ENDPOINT_URL": _LOCAL,
    "S3_ENDPOINT_URL": _LOCAL,
    "POSTGRES_MIGRATION_ROLE": "the migrate function signs in with the master secret",
    "FIREBASE_SERVICE_ACCOUNT_JSON": _SECRET,
    "OPENAI_GPT_TERRA": _SECRET,
    "OPENAI_GPT_LUNA": _SECRET,
    "VOYAGE_CONTEXT_4": _SECRET,
    "VOYAGE_RERANK_2_5": _SECRET,
    "TAVILY_API_KEY": _SECRET,
    "OPENAI_GPT_SOL": _SECRET + "; unused while CRITERION_RUBRICS is off (wire its SSM parameter before turning it on)",
    "OPENAI_GPT_ASTRA": "offline only (prompt optimisation, draft adjudication); no production task uses it",
    "EVAL_LIVE_GRADER": "an engineer's live evaluation run; production never reads it",
    "EVAL_LIVE_PRICES": "an engineer's live evaluation run; production never reads it",
    "SARVAM_API_KEY": _SECRET,
    "GITHUB_API_TOKEN": _SECRET,
    "EMAIL_SMTP_USERNAME": _SECRET,
    "EMAIL_SMTP_PASSWORD": _SECRET,
    "INBOUND_WEBHOOK_SECRET": _SECRET,
    "GOOGLE_OAUTH_CLIENT_ID": _SECRET,
    "GOOGLE_OAUTH_CLIENT_SECRET": _SECRET,
    "MICROSOFT_OAUTH_CLIENT_ID": _SECRET,
    "MICROSOFT_OAUTH_CLIENT_SECRET": _SECRET,
    "MAILBOX_TOKEN_KEYS": _SECRET,
    "MAILBOX_WEBHOOK_TOKEN": _SECRET,
    "CAL_WEBHOOK_SECRET": _SECRET,
    "RAZORPAY_KEY_ID": _SECRET,
    "RAZORPAY_KEY_SECRET": _SECRET,
    "RAZORPAY_WEBHOOK_SECRET": _SECRET,
    "DEMO_MODE_SECRET": _SECRET,
    "DEMO_MODE_SECRET_SHA256": _SECRET,
    "READYPICK_GSTIN": _OWNER_FACT,
    "INVOICE_SUPPLIER_PIN": _OWNER_FACT,
    "INVOICE_SUPPLIER_PHONE": _OWNER_FACT,
    "INVOICE_SUPPLIER_EMAIL": _OWNER_FACT,
    "INVOICE_SAC_CODE": _OWNER_FACT,
    "INVOICE_BANK_NAME": _OWNER_FACT,
    "INVOICE_BANK_ACCOUNT": _OWNER_FACT,
    "INVOICE_BANK_IFSC": _OWNER_FACT,
    "INVOICE_UPI_ID": _OWNER_FACT,
    "INBOUND_EMAIL_DOMAIN": _OFF,
    "GMAIL_PUBSUB_TOPIC": _OFF,
}


def _terraform_env_names() -> set[str]:
    """Keys assigned in an environment map of the functions that run the code."""
    text = "\n".join(
        _tf(folder)
        for folder in (
            INFRA / "production",
            INFRA / "modules" / "functions",
            INFRA / "modules" / "webhooks",
            INFRA / "modules" / "schedules",
        )
    )
    return set(re.findall(r"(?<![\w.])([A-Z][A-Z0-9_]+)\s*=(?!=)", text))


def test_no_setting_is_required_so_a_missing_one_never_stops_a_cold_start() -> None:
    required = [name for name, field in Settings.model_fields.items() if field.is_required()]
    assert not required, (
        f"{required} have no default: every function would fail to start without them. "
        "Give them a default, or wire them in Terraform and extend this test."
    )


def test_every_unset_setting_is_wired_by_terraform_or_excused() -> None:
    needs_value = {
        name.upper()
        for name, field in Settings.model_fields.items()
        if field.default == "" or "localhost" in str(field.default)
    }
    wired = _terraform_env_names()
    unwired = sorted(needs_value - wired - set(NOT_IN_TERRAFORM))
    assert not unwired, f"no Terraform environment entry and no stated reason: {unwired}"
    stale = sorted(set(NOT_IN_TERRAFORM) - (needs_value - wired))
    assert not stale, f"excused but now wired, defaulted or removed: {stale}"


def _runtime_sources() -> dict[str, str]:
    app = REPO / "backend" / "app"
    return {
        p.relative_to(app).as_posix(): p.read_text(encoding="utf-8")
        for p in app.rglob("*.py")
        if p.relative_to(app).parts[0] not in ("scripts", "evaluation")
    }


#: Read straight from the environment, not through Settings.
DIRECT_READS_NOT_IN_TERRAFORM = {
    "LOG_LEVEL": "defaults to INFO",
    "READYPICK_SECRETS": "Secrets Manager map of the retired stack; functions use PARAMETER_PATH",
    "RPN_PIPELINE_HALT": "owner kill switch: unset means nothing is halted",
    "OTEL_EXPORTER_OTLP_ENDPOINT": _OFF,
}


def test_every_direct_environment_read_is_wired_or_excused() -> None:
    read: set[str] = set()
    for source in _runtime_sources().values():
        constants = dict(re.findall(r'^(\w+)(?::\s*str)?\s*=\s*"([A-Z_0-9]+)"', source, re.M))
        for literal, name in re.findall(
            r'os\.(?:getenv|environ\.get)\(\s*(?:"([A-Z_0-9]+)"|([A-Z_]+)\b)', source
        ):
            if literal or name in constants:
                read.add(literal or constants[name])
    assert "PARAMETER_PATH" in read, "the scan matches nothing"
    unwired = sorted(read - _terraform_env_names() - set(DIRECT_READS_NOT_IN_TERRAFORM))
    assert not unwired, f"read from the environment, never supplied: {unwired}"


def test_the_only_parameter_store_reader_is_granted_every_path_terraform_names() -> None:
    readers = sorted(n for n, s in _runtime_sources().items() if re.search(r'client\(\s*"ssm"', s))
    assert readers == ["core/config.py"], f"a new SSM reader needs its path granted: {readers}"
    for module, paths in (
        ("functions", ("var.parameter_path", "local.relay_parameter_path")),
        ("webhooks", ("var.parameter_path",)),
    ):
        source = _tf(INFRA / "modules" / module)
        assert "ssm:GetParametersByPath" in source, module
        for path in paths:
            assert f"parameter${{{path}}}" in source, f"{module}: no grant for {path}"
    production = _tf(INFRA / "production")
    assert set(re.findall(r'parameter_path\s*=\s*"([^"]+)"', production)) == {
        "/vivekium/production/",
        "/vivekium/production/webhooks/",
    }


def test_every_function_named_in_infra_exists_and_the_code_invokes_none() -> None:
    functions = _tf(INFRA / "modules" / "functions")
    block = functions[functions.index("  functions = {") : functions.index("  # Reserved concurrency")]
    declared = set(re.findall(r"^    ([\w-]+)\s*=\s*\{", block, re.M)) | {"webhooks"}
    observability = _tf(INFRA / "modules" / "observability")
    used = set(re.findall(r'function_names\["([\w-]+)"\]', observability))
    used |= set(re.findall(r'\bfunction\s*=\s*"([\w-]+)"', observability))
    used |= set(re.findall(r'=\s*"(worker[\w-]*)"', functions))
    assert used, "no function names parsed"
    assert used <= declared, f"named but not created: {sorted(used - declared)}"
    invokers = [n for n, s in _runtime_sources().items() if re.search(r'client\(\s*"lambda"', s)]
    assert not invokers, (
        f"{invokers} invoke a function: assert here that the name exists in infra/modules/functions"
    )
