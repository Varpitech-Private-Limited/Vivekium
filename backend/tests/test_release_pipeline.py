"""The release, rollback and weekly workflows must agree with each other.

A release moves five functions; a rollback that moves fewer lets the api and the
workers run different code (DevOps upgrade R2). The snapshot pruner deletes data
that cannot come back, so its rule is exercised against a stub `aws`.
"""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import stat
import subprocess

REPO = pathlib.Path(__file__).resolve().parents[2]
WORKFLOWS = REPO / ".github" / "workflows"
PRUNE = REPO / "scripts" / "release" / "prune-snapshots.sh"


def _text(name: str) -> str:
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def test_release_and_rollback_move_the_functions_through_the_one_script():
    release, rollback = _text("release.yml"), _text("rollback.yml")
    assert "scripts/release/move_live.py move" in release and "scripts/release/move_live.py move" in rollback
    assert "aws lambda update-alias" not in release + rollback, "only move_live.py may move an alias"
    assert "scripts/release/move_live.py restore" in release, "a failed release must put all five back"


def test_rollback_is_by_release_name_and_reads_every_version_from_the_record():
    rollback = _text("rollback.yml")
    assert "release:" in rollback and "api_version" not in rollback
    assert 'record["versions"]' in rollback


def test_the_release_publishes_a_record_with_every_function_version_and_no_secret():
    release = _text("release.yml")
    record = release.split("- name: Publish the release record", 1)[1].split("- name:", 1)[0]
    record = "\n".join(line for line in record.splitlines() if not line.strip().startswith("#"))
    for field in ("commit", "python_digest", "node_digest", "versions", "migration_head"):
        assert f'"{field}"' in record
    assert not re.search(r"arn:aws|account", record, re.I)


def test_the_weekly_rescan_scans_both_images_by_digest_and_fails_when_one_is_missing():
    weekly = _text("scheduled.yml")
    rescan = weekly.split("  image-rescan:", 1)[1].split("\n  alarms-and-limits:", 1)[0]
    assert "image: [python, node]" in rescan
    assert "${IMAGE_NAME}-sha-" in rescan, "the tag must carry the image prefix the release uses"
    assert "crane digest" in rescan and "is not in the registry" in rescan
    assert "image-ref: ${{ steps.newest.outputs.image }}" in rescan


def test_the_weekly_job_fails_on_a_pending_subscription_and_on_seventy_snapshots():
    weekly = _text("scheduled.yml")
    assert "PendingConfirmation" in weekly
    assert '-gt 70' in weekly


def test_the_release_prunes_snapshots_after_the_tag():
    release = _text("release.yml")
    steps = re.findall(r"^      - name: (.+)$", release, re.M)
    assert steps.index("Keep the newest 10 release snapshots") > steps.index("Publish the release record")


def _run_prune(tmp_path: pathlib.Path, names: list[str], **env: str) -> tuple[str, list[str], str]:
    bash = shutil.which("bash")
    assert bash, "bash is required to test the release scripts"
    log = tmp_path / "calls.log"
    stub = tmp_path / "aws"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        'echo "$*" >> "$CALLS"\n'
        'if [ "$2" = describe-db-cluster-snapshots ]; then printf "%s\\t" $NAMES | sed "s/\\t$//"; echo; fi\n',
        encoding="utf-8",
        newline="\n",
    )
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    run = subprocess.run(
        [bash, str(PRUNE)],
        env={**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "CALLS": str(log), "NAMES": " ".join(names), **env},
        capture_output=True, text=True, check=False,
    )
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return run.stdout, calls, run.stderr


def test_prune_deletes_only_the_oldest_release_snapshots(tmp_path):
    names = [f"release-{i:02d}" for i in range(1, 15)] + ["manual-before-upgrade"]
    out, calls, err = _run_prune(tmp_path, names)
    deleted = [c.rsplit(" ", 1)[1] for c in calls if "delete-db-cluster-snapshot" in c]
    assert deleted == ["release-01", "release-02", "release-03", "release-04"], (out, err)
    query = next(c for c in calls if "describe-db-cluster-snapshots" in c)
    assert "--snapshot-type manual" in query and "starts_with(DBClusterSnapshotIdentifier, 'release-')" in query


