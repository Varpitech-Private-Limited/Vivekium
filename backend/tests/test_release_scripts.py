"""The two release scripts that guard production: moving `live`, and the destroy guard."""
from __future__ import annotations

import importlib.util
import pathlib

import pytest

SCRIPTS = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "release"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


move_live = _load("move_live")
guard_plan = _load("guard_plan")

FUNCTIONS = {k: {"name": f"vivekium-{k}", "version": "9"} for k in ("api", "web", "worker", "worker-long", "webhooks")}


class FakeAws:
    """A stub `aws`: live versions per function, and an optional update that fails."""

    def __init__(self, fail_on: str | None = None):
        self.live = {f"vivekium-{k}": "5" for k in FUNCTIONS}
        self.fail_on, self.calls = fail_on, 0

    def __call__(self, *args: str) -> str:
        name = args[args.index("--function-name") + 1]
        if args[1] == "get-alias":
            return self.live[name]
        self.calls += 1
        version = args[args.index("--function-version") + 1]
        if name == self.fail_on and version == "9":
            raise RuntimeError("update-alias failed: throttled")
        self.live[name] = version
        return ""


def test_move_sends_every_function_to_its_new_version_and_saves_the_old(tmp_path):
    fake, saved = FakeAws(), tmp_path / "saved.json"
    target = {k: v["version"] for k, v in FUNCTIONS.items()}
    assert move_live.move(FUNCTIONS, target, str(saved), fake, log=lambda *_: None) == 0
    assert set(fake.live.values()) == {"9"}
    assert set(__import__("json").loads(saved.read_text()).values()) == {"5"}


def test_a_failure_halfway_puts_all_five_back(tmp_path):
    fake = FakeAws(fail_on="vivekium-worker")  # the third function in sorted order fails
    target = {k: v["version"] for k, v in FUNCTIONS.items()}
    assert move_live.move(FUNCTIONS, target, str(tmp_path / "s.json"), fake, log=lambda *_: None) == 1
    assert set(fake.live.values()) == {"5"}


def test_restore_returns_exit_one_when_a_function_cannot_be_put_back():
    fake = FakeAws(fail_on="vivekium-web")
    assert move_live.restore(FUNCTIONS, {k: "9" for k in FUNCTIONS}, fake, log=lambda *_: None) == 1


def test_a_partial_target_moves_only_those_functions(tmp_path):
    fake = FakeAws()
    assert move_live.move(FUNCTIONS, {"api": "7"}, str(tmp_path / "s.json"), fake, log=lambda *_: None) == 0
    assert fake.live["vivekium-api"] == "7" and fake.live["vivekium-web"] == "5"


def test_an_unknown_function_moves_nothing(tmp_path):
    fake = FakeAws()
    assert move_live.move(FUNCTIONS, {"nope": "1"}, str(tmp_path / "s.json"), fake, log=lambda *_: None) == 2
    assert fake.calls == 0


def _plan(address: str, type_: str, actions: list[str]) -> dict:
    return {"resource_changes": [{"address": address, "type": type_, "change": {"actions": actions}}]}


@pytest.mark.parametrize("type_", sorted(guard_plan.PROTECTED))
def test_deleting_or_replacing_a_protected_resource_is_refused(type_):
    for actions in (["delete"], ["delete", "create"], ["create", "delete"]):
        assert guard_plan.violations(_plan(f"module.x.{type_}.this", type_, actions), set())


def test_ordinary_changes_pass_and_an_exact_override_allows_one_address():
    assert not guard_plan.violations(_plan("aws_rds_cluster.this", "aws_rds_cluster", ["update"]), set())
    assert not guard_plan.violations(_plan("aws_lambda_function.api", "aws_lambda_function", ["delete", "create"]), set())
    plan = _plan("aws_s3_bucket.this", "aws_s3_bucket", ["delete"])
    assert not guard_plan.violations(plan, {"aws_s3_bucket.this"})
    assert guard_plan.violations(plan, {"aws_s3_bucket"}), "a prefix is not an address"


def test_overrides_file_ignores_comments(tmp_path):
    f = tmp_path / "o.txt"
    f.write_text("# why\naws_s3_bucket.this  # reviewed 2026-12-15\n\n", encoding="utf-8")
    assert guard_plan.overrides(f) == {"aws_s3_bucket.this"}
    assert guard_plan.overrides(tmp_path / "missing.txt") == set()


check_migrations = _load("check_migrations")


def test_a_new_destructive_migration_needs_a_contract_after_marker():
    risky = {
        "a.py": "def upgrade():\n    op.drop_column('jobs', 'old')\n",
        "b.py": "def upgrade():\n    op.execute('ALTER TABLE jobs RENAME COLUMN a TO b')\n",
        "c.py": "def upgrade():\n    op.alter_column('jobs', 'a', type_=sa.Text())\n",
        "d.py": "def upgrade():\n    op.execute('DROP TABLE legacy')\n",
        "e.py": "def upgrade():\n    op.alter_column('jobs', 'a', existing_type=sa.Text(), nullable=False)\n",
        "f.py": "def upgrade():\n    op.execute('ALTER TABLE jobs ALTER COLUMN a SET NOT NULL')\n",
        "g.py": "def upgrade():\n    op.add_column('jobs', sa.Column('x', sa.Text(), nullable=False))\n",
    }
    assert len(check_migrations.offences(risky)) == 7
    marked = {k: "# contract-after: release-20261215-0123456789ab\n" + v for k, v in risky.items()}
    assert not check_migrations.offences(marked)


