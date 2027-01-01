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


def test_a_rollback_to_a_record_that_names_the_deleted_relay_moves_the_rest(tmp_path):
    fake, said = FakeAws(), []
    target = {**{k: "4" for k in FUNCTIONS}, "voice-relay": "4"}
    assert move_live.move(FUNCTIONS, target, str(tmp_path / "s.json"), fake, log=said.append) == 0
    assert set(fake.live.values()) == {"4"} and "voice-relay no longer exists" in said[0]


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


# ── The access checks (SECURITY_HARDENING_2026-12-25) ────────────────────────

import json  # noqa: E402

ACCOUNT, OTHER = "646145579297", "999988887777"
DISTRIBUTION = f"arn:aws:cloudfront::{ACCOUNT}:distribution/E1ABCDEF"
RULE = f"arn:aws:events:ap-south-1:{ACCOUNT}:rule/vivekium-upload-arrived"


def _doc(*statements: dict) -> str:
    return json.dumps({"Version": "2012-10-17", "Statement": list(statements)})


def _allow(principal, action: str = "sts:AssumeRole") -> dict:
    return {"Effect": "Allow", "Action": action, "Resource": "*", "Principal": principal}


def _from_account(statement: dict) -> dict:
    return dict(statement, Condition={"StringEquals": {"AWS:SourceAccount": ACCOUNT}})


TLS_ONLY = {"Effect": "Deny", "Action": "s3:*", "Resource": "*", "Principal": "*",
            "Condition": {"Bool": {"aws:SecureTransport": "false"}}}

#: Every trust, resource policy and invoke permission in infra/modules today,
#: rendered as aws_iam_policy_document renders them.
CURRENT = {
    "module.functions.aws_iam_role.this[\"api\"]": ("aws_iam_role", "assume_role_policy",
                                                   _doc(_allow({"Service": "lambda.amazonaws.com"}))),
    "module.edge.aws_iam_role.edge": ("aws_iam_role", "assume_role_policy", _doc(_allow(
        {"Service": ["edgelambda.amazonaws.com", "lambda.amazonaws.com"]}))),
    "module.nat.aws_iam_role.this": ("aws_iam_role", "assume_role_policy",
                                    _doc(_allow({"Service": "ec2.amazonaws.com"}))),
    "module.schedules.aws_iam_role.scheduler": ("aws_iam_role", "assume_role_policy", _doc(dict(
        _allow({"Service": "scheduler.amazonaws.com"}),
        Condition={"StringEquals": {"aws:SourceAccount": ACCOUNT}}))),
    "module.webhooks.aws_iam_role.this": ("aws_iam_role", "assume_role_policy",
                                         _doc(_allow({"Service": "lambda.amazonaws.com"}))),
    "module.mail.aws_kms_key.events": ("aws_kms_key", "policy", _doc(
        _allow({"AWS": f"arn:aws:iam::{ACCOUNT}:root"}, "kms:*"),
        _from_account(_allow({"Service": "ses.amazonaws.com"}, "kms:Decrypt")))),
    "module.mail.aws_sns_topic_policy.events": ("aws_sns_topic_policy", "policy",
                                               _doc(_from_account(_allow({"Service": "ses.amazonaws.com"}, "sns:Publish")))),
    "module.storage.aws_s3_bucket_policy.this[\"uploads\"]": ("aws_s3_bucket_policy", "policy", _doc(TLS_ONLY)),
    "module.edge.aws_s3_bucket_policy.web_assets": ("aws_s3_bucket_policy", "policy", _doc(
        TLS_ONLY, dict(_allow({"Service": "cloudfront.amazonaws.com"}, "s3:GetObject"),
                       Condition={"StringEquals": {"AWS:SourceArn": DISTRIBUTION}}))),
    "module.storage.aws_sqs_queue_policy.upload_events": ("aws_sqs_queue_policy", "policy",
                                                         _doc(dict(_allow({"Service": "events.amazonaws.com"}, "sqs:SendMessage"),
                                                                   Condition={"ArnEquals": {"aws:SourceArn": RULE}}))),
    "module.storage.aws_s3_bucket_ownership_controls.this[\"uploads\"]": (
        "aws_s3_bucket_ownership_controls", "rule", [{"object_ownership": "BucketOwnerEnforced"}]),
    "module.edge.aws_lambda_permission.invoke[\"api\"]": ("aws_lambda_permission", "source_arn", DISTRIBUTION),
    "module.edge.aws_lambda_permission.invoke_url[\"api\"]": ("aws_lambda_permission", "source_arn", DISTRIBUTION),
}


