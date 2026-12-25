#!/usr/bin/env python3
"""Fail a Terraform plan that would delete or replace something that cannot come
back, or hand access to anyone outside this account.

    terraform show -json tfplan | guard_plan.py [OVERRIDES]

OVERRIDES (default infra/destroy-overrides.txt) lists one exact resource address
per line, reviewed in the same pull request as the change that needs it. A
module path or a wildcard is not an address and never matches.

The access checks have no override: the release role cannot be trusted to
widen who may act in the account (SECURITY_HARDENING_2026-12-25), so such a
change is applied from the administrator profile.
  * A role's trust names AWS service principals only.
  * A resource policy (key, queue, topic, bucket, secret, table, repository)
    allows only service principals or this account.
  * A Lambda permission's source is this distribution, a schedule or a queue
    of this account.
This account is read from the plan's own `aws_caller_identity` data source.
A value unknown at plan time cannot be checked, so it is refused.
"""
from __future__ import annotations

import json
import pathlib
import re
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


#: Resource types whose policy says who may act on them, and its attribute.
RESOURCE_POLICIES = {
    "aws_dynamodb_resource_policy": "policy",
    "aws_ecr_repository_policy": "policy",
    "aws_kms_key": "policy",
    "aws_s3_bucket_policy": "policy",
    "aws_secretsmanager_secret_policy": "policy",
    "aws_sns_topic": "policy",
    "aws_sns_topic_policy": "policy",
    "aws_sqs_queue": "policy",
    "aws_sqs_queue_policy": "policy",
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


def _resources(module: dict):
    yield from module.get("resources", [])
    for child in module.get("child_modules", []):
        yield from _resources(child)


def _known(plan: dict, type_: str, attribute: str) -> set[str]:
    """Every known value of one attribute of one resource type, before and after."""
    values = set()
    for section in ("prior_state", "planned_values"):
        for resource in _resources(plan.get(section, {}).get("values", {}).get("root_module", {})):
            value = resource.get("values", {}).get(attribute) if resource.get("type") == type_ else None
            if isinstance(value, str) and value:
                values.add(value)
    return values


def _configured(plan: dict, address: str, attribute: str) -> bool:
    """Whether the configuration sets this attribute of this resource. An
    attribute left out is computed by the provider (a queue's or a topic's
    default policy), so its unknown value hides nothing. Without the
    configuration in the plan, it counts as set."""
    module = plan.get("configuration", {}).get("root_module")
    if module is None:
        return True
    parts = re.sub(r"\[[^\]]*\]", "", address).split(".")
    while parts[:1] == ["module"] and len(parts) > 2:
        module = module.get("module_calls", {}).get(parts[1], {}).get("module", {})
        parts = parts[2:]
    resource = ".".join(parts)
    for item in module.get("resources", []):
        if item.get("address") == resource:
            return attribute in item.get("expressions", {})
    return True


def _as_list(value) -> list:
    return value if isinstance(value, list) else [value]


def _outside_principals(document: str, account: str | None, *, services_only: bool) -> list[str]:
    """The principals of Allow statements that are neither an AWS service nor,
    unless `services_only`, this account."""
    policy = json.loads(document)
    found = []
    for statement in _as_list(policy.get("Statement", [])):
        if statement.get("Effect", "Allow") != "Allow":
            continue
        if "NotPrincipal" in statement:
            found.append("NotPrincipal")
            continue
        principal = statement.get("Principal")
        if principal is None:
            continue
        if not isinstance(principal, dict):
            found.append(str(principal))
            continue
        for kind, names in principal.items():
            for name in _as_list(names):
                if kind == "Service" and isinstance(name, str) and name.endswith(".amazonaws.com"):
                    continue
                if (kind == "AWS" and not services_only and account
                        and (name == account or re.fullmatch(rf"arn:aws[a-z-]*:iam::{account}:\S+", str(name)))):
                    continue
                found.append(f"{kind} {name}")
    return found


def access_violations(plan: dict) -> list[str]:
    accounts = _known(plan, "aws_caller_identity", "account_id")
    account = next(iter(accounts)) if len(accounts) == 1 else None
    distributions = _known(plan, "aws_cloudfront_distribution", "arn")
    found = []
    for change in plan.get("resource_changes", []):
        body = change.get("change", {})
        if not {"create", "update"} & set(body.get("actions", [])):
            continue
        type_, address = change.get("type"), change["address"]
        after, unknown = body.get("after") or {}, body.get("after_unknown") or {}
        if type_ == "aws_lambda_permission":
            if unknown.get("source_arn") and _configured(plan, address, "source_arn"):
                found.append(f"add {address} whose source is unknown at plan time")
                continue
            source = after.get("source_arn") or ""
            queue_or_schedule = account and re.fullmatch(
                rf"arn:aws[a-z-]*:(sqs:[a-z0-9-]+:{account}:\S+|scheduler:[a-z0-9-]+:{account}:schedule/\S+)", source)
            if source not in distributions and not queue_or_schedule:
                found.append(f"add {address} with source {source or 'none'} (not this distribution, a schedule or a queue of this account)")
            continue
        trust = type_ == "aws_iam_role"
        attribute = "assume_role_policy" if trust else RESOURCE_POLICIES.get(type_)
        if attribute is None:
            continue
        if unknown.get(attribute):
            if _configured(plan, address, attribute):
                found.append(f"set {address} {attribute}, unknown at plan time")
            continue
        document = after.get(attribute)
        if not document:
            continue
        outside = _outside_principals(document, account, services_only=trust)
        if outside and not trust and account is None:
            outside.append(f"(this account could not be read from the plan: {sorted(accounts) or 'none'})")
        if outside:
            what = "trust" if trust else "allow"
            found.append(f"let {address} {what} {', '.join(outside)}")
    return found


def main(argv: list[str]) -> int:
    path = pathlib.Path(argv[1] if len(argv) > 1 else "infra/destroy-overrides.txt")
    plan = json.load(sys.stdin)
    found = violations(plan, overrides(path))
    access = access_violations(plan)
    for line in access:
        print(f"::error::the plan would {line}; apply it from the administrator profile if intended")
    for line in found:
        print(f"::error::the plan would {line}")
    if found:
        print(f"::error::Name the exact address in {path} in a reviewed change if this is intended.")
    else:
        print("no protected resource is deleted or replaced")
    if not access:
        print("no trust, resource policy or invoke permission reaches outside this account")
    return 1 if found or access else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