def test_prune_at_or_under_the_limit_deletes_nothing(tmp_path):
    _, calls, _ = _run_prune(tmp_path, [f"release-{i:02d}" for i in range(1, 11)])
    assert not [c for c in calls if "delete-db-cluster-snapshot" in c]


def test_prune_dry_run_deletes_nothing_and_says_so(tmp_path):
    out, calls, _ = _run_prune(tmp_path, [f"release-{i:02d}" for i in range(1, 13)], DRY_RUN="1")
    assert not [c for c in calls if "delete-db-cluster-snapshot" in c]
    assert "would delete release-01" in out and "would delete release-02" in out


def test_prune_refuses_a_keep_below_three(tmp_path):
    out, calls, err = _run_prune(tmp_path, ["release-01"], KEEP="1")
    assert not calls and "at least 3" in err


def test_release_only_applies_after_the_tree_is_proved_tested_and_attested():
    import yaml

    jobs = yaml.safe_load(_text("release.yml"))["jobs"]
    assert {"tested", "ci"} <= set(jobs) and {"tested", "ci"} <= set(jobs["apply"]["needs"])
    assert "found == 'true'" in jobs["apply"]["if"] and "needs.ci.result == 'success'" in jobs["apply"]["if"]
    names = [s.get("name") for s in jobs["apply"]["steps"]]
    assert names.index("Verify both attestations") < names.index("Copy both images to ECR by digest")
    verify = next(s for s in jobs["apply"]["steps"] if s.get("name") == "Verify both attestations")
    assert "--signer-workflow" in verify["run"] and "--repo" in verify["run"]
    assert jobs["tested"]["permissions"] == {"contents": "read", "actions": "read"}
    assert "head_repository_id" in _text("release.yml"), "a record from a fork must not count"


def test_documentation_only_merges_do_not_release_but_files_inside_images_do():
    import yaml

    workflow = yaml.safe_load(_text("release.yml"))
    ignored = (workflow.get(True) or workflow["on"])["push"]["paths-ignore"]
    assert ignored == ["docs/**", "*.md"]


def test_the_plan_is_guarded_in_the_release_and_in_the_pull_request_plan():
    for name in ("release.yml", "plan.yml"):
        assert "scripts/release/guard_plan.py" in _text(name), name


def test_a_tested_record_is_distrusted_when_the_pull_request_changed_the_workflow_that_wrote_it():
    tested = _text("release.yml").split("  tested:", 1)[1].split("\n  ci:", 1)[0]
    assert "git diff --quiet" in tested and ".github/workflows/ci.yml .github/actions" in tested
    assert '"$head_sha" "$BEFORE"' in tested and "github.event.before" in tested, "compare with main before the push"
    assert "^0+$" in tested, "an all-zero before must fail closed"
    assert "fetch-depth: 0" in tested


def test_the_owner_is_told_the_result_of_every_release_through_the_alerts_topic():
    release = _text("release.yml")
    step = release.split("- name: Tell the owner", 1)[1]
    assert "if: always()" in step and "vivekium-alerts" in step and "sns publish" in step


def test_terraform_has_one_version_in_one_file():
    root = WORKFLOWS.parent
    assert (root / "terraform-version").read_text(encoding="utf-8").strip() == "1.16.2"
    for path in WORKFLOWS.glob("*.yml"):
        text = path.read_text(encoding="utf-8")
        assert "hashicorp/setup-terraform" not in text and "terraform_version" not in text, path.name
    action = (root / "actions" / "setup-terraform" / "action.yml").read_text(encoding="utf-8")
    assert "hashicorp/setup-terraform@" in action and ".github/terraform-version" in action


def test_pr_titles_are_checked_against_conventional_commits():
    import yaml

    workflow = yaml.safe_load(_text("pr-title.yml"))
    triggers = workflow.get(True) or workflow["on"]
    assert "pull_request" in triggers and "pull_request_target" not in triggers
    assert "github.event.pull_request.title" in _text("pr-title.yml")
