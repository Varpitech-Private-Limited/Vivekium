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
  * A resource policy (key, queue, topic, bucket, secret, table, repository,
    identity, bus, vault, log destination) allows only this account, or an
    AWS service bound to this account by aws:SourceAccount or aws:SourceArn.
  * A Lambda permission's source is this distribution, a schedule or a queue
    of this account; an EventBridge permission names this account.
  * FAIL CLOSED: any other resource type that looks like a grant (its name ends
    in _policy, _permission, _acl or _grant, or a value names a Principal) is
    refused until it is added to a reviewed list below.
This account is read from the plan's own `aws_caller_identity` data source.
A configured value unknown at plan time cannot be checked, so it is refused.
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


#: Resource policies: the type and the attribute that holds the document.
#: (aws_iam_role, aws_lambda_permission and aws_cloudwatch_event_permission
#: are checked one by one in _grant_violation.)
RESOURCE_POLICIES = {
    "aws_backup_vault_policy": "policy",
    "aws_cloudwatch_event_bus_policy": "policy",
    "aws_cloudwatch_log_destination_policy": "access_policy",
    "aws_cloudwatch_log_resource_policy": "policy_document",
    "aws_dynamodb_resource_policy": "policy",
    "aws_ecr_registry_policy": "policy",
    "aws_ecr_repository_policy": "policy",
    "aws_kms_external_key": "policy",
    "aws_kms_key": "policy",
    "aws_kms_replica_key": "policy",
    "aws_s3_access_point": "policy",
    "aws_s3_bucket": "policy",
    "aws_s3_bucket_policy": "policy",
    "aws_secretsmanager_secret_policy": "policy",
    "aws_ses_identity_policy": "policy",
    "aws_sesv2_email_identity_policy": "policy",
    "aws_sns_topic": "policy",
    "aws_sns_topic_policy": "policy",
    "aws_sqs_queue": "policy",
    "aws_sqs_queue_policy": "policy",
    "aws_ssm_resource_policy": "policy",
}

#: Grants a release never makes, whatever they say.
REFUSED = {
    "aws_kms_grant": "a key grant (the release role may not make one)",
    "aws_lambda_layer_version_permission": "a layer shared outside the function",
    "aws_s3_bucket_acl": "an ACL (every bucket is BucketOwnerEnforced)",
    "aws_s3_object_copy": "an object copy with its own ACL",
}

#: Reviewed: these look like grants by name but give no other principal access.
NOT_GRANTS = {
    "aws_cloudfront_cache_policy": "which request values make the cache key",
    "aws_cloudfront_origin_request_policy": "which request values reach the origin",
    "aws_cloudfront_response_headers_policy": "the response headers",
    "aws_iam_role_policy": "an identity policy on our own role, capped by the permissions boundary",
    "aws_wafv2_web_acl": "a firewall rule set on our own distribution; it grants no principal access",
}

#: Attributes that hold a grant on any resource type. One that is configured
#: and unknown at plan time cannot be checked, so it is refused.
POLICY_ATTRIBUTES = (
    "access_control_policy", "access_policies", "access_policy", "acl", "body", "grant",
    "policy", "policy_document", "repository_policy", "resource_policy",
)

#: Object types whose `acl` would grant access (ACLs are off: BucketOwnerEnforced).
OBJECT_ACLS = ("aws_s3_bucket", "aws_s3_bucket_object", "aws_s3_object")

_GRANT_NAME = re.compile(r"_(policy|permission|acl|grant)$")
_PRINCIPAL = re.compile(r'\\?"(Not)?Principal\\?"')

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


def _bound_to(condition: dict, account: str | None) -> bool:
    """Whether a condition ties a service's request to this account: an exact
    aws:SourceAccount, or an aws:SourceArn of this account. No IfExists form:
    a request without the key must not match."""
    if not account:
        return False
    for operator, pairs in (condition or {}).items():
        if operator not in ("StringEquals", "ArnEquals", "ArnLike") or not isinstance(pairs, dict):
            continue
        for key, values in pairs.items():
            values = _as_list(values)
            if not values or not all(isinstance(v, str) for v in values):
                continue
            if key.lower() == "aws:sourceaccount" and operator == "StringEquals" and all(v == account for v in values):
                return True
            if key.lower() == "aws:sourcearn" and all(
                    re.fullmatch(rf"arn:aws[a-z-]*:[a-z0-9-]+:[a-z0-9-]*:{account}:\S+", v) for v in values):
                return True
    return False


def _outside_principals(document: str, account: str | None, *, trust: bool) -> list[str]:
    """The principals of Allow statements outside this account. A trust names
    AWS services only. A resource policy names this account, or a service
    bound to this account by its condition."""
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
        bound = _bound_to(statement.get("Condition"), account)
        for kind, names in principal.items():
            for name in _as_list(names):
                if kind == "Service" and isinstance(name, str) and name.endswith(".amazonaws.com"):
                    if trust or bound:
                        continue
                    found.append(f"Service {name} without aws:SourceAccount or aws:SourceArn of this account")
                    continue
                if (kind == "AWS" and not trust and account
                        and (name == account or re.fullmatch(rf"arn:aws[a-z-]*:iam::{account}:\S+", str(name)))):
                    continue
                found.append(f"{kind} {name}")
    return found


def _has_unknown(value) -> bool:
    if isinstance(value, dict):
        return any(_has_unknown(v) for v in value.values())
    if isinstance(value, list):
        return any(_has_unknown(v) for v in value)
    return value is True


