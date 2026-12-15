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


def test_rollback_moves_every_function_a_release_moves():
    released = re.search(r"for key in ([a-z -]+); do", _text("release.yml").split("Move live to the new versions", 1)[1])
    assert released, "release.yml no longer loops over the functions it moves"
    keys = released.group(1).split()
    rollback = _text("rollback.yml")
    for key in keys:
        assert f'move {key} "$' in rollback, f"rollback.yml does not move {key}"
        assert f"{key.replace('-', '_')}_version:" in rollback, f"rollback.yml has no input for {key}"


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
    assert steps.index("Keep the newest 10 release snapshots") > steps.index("Tag the release")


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