def _access_plan(changes: dict, *, account: str | None = ACCOUNT, unknown: set[str] = frozenset(),
                 configuration: dict | None = None) -> dict:
    resources = [{"address": "module.functions.aws_cloudfront_distribution.this", "mode": "managed",
                  "type": "aws_cloudfront_distribution", "values": {"arn": DISTRIBUTION}}]
    if account:
        resources.append({"address": "module.functions.data.aws_caller_identity.current", "mode": "data",
                          "type": "aws_caller_identity", "values": {"account_id": account}})
    plan = {
        "prior_state": {"values": {"root_module": {"child_modules": [{"resources": resources}]}}},
        "resource_changes": [
            {"address": address, "type": type_, "change": {
                "actions": ["create"],
                "after": {} if address in unknown else {attribute: value},
                "after_unknown": {attribute: True} if address in unknown else {},
            }}
            for address, (type_, attribute, value) in changes.items()
        ],
    }
    if configuration is not None:
        plan["configuration"] = configuration
    return plan


def _one(address: str, type_: str, attribute: str, value: str) -> dict:
    return {address: (type_, attribute, value)}


def test_every_access_grant_in_the_modules_today_passes():
    assert guard_plan.access_violations(_access_plan(CURRENT)) == []


@pytest.mark.parametrize(("condition", "refused"), [
    (None, True),
    ({"StringEquals": {"aws:SourceAccount": ACCOUNT}}, False),
    ({"StringEquals": {"aws:SourceAccount": OTHER}}, True),
    ({"StringEqualsIfExists": {"aws:SourceAccount": ACCOUNT}}, True),
    ({"StringLike": {"aws:SourceAccount": "*"}}, True),
    ({"ArnEquals": {"aws:SourceArn": RULE}}, False),
    ({"ArnLike": {"aws:SourceArn": f"arn:aws:events:ap-south-1:{ACCOUNT}:rule/*"}}, False),
    ({"ArnLike": {"aws:SourceArn": "arn:aws:events:ap-south-1:*:rule/*"}}, True),
    ({"ArnLikeIfExists": {"aws:SourceArn": RULE}}, True),
    ({"StringEquals": {"AWS:SourceArn": f"arn:aws:cloudfront::{OTHER}:distribution/EX"}}, True),
])
def test_a_service_in_a_resource_policy_is_bound_to_this_account(condition, refused):
    """A service principal alone lets that service act for any account (the
    confused deputy); the condition ties it to this one."""
    statement = _allow({"Service": "events.amazonaws.com"}, "sqs:SendMessage")
    if condition:
        statement["Condition"] = condition
    plan = _access_plan(_one("module.x.aws_sqs_queue_policy.q", "aws_sqs_queue_policy", "policy", _doc(statement)))
    assert bool(guard_plan.access_violations(plan)) is refused


def test_a_grant_type_not_on_a_reviewed_list_fails_closed():
    for type_ in ("aws_glacier_vault_lock_policy", "aws_api_gateway_rest_api_policy", "aws_ram_resource_share_permission",
                  "aws_s3control_access_point_policy", "aws_lakeformation_grant", "aws_opensearch_domain_acl"):
        plan = _access_plan(_one(f"module.x.{type_}.p", type_, "policy", _doc(_allow({"AWS": f"arn:aws:iam::{ACCOUNT}:root"}))))
        found = guard_plan.access_violations(plan)
        assert found and "not on the reviewed lists" in found[0], type_
    # Any value that names a Principal, whatever the type is called.
    plan = _access_plan(_one("module.x.aws_opensearch_domain.d", "aws_opensearch_domain", "access_policies",
                             _doc(_allow({"AWS": "*"}, "es:*"))))
    assert guard_plan.access_violations(plan)
    for type_ in sorted(guard_plan.REFUSED):
        assert guard_plan.access_violations(_access_plan(_one(f"module.x.{type_}.g", type_, "acl", "private"))), type_
    for type_ in sorted(guard_plan.NOT_GRANTS):
        assert not guard_plan.access_violations(_access_plan(_one(f"module.x.{type_}.n", type_, "name", "x"))), type_
    plain = _access_plan(_one("module.x.aws_lambda_function.f", "aws_lambda_function", "function_name", "vivekium-api"))
    assert not guard_plan.access_violations(plain)


