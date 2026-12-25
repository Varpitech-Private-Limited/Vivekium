"""Live evaluation mode (Humalligence E5), driven with an injected fake: it
refuses cleanly without wiring, stops itself at the cap and writes evidence."""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess

from app.evaluation import grading
from app.scripts import eval_live

#: The fake's per-call cost under this price: 800 fresh input + 400 cached + 80 output tokens.
PRICE = {"input": 1.0, "cached_input": 0.1, "output": 5.0}
PER_CALL = (800 * 1.0 + 400 * 0.1 + 80 * 5.0) / 1_000_000
PRICES = {"terra": PRICE}


def factory(tier):
    return grading.fake_grader(f"live-{tier}")


def refusing_factory(tier):
    raise RuntimeError("OPENAI key not configured")


def _args(tmp_path, *extra):
    return [
        "--grader", f"{__name__}:factory", "--prices", f"{__name__}:PRICES", "--tier", "terra",
        "--run-out", str(tmp_path / "run.json"), "--evidence", str(tmp_path / "EVAL.md"), *extra,
    ]


def test_live_mode_refuses_without_a_grader(monkeypatch, capsys) -> None:
    monkeypatch.setenv("EVAL_LIVE_GRADER", "")
    from app.core.config import get_settings

    get_settings.cache_clear()
    assert eval_live.main([]) == 2
    assert "needs a grader factory" in capsys.readouterr().err


def test_live_mode_refuses_when_the_factory_cannot_build(tmp_path, capsys) -> None:
    args = _args(tmp_path)
    args[1] = f"{__name__}:refusing_factory"
    assert eval_live.main(args) == 2
    assert "OPENAI key not configured" in capsys.readouterr().err
    assert not (tmp_path / "EVAL.md").exists()


def test_live_mode_refuses_without_a_price_for_the_tier(tmp_path, capsys) -> None:
    assert eval_live.main(_args(tmp_path)[:4] + ["--tier", "sol"]) == 2
    assert "no price for tier 'sol'" in capsys.readouterr().err


def test_the_run_stops_itself_before_crossing_the_cap(tmp_path) -> None:
    cap = PER_CALL * 5.5
    eval_live.main(_args(tmp_path, "--cap", str(cap), "--limit", "10", "--repeats", "2"))
    body = json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))
    assert body["stopped_at_cap"] is True
    assert body["calls"] == 5
    assert body["cost_usd"] <= cap
    md = (tmp_path / "EVAL.md").read_text(encoding="utf-8")
    assert "Stopped at the cap | yes" in md and "accuracy is unmeasured" in md
    # No model text: the fake's reason never reaches the evidence or the run file.
    assert "fake grade" not in md and "fake grade" not in json.dumps(body)


def test_eval_sh_is_valid_bash() -> None:
    bash = shutil.which("bash")
    assert bash, "bash runs scripts/eval.sh; it is on every CI runner"
    script = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "eval.sh"
    assert subprocess.run([bash, "-n", str(script)], check=False).returncode == 0


def test_compare_mode_writes_a_tier_report(tmp_path) -> None:
    prices = f"{__name__}:THREE"
    args = ["--compare", "luna,terra,sol", "--grader", f"{__name__}:factory", "--prices", prices,
            "--limit", "4", "--evidence", str(tmp_path / "TIERS.md")]
    assert eval_live.main(args) == 0
    body = json.loads((tmp_path / "TIERS.json").read_text(encoding="utf-8"))
    assert set(body["tiers"]) == {"luna", "terra", "sol"}
    assert "indicative only" in (tmp_path / "TIERS.md").read_text(encoding="utf-8")


THREE = {"luna": PRICE, "terra": PRICE, "sol": PRICE}