def test_additive_migrations_pass_unmarked():
    additive = {
        "a.py": "def upgrade():\n    op.add_column('jobs', sa.Column('x', sa.Text()))\n    op.create_index('i', 'jobs', ['x'])\n",
        "b.py": "def upgrade():\n    op.add_column('jobs', sa.Column('y', sa.Text(), nullable=False, server_default='a'))\n",
        "c.py": "def upgrade():\n    op.add_column('jobs', sa.Column('z', sa.Text()))\n    op.alter_column('jobs', 'w', nullable=True)\n    op.create_table('t', sa.Column('id', sa.Integer(), nullable=False))\n",
    }
    assert not check_migrations.offences(additive)


def test_a_downgrade_that_drops_its_own_additions_passes_unmarked():
    undo = {"a.py": "def upgrade():\n    op.add_column('jobs', sa.Column('x', sa.Text()))\n\n\ndef downgrade():\n    op.drop_column('jobs', 'x')\n"}
    assert not check_migrations.offences(undo)
    drops = {"b.py": "def upgrade():\n    op.drop_column('jobs', 'x')\n\n\ndef downgrade():\n    op.add_column('jobs', sa.Column('x', sa.Text()))\n"}
    assert len(check_migrations.offences(drops)) == 1


def test_migrations_run_with_a_lock_and_a_statement_timeout():
    env = (pathlib.Path(__file__).resolve().parents[1] / "alembic" / "env.py").read_text(encoding="utf-8")
    assert "SET lock_timeout" in env and "SET statement_timeout" in env


weekly_metrics = _load("weekly_metrics")


def test_weekly_metrics_counts_deploys_failures_and_recovery():
    from datetime import datetime, timezone

    now = datetime(2026, 12, 15, tzinfo=timezone.utc)
    runs = [
        {"conclusion": "success", "createdAt": "2026-12-14T10:00:00Z", "updatedAt": "2026-12-14T10:10:00Z"},
        {"conclusion": "failure", "createdAt": "2026-12-14T11:00:00Z", "updatedAt": "2026-12-14T11:05:00Z"},
        {"conclusion": "success", "createdAt": "2026-12-14T11:10:00Z", "updatedAt": "2026-12-14T11:35:00Z"},
        {"conclusion": "success", "createdAt": "2026-11-01T10:00:00Z", "updatedAt": "2026-11-01T10:10:00Z"},
        {"conclusion": "cancelled", "createdAt": "2026-12-14T12:00:00Z", "updatedAt": "2026-12-14T12:01:00Z"},
    ]
    text = weekly_metrics.summarise(runs, 7, now)
    assert "| Deployments | 2 |" in text and "33%" in text
    assert "| Time to recover (median) | 30 min |" in text
    assert "none yet" in weekly_metrics.summarise([], 7, now)


def _run_gate(tmp_path, environment_json: str, branches: str, enforcement: str = "everyone"):
    import os
    import shutil
    import subprocess

    bash = shutil.which("bash")
    assert bash, "bash is required to test the release scripts"
    stub = tmp_path / "gh"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        'case "$2" in\n'
        '  *deployment-branch-policies) printf "%s" "$BRANCHES";;\n'
        '  */branches/main) printf "%s" "$ENFORCEMENT";;\n'
        '  *) printf "%s" "$ENVIRONMENT";;\n'
        "esac\n",
        encoding="utf-8",
        newline="\n",
    )
    stub.chmod(0o755)
    gate = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "verify-approval-gate.sh"
    return subprocess.run(
        [bash, str(gate)],
        env={**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "GITHUB_REPOSITORY": "o/r",
             "ENVIRONMENT": environment_json, "BRANCHES": branches, "ENFORCEMENT": enforcement},
        capture_output=True, text=True, check=False,
    )


def test_the_gate_accepts_no_reviewer_when_only_main_may_deploy(tmp_path):
    done = _run_gate(tmp_path, '{"protection_rules":[{"type":"branch_policy"}]}', "main")
    assert done.returncode == 0 and "deploys continuously" in done.stdout, (done.stdout, done.stderr)


def test_the_gate_refuses_an_administrator_bypass_of_the_environment(tmp_path):
    done = _run_gate(tmp_path, '{"can_admins_bypass":true,"protection_rules":[{"type":"branch_policy"}]}', "main")
    assert done.returncode == 1 and "W-32" in done.stderr


def test_the_gate_refuses_checks_that_administrators_can_skip(tmp_path):
    done = _run_gate(tmp_path, '{"can_admins_bypass":false,"protection_rules":[{"type":"branch_policy"}]}', "main", "non_admins")
    assert done.returncode == 1 and "not everyone" in done.stderr


def test_the_gate_refuses_no_reviewer_when_another_branch_may_deploy(tmp_path):
    done = _run_gate(tmp_path, '{"protection_rules":[{"type":"branch_policy"}]}', "main,dev")
    assert done.returncode == 1 and "not restricted to the" in done.stderr


def test_the_gate_still_accepts_a_required_reviewer(tmp_path):
    done = _run_gate(tmp_path, '{"protection_rules":[{"type":"required_reviewers","prevent_self_review":true}]}', "")
    assert done.returncode == 0 and "has a required reviewer" in done.stdout