def test_an_eventbridge_permission_names_this_account_only():
    for principal, refused in ((ACCOUNT, False), (OTHER, True), ("*", True)):
        plan = _access_plan(_one("module.x.aws_cloudwatch_event_permission.p", "aws_cloudwatch_event_permission",
                                 "principal", principal))
        assert bool(guard_plan.access_violations(plan)) is refused


def test_every_grant_like_type_in_the_modules_is_reviewed():
    modules = pathlib.Path(__file__).resolve().parents[2] / "infra" / "modules"
    source = "\n".join(p.read_text(encoding="utf-8") for p in sorted(modules.rglob("*.tf")))
    declared = set(__import__("re").findall(r'^resource "(aws_[a-z0-9_]+_(?:policy|permission|acl|grant))"', source, 8))
    reviewed = set(guard_plan.RESOURCE_POLICIES) | set(guard_plan.NOT_GRANTS) | {"aws_lambda_permission"}
    assert declared and declared <= reviewed, declared - reviewed
    assert not declared & set(guard_plan.REFUSED)


def test_every_service_in_a_module_resource_policy_is_bound_to_this_account():
    """The fixture's conditions are the modules' own: each statement naming a
    service in a resource policy document carries aws:SourceAccount or
    aws:SourceArn with an exact operator, so the live plan passes the guard."""
    import re

    modules = pathlib.Path(__file__).resolve().parents[2] / "infra" / "modules"
    documents = {"mail": ["events_key", "events_topic"], "edge": ["web_assets"], "storage": ["upload_events_queue"]}
    for module, names in documents.items():
        source = "\n".join(p.read_text(encoding="utf-8") for p in sorted((modules / module).glob("*.tf")))
        for name in names:
            body = re.search(rf'data "aws_iam_policy_document" "{name}" \{{(.*?)\n\}}', source, re.S).group(1)
            statements = re.findall(r"statement \{(.*?)\n  \}", body, re.S)
            services = [s for s in statements if 'type        = "Service"' in s]
            assert services, name
            for statement in services:
                assert re.search(r'test\s+= "(StringEquals|ArnEquals)"', statement), (name, statement)
                assert re.search(r'variable = "(AWS|aws):Source(Account|Arn)"', statement), (name, statement)


def test_the_fixture_holds_every_grant_the_modules_declare():
    """A new trust, resource policy or permission in infra/modules is added to
    CURRENT, so the test above keeps proving the live plan passes."""
    modules = pathlib.Path(__file__).resolve().parents[2] / "infra" / "modules"
    source = "\n".join(p.read_text(encoding="utf-8") for p in sorted(modules.rglob("*.tf")))
    import re

    attributes = {"aws_iam_role": "assume_role_policy", "aws_lambda_permission": "source_arn", **guard_plan.RESOURCE_POLICIES}
    for type_, attribute in attributes.items():
        blocks = re.findall(rf'resource "{type_}" "[^"]+" \{{(.*?)\n\}}', source, re.S)
        declared = sum(1 for block in blocks if re.search(rf"^  {attribute}\s+=", block, re.M))
        fixture = len({a.split("[")[0] for a, (t, _, _) in CURRENT.items() if t == type_})
        assert declared == fixture, (type_, declared, fixture)


@pytest.mark.parametrize("principal", [
    {"AWS": f"arn:aws:iam::{OTHER}:root"}, {"AWS": f"arn:aws:iam::{ACCOUNT}:root"},
    {"AWS": "*"}, "*", {"Federated": f"arn:aws:iam::{ACCOUNT}:oidc-provider/token.actions.githubusercontent.com"},
    {"Service": ["lambda.amazonaws.com"], "AWS": OTHER},
])
def test_a_role_trust_names_only_aws_services(principal):
    plan = _access_plan(_one("module.x.aws_iam_role.r", "aws_iam_role", "assume_role_policy", _doc(_allow(principal))))
    assert guard_plan.access_violations(plan)


