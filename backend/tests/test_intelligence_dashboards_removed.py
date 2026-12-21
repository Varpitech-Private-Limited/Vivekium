"""The 18 intelligence dashboards are gone (owner 2026-12-21). One dashboard with
seven sections replaced them (docs/spec/INTELLIGENCE_DASHBOARD.md).

Deleted: the registry and its four tiers, the two dashboard routes, their
schemas, the metric definitions with product thresholds, and the metric engine
functions only they read. The alerts panel stays.
"""
from __future__ import annotations

import importlib.util
import re

from app.main import app
from app.services import metrics
from app.services.intelligence_dictionary import METRICS, SECTIONS
from tests.removal_sweep import BACKEND, normalised, sweep

PATTERN = re.compile(
    r"intelligence/dashboards|intelligence_metrics|services\.intelligence_dashboards|DashboardTierOut|DashboardIndexOut"
    r"|hm-sla-command-center|compute_metric\b|profile_review_latency|profile_review_sla|sourcing_precision"
    r"|time_to_fill_segments|18[- ]dashboard|18 (Talent )?Intelligence dashboards", re.I,
)


def test_no_backend_source_mentions_the_dashboards() -> None:
    assert PATTERN.search(normalised("the 18\n Intelligence dashboards")[0]), "the detector is blind"
    hits = sweep(PATTERN, exempt=(BACKEND / "tests" / "test_intelligence_dashboards_removed.py",
                                  BACKEND / "tests" / "test_intelligence_api.py"),
                 roots=(BACKEND / "app", BACKEND / "tests", BACKEND / "scripts", BACKEND / "harness"))
    assert not hits, hits


def test_the_modules_and_routes_are_gone_and_one_dashboard_is_left() -> None:
    for name in ("intelligence_dashboards", "intelligence_metrics"):
        assert importlib.util.find_spec(f"app.services.{name}") is None, name
    paths = [p for p in app.openapi()["paths"] if "/intelligence/" in p]
    assert "/api/v1/intelligence/overview" in paths and "/api/v1/intelligence/alerts" in paths
    assert not [p for p in paths if "dashboards" in p]
    assert not hasattr(metrics, "profile_review_latency")
    assert len(SECTIONS) == 7 and {m.section for m in METRICS.values()} == {s.key for s in SECTIONS}
