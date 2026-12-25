"""WAF stays off until asked for, and the AI alarms read lines the code writes."""
from __future__ import annotations

import pathlib
import re

REPO = pathlib.Path(__file__).resolve().parents[2]
MODULES = REPO / "infra" / "modules"


def _read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def test_waf_is_off_by_default_and_the_managed_groups_only_count():
    """Register W-34 decided no WAF, and a release applies whatever the default is."""
    for path in (MODULES / "edge" / "variables.tf", REPO / "infra" / "production" / "variables.tf"):
        assert re.search(r'variable "enable_waf" \{[^}]*?default\s*=\s*false', _read(path)), path
    waf = _read(MODULES / "edge" / "waf.tf")
    assert "count    = var.enable_waf ? 1 : 0" in waf
    assert re.search(r"override_action \{\s*count \{\}", waf)
    assert "web_acl_id          = one(aws_wafv2_web_acl.edge[*].arn)" in _read(MODULES / "edge" / "distribution.tf")


# The log literals the filters read. Once every lane is merged, each must appear
# in backend/app; a filter whose line nothing writes counts nothing, silently.
EXPECTED_LOG_LITERALS = (
    "ai.call ",
    "outcome=refusal",
    "outcome=truncated",
    "outcome=schema_violation",
    "outcome=unavailable",
    "ai.spend_cap_exceeded_live",
    "ai.health metric=",
    "ai.drift ",
    "interview.injection_attempt",
    "safety.chunk_quarantined",
)


def test_the_ai_alarms_read_exactly_the_expected_log_lines():
    ai = _read(MODULES / "observability" / "ai.tf")
    patterns = " ".join(re.findall(r'pattern\s*=\s*"(.*?)" \}', ai))
    terms = set(re.findall(r'\\"(.*?)\\"', patterns))
    assert terms == set(EXPECTED_LOG_LITERALS)
    assert "interview.violation" not in patterns


def test_telemetry_export_is_off_by_default_and_never_captures_content():
    for path in (MODULES / "functions" / "variables.tf", REPO / "infra" / "production" / "variables.tf"):
        assert re.search(r'variable "otel_exporter_otlp_endpoint" \{[^}]*?default\s*=\s*""', _read(path)), path
    main = _read(MODULES / "functions" / "main.tf")
    assert 'var.otel_exporter_otlp_endpoint == "" ? {}' in main
    assert 'OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT = "NO_CONTENT"' in main