def test_not_principal_and_an_update_are_checked_too():
    plan = _access_plan(_one("module.x.aws_iam_role.r", "aws_iam_role", "assume_role_policy",
                             _doc({"Effect": "Allow", "Action": "sts:AssumeRole", "NotPrincipal": {"AWS": OTHER}})))
    plan["resource_changes"][0]["change"]["actions"] = ["update"]
    assert guard_plan.access_violations(plan)
    plan["resource_changes"][0]["change"]["actions"] = ["delete"]
    assert not guard_plan.access_violations(plan), "a deletion grants nothing"


@pytest.mark.parametrize("type_", sorted(guard_plan.RESOURCE_POLICIES))
def test_a_resource_policy_allows_only_services_and_this_account(type_):
    address = f"module.x.{type_}.p"
    for principal in ({"AWS": f"arn:aws:iam::{OTHER}:root"}, {"AWS": OTHER}, "*", {"AWS": "*"}):
        plan = _access_plan(_one(address, type_, guard_plan.RESOURCE_POLICIES[type_], _doc(_allow(principal, "x:Get"))))
        assert guard_plan.access_violations(plan), (type_, principal)
    attribute = guard_plan.RESOURCE_POLICIES[type_]
    for principal in ({"AWS": f"arn:aws:iam::{ACCOUNT}:root"}, {"AWS": ACCOUNT}):
        assert not guard_plan.access_violations(_access_plan(_one(address, type_, attribute, _doc(_allow(principal, "x:Get")))))
    service = _from_account(_allow({"Service": "sns.amazonaws.com"}, "x:Get"))
    assert not guard_plan.access_violations(_access_plan(_one(address, type_, attribute, _doc(service))))


def test_without_this_account_in_the_plan_an_account_principal_is_refused():
    plan = _access_plan(_one("module.x.aws_kms_key.k", "aws_kms_key", "policy",
                             _doc(_allow({"AWS": f"arn:aws:iam::{ACCOUNT}:root"}, "kms:*"))), account=None)
    found = guard_plan.access_violations(plan)
    assert found and "could not be read from the plan" in found[0]


@pytest.mark.parametrize(("source", "refused"), [
    (DISTRIBUTION, False),
    (f"arn:aws:scheduler:ap-south-1:{ACCOUNT}:schedule/default/nightly", False),
    (f"arn:aws:sqs:ap-south-1:{ACCOUNT}:vivekium-mail", False),
    (f"arn:aws:cloudfront::{OTHER}:distribution/EATTACKER", True),
    (f"arn:aws:cloudfront::{ACCOUNT}:distribution/EOTHER", True),
    (f"arn:aws:sqs:ap-south-1:{OTHER}:q", True),
    (f"arn:aws:events:ap-south-1:{ACCOUNT}:rule/r", True),
    (None, True),
])
def test_a_lambda_permission_comes_only_from_this_distribution_a_schedule_or_a_queue(source, refused):
    plan = _access_plan(_one("module.x.aws_lambda_permission.p", "aws_lambda_permission", "source_arn", source))
    assert bool(guard_plan.access_violations(plan)) is refused


def _configuration(type_: str, attribute: str | None) -> dict:
    expressions = {attribute: {"references": ["x"]}} if attribute else {}
    return {"root_module": {"module_calls": {"x": {"module": {"resources": [
        {"address": f"{type_}.p", "expressions": expressions}]}}}}}


def test_an_unknown_value_is_refused_unless_the_provider_computes_it():
    address = 'module.x.aws_sqs_queue.p["mail"]'
    changes = _one(address, "aws_sqs_queue", "policy", "")
    configured = _access_plan(changes, unknown={address}, configuration=_configuration("aws_sqs_queue", "policy"))
    assert guard_plan.access_violations(configured)
    computed = _access_plan(changes, unknown={address}, configuration=_configuration("aws_sqs_queue", None))
    assert not guard_plan.access_violations(computed)
    assert guard_plan.access_violations(_access_plan(changes, unknown={address})), "no configuration counts as set"
    permission = "module.x.aws_lambda_permission.p"
    plan = _access_plan(_one(permission, "aws_lambda_permission", "source_arn", ""), unknown={permission},
                        configuration=_configuration("aws_lambda_permission", "source_arn"))
    assert guard_plan.access_violations(plan)