def _owner_grant(grant) -> bool:
    return (isinstance(grant, dict) and grant.get("type") == "CanonicalUser"
            and grant.get("permissions") == ["FULL_CONTROL"] and not grant.get("uri"))


def _bucket_grant_violation(plan: dict, address: str, body: dict) -> str | None:
    """A bucket keeps only the owner's own FULL_CONTROL grant, the one the
    provider reads into state under BucketOwnerEnforced. Any Group grantee,
    any other canonical id, or an unknown grant on an existing bucket is
    refused. A new bucket's grant is computed unless configured."""
    before = (body.get("before") or {}).get("grant") or []
    if _has_unknown((body.get("after_unknown") or {}).get("grant")):
        if body.get("before") is None and not _configured(plan, address, "grant"):
            return None
        return f"set {address} grant, unknown at plan time"
    owners = {grant.get("id") for grant in before if _owner_grant(grant)}
    for grant in (body.get("after") or {}).get("grant") or []:
        if not (_owner_grant(grant) and grant.get("id") in owners):
            who = grant.get("uri") or grant.get("id") if isinstance(grant, dict) else grant
            return f"set {address} grant to {who} (only the owner's own grant is kept)"
    return None


def _acl_violation(plan: dict, type_: str, address: str, body: dict) -> str | None:
    """A bucket or object ACL other than `private`, a bucket grant other than
    the owner's own, or an ownership setting that turns ACLs back on."""
    after, unknown = body.get("after") or {}, body.get("after_unknown") or {}
    if type_ == "aws_s3_bucket_ownership_controls":
        if _has_unknown(unknown.get("rule")):
            return f"set {address} object ownership, unknown at plan time"
        owners = [rule.get("object_ownership") for rule in after.get("rule") or []]
        if owners != ["BucketOwnerEnforced"]:
            return f"set {address} object ownership to {owners or 'none'} (ACLs stay off: BucketOwnerEnforced)"
        return None
    if _has_unknown(unknown.get("acl")) and _configured(plan, address, "acl"):
        return f"set {address} acl, unknown at plan time"
    if after.get("acl") not in (None, "", "private"):
        return f"set {address} acl {after['acl']} (ACLs are off: BucketOwnerEnforced)"
    return _bucket_grant_violation(plan, address, body) if type_ == "aws_s3_bucket" else None


def _grant_violation(plan: dict, change: dict, account: str | None, distributions: set[str], accounts: set[str]) -> str | None:
    type_, address = change.get("type"), change["address"]
    body = change["change"]
    after, unknown = body.get("after") or {}, body.get("after_unknown") or {}
    if type_ in REFUSED:
        return f"create {address}, {REFUSED[type_]}"
    if type_ in NOT_GRANTS:
        return None
    if type_ in OBJECT_ACLS or type_ == "aws_s3_bucket_ownership_controls":
        problem = _acl_violation(plan, type_, address, body)
        if problem or type_ not in RESOURCE_POLICIES:
            return problem
    if type_ == "aws_lambda_permission":
        if unknown.get("source_arn") and _configured(plan, address, "source_arn"):
            return f"add {address} whose source is unknown at plan time"
        source = after.get("source_arn") or ""
        queue_or_schedule = account and re.fullmatch(
            rf"arn:aws[a-z-]*:(sqs:[a-z0-9-]+:{account}:\S+|scheduler:[a-z0-9-]+:{account}:schedule/\S+)", source)
        if source in distributions or queue_or_schedule:
            return None
        return f"add {address} with source {source or 'none'} (not this distribution, a schedule or a queue of this account)"
    if type_ == "aws_cloudwatch_event_permission":
        if account and after.get("principal") == account:
            return None
        return f"add {address} for principal {after.get('principal')} (not this account)"
    trust = type_ == "aws_iam_role"
    attribute = "assume_role_policy" if trust else RESOURCE_POLICIES.get(type_)
    if attribute is None:
        if _GRANT_NAME.search(type_ or "") or _PRINCIPAL.search(json.dumps(after)):
            return f"create or change {address}, a {type_} that may grant access and is not on the reviewed lists in guard_plan.py"
        for name in POLICY_ATTRIBUTES:
            if _has_unknown(unknown.get(name)) and _configured(plan, address, name):
                return f"set {address} {name}, unknown at plan time, on a {type_} not on the reviewed lists in guard_plan.py"
        return None
    if not _configured(plan, address, attribute):
        return None  # computed by the provider or set by its own *_policy resource, checked there
    if unknown.get(attribute):
        return f"set {address} {attribute}, unknown at plan time"
    document = after.get(attribute)
    if not document:
        return None
    outside = _outside_principals(document, account, trust=trust)
    if outside and account is None:
        outside.append(f"(this account could not be read from the plan: {sorted(accounts) or 'none'})")
    if outside:
        return f"let {address} {'trust' if trust else 'allow'} {', '.join(outside)}"
    return None


def access_violations(plan: dict) -> list[str]:
    accounts = _known(plan, "aws_caller_identity", "account_id")
    account = next(iter(accounts)) if len(accounts) == 1 else None
    distributions = _known(plan, "aws_cloudfront_distribution", "arn")
    found = []
    for change in plan.get("resource_changes", []):
        if change.get("mode", "managed") != "managed":
            continue
        if not {"create", "update"} & set(change.get("change", {}).get("actions", [])):
            continue
        problem = _grant_violation(plan, change, account, distributions, accounts)
        if problem:
            found.append(problem)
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
