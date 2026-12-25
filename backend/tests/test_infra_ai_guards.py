"""WAF stays off until asked for, and the AI alarms read lines the code writes."""
from __future__ import annotations

import pathlib
import re

REPO = pathlib.Path(__file__).resolve().parents[2]
MODULES = REPO / "infra" / "modules"
APP = REPO / "backend" / "app"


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


def test_the_injection_alarm_reads_lines_the_application_writes():
    ai = _read(MODULES / "observability" / "ai.tf")
    turns = _read(APP / "services" / "assessment_conversation" / "turns.py")
    assert "interview.violation" in ai and '"interview.violation conversation_id=%s position=%d label=%s"' in turns
    assert 'LABEL_INJECTION = "injection"' in _read(APP / "services" / "assessment_conversation" / "followup.py")
    assert "safety.chunk_quarantined" in ai
    assert '"safety.chunk_quarantined ' in _read(APP / "services" / "safety" / "content.py")


def test_the_health_alarms_watch_every_outcome_the_router_reports():
    ai = _read(MODULES / "observability" / "ai.tf")
    for outcome in ("refusal", "truncated", "schema_violation", "unavailable"):
        assert f"outcome={outcome}" in ai
    assert "ai.health metric=" in ai and "ai.drift " in ai


def test_telemetry_export_is_off_by_default_and_never_captures_content():
    for path in (MODULES / "functions" / "variables.tf", REPO / "infra" / "production" / "variables.tf"):
        assert re.search(r'variable "otel_exporter_otlp_endpoint" \{[^}]*?default\s*=\s*""', _read(path)), path
    main = _read(MODULES / "functions" / "main.tf")
    assert 'var.otel_exporter_otlp_endpoint == "" ? {}' in main
    assert 'OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT = "NO_CONTENT"' in main