def test_main_fails_the_release_on_an_access_violation(tmp_path, monkeypatch, capsys):
    import io

    bad = _access_plan(_one("module.x.aws_iam_role.r", "aws_iam_role", "assume_role_policy",
                            _doc(_allow({"AWS": f"arn:aws:iam::{OTHER}:root"}))))
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(bad)))
    assert guard_plan.main(["guard_plan.py", str(tmp_path / "none.txt")]) == 1
    assert "administrator profile" in capsys.readouterr().out
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(_access_plan(CURRENT))))
    assert guard_plan.main(["guard_plan.py", str(tmp_path / "none.txt")]) == 0


def _with_config(plan: dict, type_: str, expressions: dict) -> dict:
    """The plan's configuration for one resource `module.x.<type_>.p`."""
    plan["configuration"] = {"root_module": {"module_calls": {"x": {"module": {"resources": [
        {"address": f"{type_}.p", "expressions": expressions}]}}}}}
    return plan


def _change(type_: str, after: dict, unknown: dict | None = None, actions=("update",)) -> dict:
    return {"prior_state": {"values": {"root_module": {"resources": [
        {"mode": "data", "type": "aws_caller_identity", "values": {"account_id": ACCOUNT}}]}}},
        "resource_changes": [{"address": f"module.x.{type_}.p", "type": type_, "mode": "managed", "change": {
            "actions": list(actions), "after": after, "after_unknown": unknown or {}}}]}


def test_an_unlisted_type_with_a_configured_policy_unknown_at_plan_time_is_refused():
    for name in guard_plan.POLICY_ATTRIBUTES:
        unknown = {name: True} if name != "grant" else {name: [{"permissions": True}]}
        plan = _with_config(_change("aws_glue_catalog_database", {}, unknown, ("create",)),
                            "aws_glue_catalog_database", {name: {"references": ["x"]}})
        found = guard_plan.access_violations(plan)
        assert found and "unknown at plan time" in found[0], name
        computed = _with_config(_change("aws_glue_catalog_database", {}, unknown, ("create",)),
                                "aws_glue_catalog_database", {"name": {"constant_value": "x"}})
        assert not guard_plan.access_violations(computed), name


@pytest.mark.parametrize("type_", ["aws_s3_access_point", "aws_kms_replica_key", "aws_kms_external_key",
                                   "aws_api_gateway_rest_api", "aws_s3_bucket"])
def test_inline_resource_policies_are_checked(type_):
    bad = _with_config(_change(type_, {"policy": _doc(_allow({"AWS": f"arn:aws:iam::{OTHER}:root"}, "x:*"))}),
                       type_, {"policy": {"references": ["x"]}})
    assert guard_plan.access_violations(bad)
    hidden = _with_config(_change(type_, {}, {"policy": True}), type_, {"policy": {"references": ["x"]}})
    assert guard_plan.access_violations(hidden)


def test_an_existing_bucket_update_passes_with_its_owner_grant_and_policy_in_state():
    """The provider reads a BucketOwnerEnforced bucket's owner grant and its
    TLS-only policy into state; neither is configured on aws_s3_bucket."""
    after = {"bucket": "vivekium-uploads-x", "acl": None, "policy": _doc(TLS_ONLY),
             "grant": [{"id": "owner", "type": "CanonicalUser", "permissions": ["FULL_CONTROL"], "uri": ""}]}
    plan = _with_config(_change("aws_s3_bucket", after), "aws_s3_bucket",
                        {"bucket": {"references": ["x"]}, "force_destroy": {"constant_value": False}})
    plan["resource_changes"][0]["change"]["before"] = dict(after)
    assert guard_plan.access_violations(plan) == []


