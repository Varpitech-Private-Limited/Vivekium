#!/usr/bin/env python3
"""Fail a Terraform plan that would delete or replace something that cannot come back.

    terraform show -json tfplan | guard_plan.py [OVERRIDES]

OVERRIDES (default infra/destroy-overrides.txt) lists one exact resource address
per line, reviewed in the same pull request as the change that needs it. A
module path or a wildcard is not an address and never matches.
"""
from __future__ import annotations

import json
import pathlib
import sys

PROTECTED = {
    "aws_rds_cluster": "the database cluster",
    "aws_rds_cluster_instance": "a database instance",
    "aws_route53_zone": "the DNS zone",
    "aws_route53_record": "a DNS record (mail and site records)",
    "aws_sesv2_email_identity": "the mail identity",
    "aws_s3_bucket": "a bucket",
    "aws_dynamodb_table": "the state table",
    "aws_sqs_queue": "a queue",
    "aws_cloudfront_distribution": "the distribution",
}


def overrides(path: pathlib.Path) -> set[str]:
    if not path.exists():
        return set()
    lines = (line.split("#", 1)[0].strip() for line in path.read_text(encoding="utf-8").splitlines())
    return {line for line in lines if line}


def violations(plan: dict, allowed: set[str]) -> list[str]:
    found = []
    for change in plan.get("resource_changes", []):
        actions = change.get("change", {}).get("actions", [])
        if "delete" in actions and change.get("type") in PROTECTED and change["address"] not in allowed:
            verb = "replace" if "create" in actions else "delete"
            found.append(f"{verb} {change['address']} ({PROTECTED[change['type']]})")
    return found


def main(argv: list[str]) -> int:
    path = pathlib.Path(argv[1] if len(argv) > 1 else "infra/destroy-overrides.txt")
    found = violations(json.load(sys.stdin), overrides(path))
    for line in found:
        print(f"::error::the plan would {line}")
    if found:
        print(f"::error::Name the exact address in {path} in a reviewed change if this is intended.")
    else:
        print("no protected resource is deleted or replaced")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