@pytest.mark.parametrize(("type_", "name", "value", "refused"), [
    ("aws_s3_bucket", "acl", "private", False),
    ("aws_s3_bucket", "acl", "public-read", True),
    ("aws_s3_object", "acl", "private", False),
    ("aws_s3_object", "acl", "public-read", True),
    ("aws_s3_object", "acl", "bucket-owner-full-control", True),
    ("aws_s3_bucket_object", "acl", "authenticated-read", True),
])
def test_a_configured_acl_other_than_private_is_refused(type_, name, value, refused):
    plan = _with_config(_change(type_, {name: value}, actions=("create",)), type_, {name: {"constant_value": value}})
    assert bool(guard_plan.access_violations(plan)) is refused
    hidden = _with_config(_change(type_, {}, {name: True}, ("create",)), type_, {name: {"references": ["x"]}})
    assert guard_plan.access_violations(hidden), "configured but unknown"


@pytest.mark.parametrize(("ownership", "refused"), [
    ("BucketOwnerEnforced", False), ("BucketOwnerPreferred", True), ("ObjectWriter", True)])
def test_bucket_ownership_must_keep_acls_off(ownership, refused):
    plan = _change("aws_s3_bucket_ownership_controls", {"rule": [{"object_ownership": ownership}]})
    assert bool(guard_plan.access_violations(plan)) is refused
    unknown = _change("aws_s3_bucket_ownership_controls", {"rule": [{}]}, {"rule": [{"object_ownership": True}]})
    assert guard_plan.access_violations(unknown)


OWNER_GRANT = {"id": "owner-canonical-id", "type": "CanonicalUser", "permissions": ["FULL_CONTROL"], "uri": ""}


def _bucket(grant, *, before_grant=(OWNER_GRANT,), unknown=None, actions=("update",)) -> dict:
    plan = _change("aws_s3_bucket", {"bucket": "b", "grant": grant}, unknown, actions)
    plan["resource_changes"][0]["change"]["before"] = (
        None if before_grant is None else {"bucket": "b", "grant": list(before_grant)})
    # No `grant` in the configuration: the grant is read from the plan itself.
    return _with_config(plan, "aws_s3_bucket", {"bucket": {"constant_value": "b"}})


@pytest.mark.parametrize(("grant", "refused"), [
    ([OWNER_GRANT], False),
    ([], False),
    ([OWNER_GRANT, {"type": "Group", "uri": "http://acs.amazonaws.com/groups/global/AllUsers",
                    "permissions": ["READ"], "id": ""}], True),
    ([{"type": "Group", "uri": "http://acs.amazonaws.com/groups/global/AuthenticatedUsers",
       "permissions": ["READ"], "id": ""}], True),
    ([dict(OWNER_GRANT, id="someone-else")], True),
    ([dict(OWNER_GRANT, permissions=["READ"])], True),
])
def test_a_bucket_keeps_only_its_owner_grant_whatever_the_configuration_says(grant, refused):
    assert bool(guard_plan.access_violations(_bucket(grant))) is refused


def test_an_unknown_bucket_grant_is_refused_except_on_a_new_bucket():
    assert guard_plan.access_violations(_bucket(None, unknown={"grant": True}))
    assert not guard_plan.access_violations(_bucket(None, before_grant=None, unknown={"grant": True}, actions=("create",)))
    new_public = _bucket([{"type": "Group", "uri": "http://acs.amazonaws.com/groups/global/AllUsers",
                           "permissions": ["READ"], "id": ""}], before_grant=None, actions=("create",))
    assert guard_plan.access_violations(new_public)


def test_a_policy_in_a_rest_api_body_is_refused():
    body = json.dumps({"openapi": "3.0.1", "x-amazon-apigateway-policy": json.loads(_doc(_allow("*", "execute-api:Invoke")))})
    plan = _change("aws_api_gateway_rest_api", {"name": "x", "body": body}, actions=("create",))
    assert guard_plan.access_violations(plan)
    hidden = _with_config(_change("aws_api_gateway_rest_api", {"name": "x"}, {"body": True}, ("create",)),
                          "aws_api_gateway_rest_api", {"body": {"references": ["x"]}})
    assert guard_plan.access_violations(hidden)
    assert "aws_api_gateway_rest_api" not in guard_plan.RESOURCE_POLICIES
