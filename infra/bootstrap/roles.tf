# Two roles, matching DEVOPS_DELIVERY section 5 and sdlc-automation:
#   vivekium-gha-plan     read-only: pull request plans and the weekly drift plan
#   vivekium-gha-release  apply and deploy, only from the gated environment
#
# Neither role can change these roles, the OIDC provider or the permissions
# boundary (guardrails below), so a pipeline run cannot widen its own trust.
#
# APPLIED BY THE ADMINISTRATOR ONLY. The release never applies this directory;
# a change here takes effect when the owner runs `terraform apply` in
# infra/bootstrap with the admin profile (docs/operations/DEPLOY_AWS.md).
# The 2026-12-25 hardening (docs/operations/SECURITY_HARDENING_2026-12-25.md)
# added NoTrustPolicyChanges, NoPublicFunctionUrls, OnlyCloudFrontMayInvoke,
# NoResourcePolicyGrants, NoDirectKeyGrants, NoAcls and
# DataBucketAccessIsNotAReleaseResource; they are in
# force only once applied. What IAM cannot condition on (the principals inside
# a new role's trust or a resource policy, the source of an invoke
# permission) scripts/release/guard_plan.py refuses in every release plan.

# ── Plan role ────────────────────────────────────────────────────────────────

resource "aws_iam_role" "plan" {
  name                 = "vivekium-gha-plan"
  description          = "GitHub Actions: terraform plan and drift. Read-only."
  assume_role_policy   = data.aws_iam_policy_document.plan_trust.json
  max_session_duration = 3600
}

resource "aws_iam_role_policy_attachment" "plan_read_only" {
  role       = aws_iam_role.plan.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/ReadOnlyAccess"
}

data "aws_iam_policy_document" "plan_state" {
  # Read the state. A plan runs with -lock=false, so it never writes.
  statement {
    sid       = "ReadStateObjects"
    effect    = "Allow"
    actions   = ["s3:GetObject"]
    resources = ["${local.state_bucket}/${var.release_state_prefix}*"]
  }

  statement {
    sid       = "ListStateBucket"
    effect    = "Allow"
    actions   = ["s3:ListBucket", "s3:GetBucketLocation"]
    resources = [local.state_bucket]
  }
}

# ReadOnlyAccess includes data-plane reads. Close the ones that would expose
# application data or secrets to a role that only needs to describe resources.
data "aws_iam_policy_document" "plan_denies" {
  statement {
    sid    = "NoDataPlaneReads"
    effect = "Deny"
    # Not denied, because `terraform plan` needs them to refresh: lambda:GetFunction*
    # (returns function configuration, including environment variables) and
    # ecs:DescribeTaskDefinition. Secrets therefore stay out of environment
    # variables and task definitions (DEVOPS_DELIVERY section 4).
    actions = [
      "athena:GetQueryResults",
      "dynamodb:BatchGetItem",
      "dynamodb:GetItem",
      "dynamodb:GetRecords",
      "dynamodb:GetShardIterator",
      "dynamodb:PartiQLSelect",
      "dynamodb:Query",
      "dynamodb:Scan",
      "ec2:GetConsoleOutput",
      "ec2:GetConsoleScreenshot",
      "kinesis:GetRecords",
      "logs:FilterLogEvents",
      "logs:GetLogEvents",
      "logs:GetLogRecord",
      "logs:GetQueryResults",
      "logs:StartLiveTail",
      "logs:StartQuery",
      "rds:DownloadCompleteDBLogFile",
      "rds:DownloadDBLogFilePortion",
      "secretsmanager:BatchGetSecretValue",
      "secretsmanager:GetSecretValue",
      "sqs:ReceiveMessage",
    ]
    resources = ["*"]
  }

  # Lambda decrypts environment variables with KMS as the caller, so a blanket
  # kms:Decrypt deny hides every function's configuration from Terraform and
  # silently drops environment changes. Environment variables hold no secrets
  # (DEVOPS_DELIVERY section 4); every other path to kms:Decrypt stays closed.
  statement {
    sid       = "NoDecryptExceptLambdaConfiguration"
    effect    = "Deny"
    actions   = ["kms:Decrypt"]
    resources = ["*"]
    condition {
      test     = "StringNotLike"
      variable = "kms:ViaService"
      values   = ["lambda.*.amazonaws.com"]
    }
  }

  # Parameters in THIS account only. Public AWS parameters (AMI lookups under
  # /aws/service/) carry no account id and stay readable for Terraform.
  statement {
    sid    = "NoOwnParameterReads"
    effect = "Deny"
    actions = [
      "ssm:GetParameter",
      "ssm:GetParameterHistory",
      "ssm:GetParameters",
      "ssm:GetParametersByPath",
    ]
    resources = ["arn:${local.partition}:ssm:*:${local.account_id}:parameter/*"]
  }

  statement {
    sid           = "NoObjectReadsOutsideState"
    effect        = "Deny"
    actions       = ["s3:GetObject*"]
    not_resources = ["${local.state_bucket}/${var.release_state_prefix}*"]
  }
}

resource "aws_iam_role_policy" "plan_state" {
  name   = "state-read"
  role   = aws_iam_role.plan.id
  policy = data.aws_iam_policy_document.plan_state.json
}

resource "aws_iam_role_policy" "plan_denies" {
  name   = "no-data-reads"
  role   = aws_iam_role.plan.id
  policy = data.aws_iam_policy_document.plan_denies.json
}

# ── Release role ─────────────────────────────────────────────────────────────
#
# OWNER RULING 2026-12-02: the release role holds the full service rights the
# approved architecture needs, with the account boundary held by explicit
# denies, the region lock, and a permissions boundary on every role it creates.
# It is not narrowed to the first slice. Adding a service the design later needs
# is a change to this file, applied from the administrator's machine.

resource "aws_iam_role" "release" {
  name                 = "vivekium-gha-release"
  description          = "GitHub Actions: terraform apply and release. Only from the gated environment."
  assume_role_policy   = data.aws_iam_policy_document.release_trust.json
  max_session_duration = 3600
}

# What the approved design uses (CLOUD_WORKLOADS.md, DEVOPS_DELIVERY.md).
data "aws_iam_policy_document" "release_services" {
  # checkov:skip=CKV_AWS_107: the release role holds full service rights by owner ruling 2026-12-02; the account boundary is the Deny set in release_guardrails, the region lock and the permissions boundary
  # checkov:skip=CKV_AWS_108: the release role holds full service rights by owner ruling 2026-12-02; the account boundary is the Deny set in release_guardrails, the region lock and the permissions boundary
  # checkov:skip=CKV_AWS_110: the release role holds full service rights by owner ruling 2026-12-02; the account boundary is the Deny set in release_guardrails, the region lock and the permissions boundary
  statement {
    sid    = "ApprovedServices"
    effect = "Allow"
    actions = [
      "acm:*",
      "application-autoscaling:*",
      "apigateway:*",
      "autoscaling:*",
      "backup:*",
      "bedrock:*",
      "budgets:*",
      "ce:*",
      "cloudfront:*",
      "cloudwatch:*",
      "dynamodb:*",
      "ec2:*",
      "ecr:*",
      "ecs:*",
      "events:*",
      "kms:*",
      "lambda:*",
      "logs:*",
      "rds:*",
      "route53:*",
      "s3:*",
      "scheduler:*",
      "secretsmanager:*",
      "ses:*",
      "sns:*",
      "sqs:*",
      "ssm:*",
      "tag:*",
      "transcribe:*",
    ]
    resources = ["*"]
  }

  statement {
    sid    = "ReadAccountState"
    effect = "Allow"
    actions = [
      "cloudtrail:DescribeTrails",
      "cloudtrail:GetTrailStatus",
      "cloudtrail:LookupEvents",
      "iam:GetAccountSummary",
      "iam:ListAccountAliases",
      "sts:GetCallerIdentity",
    ]
    resources = ["*"]
  }
}

# IAM, scoped. The release role may create and shape roles named vivekium-wl-*, but
# only roles that carry the permissions boundary, so nothing it creates can be
# more powerful than the boundary.
data "aws_iam_policy_document" "release_iam" {
  # The actions IAM evaluates the boundary condition on.
  statement {
    sid    = "ShapeWorkloadRoles"
    effect = "Allow"
    actions = [
      "iam:CreateRole",
      "iam:PutRolePolicy",
      "iam:DeleteRolePolicy",
      "iam:AttachRolePolicy",
      "iam:DetachRolePolicy",
      "iam:PutRolePermissionsBoundary",
    ]
    resources = [local.workload_role]

    condition {
      test     = "StringEquals"
      variable = "iam:PermissionsBoundary"
      values   = [local.boundary_arn]
    }
  }

  statement {
    sid    = "ManageWorkloadRoleMetadata"
    effect = "Allow"
    actions = [
      "iam:DeleteRole",
      "iam:UpdateRole",
      "iam:TagRole",
      "iam:UntagRole",
    ]
    resources = [local.workload_role]
  }

  statement {
    sid    = "ReadWorkloadRoles"
    effect = "Allow"
    actions = [
      "iam:GetRole",
      "iam:GetRolePolicy",
      "iam:ListRolePolicies",
      "iam:ListAttachedRolePolicies",
      "iam:ListRoleTags",
      "iam:ListInstanceProfilesForRole",
    ]
    resources = [local.workload_role]
  }

  statement {
    sid    = "ManageWorkloadPolicies"
    effect = "Allow"
    actions = [
      "iam:CreatePolicy",
      "iam:DeletePolicy",
      "iam:CreatePolicyVersion",
      "iam:DeletePolicyVersion",
      "iam:GetPolicy",
      "iam:GetPolicyVersion",
      "iam:ListPolicyVersions",
      "iam:TagPolicy",
      "iam:UntagPolicy",
    ]
    resources = ["arn:${local.partition}:iam::${local.account_id}:policy/vivekium-*"]
  }

  statement {
    sid    = "ManageInstanceProfiles"
    effect = "Allow"
    actions = [
      "iam:CreateInstanceProfile",
      "iam:DeleteInstanceProfile",
      "iam:GetInstanceProfile",
      "iam:AddRoleToInstanceProfile",
      "iam:RemoveRoleFromInstanceProfile",
      "iam:TagInstanceProfile",
    ]
    resources = ["arn:${local.partition}:iam::${local.account_id}:instance-profile/vivekium-*"]
  }

  statement {
    sid       = "PassWorkloadRoles"
    effect    = "Allow"
    actions   = ["iam:PassRole"]
    resources = [local.workload_role]

    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values = [
        "apigateway.amazonaws.com",
        "backup.amazonaws.com",
        "ec2.amazonaws.com",
        "ecs-tasks.amazonaws.com",
        "events.amazonaws.com",
        "lambda.amazonaws.com",
        "monitoring.rds.amazonaws.com",
        "scheduler.amazonaws.com",
        "vpc-flow-logs.amazonaws.com",
      ]
    }
  }

  statement {
    sid       = "ServiceLinkedRoles"
    effect    = "Allow"
    actions   = ["iam:CreateServiceLinkedRole", "iam:GetRole"]
    resources = ["arn:${local.partition}:iam::${local.account_id}:role/aws-service-role/*"]
  }

  statement {
    sid       = "ReadAwsManagedPolicies"
    effect    = "Allow"
    actions   = ["iam:GetPolicy", "iam:GetPolicyVersion"]
    resources = ["arn:${local.partition}:iam::aws:policy/*"]
  }
}

# The account boundary. A Deny wins over any Allow above.
data "aws_iam_policy_document" "release_guardrails" {
  # Only the home region and us-east-1 (CloudFront certificate). Global services
  # that have no region are listed so they are not refused by accident.
  statement {
    sid    = "OnlyApprovedRegions"
    effect = "Deny"
    not_actions = [
      "budgets:*",
      "ce:*",
      "cloudfront:*",
      "iam:*",
      "route53:*",
      "sts:*",
    ]
    resources = ["*"]

    condition {
      test     = "StringNotEquals"
      variable = "aws:RequestedRegion"
      values   = var.allowed_regions
    }
  }

  statement {
    sid    = "NoAccountOrBilling"
    effect = "Deny"
    actions = [
      "account:*",
      "aws-portal:*",
      "billing:*",
      "aws-marketplace:*",
      "organizations:*",
      "payments:*",
      "purchase-orders:*",
      "savingsplans:*",
      "ec2:PurchaseReservedInstancesOffering",
      "ec2:PurchaseHostReservation",
      "rds:PurchaseReservedDBInstancesOffering",
    ]
    resources = ["*"]
  }

  statement {
    sid    = "NoHumanIdentitiesOrFederation"
    effect = "Deny"
    actions = [
      "iam:*AccessKey*",
      "iam:*AccountAlias",
      "iam:*AccountPasswordPolicy",
      "iam:*Group*",
      "iam:*LoginProfile",
      "iam:*MFADevice",
      "iam:*OpenIDConnectProvider*",
      "iam:*SAMLProvider*",
      "iam:*ServerCertificate*",
      "iam:*SigningCertificate",
      "iam:*SSHPublicKey",
      "iam:*User*",
      "iam:*VirtualMFADevice",
    ]
    resources = ["*"]
  }

  statement {
    sid       = "ProtectBootstrapIdentity"
    effect    = "Deny"
    actions   = ["iam:*"]
    resources = local.bootstrap_iam
  }

  statement {
    sid       = "RolesMustCarryTheBoundary"
    effect    = "Deny"
    actions   = ["iam:CreateRole", "iam:PutRolePermissionsBoundary"]
    resources = ["*"]

    condition {
      test     = "StringNotEquals"
      variable = "iam:PermissionsBoundary"
      values   = [local.boundary_arn]
    }
  }

  statement {
    sid       = "BoundaryCannotBeRemoved"
    effect    = "Deny"
    actions   = ["iam:DeleteRolePermissionsBoundary"]
    resources = ["*"]
  }

  # A trust document names who may become a role. A release that rewrote one
  # could hand a workload role (its secrets, buckets, database) to another
  # account for good. Trust documents change rarely; the administrator applies
  # that change. A NEW role's trust is set at CreateRole, which IAM cannot
  # condition on its principals: guard_plan.py refuses any role whose trust
  # names anything but an AWS service.
  statement {
    sid       = "NoTrustPolicyChanges"
    effect    = "Deny"
    actions   = ["iam:UpdateAssumeRolePolicy"]
    resources = ["*"]
  }

  # Every function URL is AWS_IAM behind CloudFront origin access control. A
  # URL or a permission with auth type NONE would put a function on the
  # internet past CloudFront.
  statement {
    sid    = "NoPublicFunctionUrls"
    effect = "Deny"
    actions = [
      "lambda:AddPermission",
      "lambda:CreateFunctionUrlConfig",
      "lambda:UpdateFunctionUrlConfig",
    ]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "lambda:FunctionUrlAuthType"
      values   = ["NONE"]
    }
  }

  # The only resource-based permission on a function is CloudFront's
  # (infra/modules/edge/distribution.tf). Any other principal, another
  # account or "*", is refused. IAM has no condition key for the permission's
  # SourceArn, so guard_plan.py checks that it is this distribution, a
  # schedule or a queue of this account.
  statement {
    sid       = "OnlyCloudFrontMayInvoke"
    effect    = "Deny"
    actions   = ["lambda:AddPermission"]
    resources = ["*"]
    condition {
      test     = "StringNotEquals"
      variable = "lambda:Principal"
      values   = ["cloudfront.amazonaws.com"]
    }
  }

  # A release deploys; it does not open a shell on running workloads or copy a
  # table out. None of these is in the approved design.
  statement {
    sid    = "NoShellOrBulkDataPaths"
    effect = "Deny"
    actions = [
      "backup:StartCopyJob",
      "dynamodb:ExportTableToPointInTime",
      "dynamodb:RestoreTableFromBackup",
      "dynamodb:RestoreTableToPointInTime",
      "ec2:ModifyImageAttribute",
      "ec2:ModifySnapshotAttribute",
      "ecs:ExecuteCommand",
      "logs:CreateExportTask",
      "rds:ModifyDBSnapshotAttribute",
      "rds:ModifyDBClusterSnapshotAttribute",
      "ssm:CreateAssociation",
      "ssm:CreateAssociationBatch",
      "ssm:CreateMaintenanceWindow",
      "ssm:RegisterTaskWithMaintenanceWindow",
      "ssm:ResumeSession",
      "ssm:SendCommand",
      "ssm:StartAssociationsOnce",
      "ssm:StartAutomationExecution",
      "ssm:StartChangeRequestExecution",
      "ssm:StartSession",
      "ssm:UpdateAssociation",
    ]
    resources = ["*"]
  }

  # The pipeline's own audit trail is not the pipeline's to switch off.
  statement {
    sid    = "NoTrailTampering"
    effect = "Deny"
    actions = [
      "cloudtrail:DeleteTrail",
      "cloudtrail:PutEventSelectors",
      "cloudtrail:StopLogging",
      "cloudtrail:UpdateTrail",
    ]
    resources = ["*"]
  }

  # W-40 (owner 2026-12-16): the release role may not delete the database or any
  # backup. Taking a snapshot before a schema change and pruning the old ones
  # (scripts/release/prune-snapshots.sh) is the only deletion it keeps, and only
  # for the temporary snapshots it names release-<sha>. Removing the cluster,
  # an instance, any other snapshot or any automated backup is an admin-machine
  # action. The plan guard (scripts/release/guard_plan.py) stops a replace
  # earlier; this is the second lock if that guard is edited away.
  statement {
    sid    = "NoDeletingTheDatabaseOrItsBackups"
    effect = "Deny"
    actions = [
      "backup:DeleteBackupVault",
      "backup:DeleteBackupVaultAccessPolicy",
      "backup:DeleteBackupVaultLockConfiguration",
      "backup:DeleteRecoveryPoint",
      "dynamodb:DeleteBackup",
      "dynamodb:DeleteTable",
      "rds:DeleteDBCluster",
      "rds:DeleteDBClusterAutomatedBackup",
      "rds:DeleteDBInstance",
      "rds:DeleteDBInstanceAutomatedBackup",
      "rds:DeleteDBSnapshot",
      "rds:DeleteGlobalCluster",
    ]
    resources = ["*"]
  }

  statement {
    sid           = "OnlyTemporaryReleaseSnapshotsMayBeDeleted"
    effect        = "Deny"
    actions       = ["rds:DeleteDBClusterSnapshot"]
    not_resources = ["arn:${local.partition}:rds:*:${local.account_id}:cluster-snapshot:release-*"]
  }

  # Data buckets: a release changes their settings but never removes the bucket
  # or an object version (versions are the undo for the application's deletes).
  statement {
    sid     = "NoDeletingDataBucketsOrVersions"
    effect  = "Deny"
    actions = ["s3:DeleteBucket", "s3:DeleteObjectVersion", "s3:PutBucketVersioning"]
    resources = [
      "arn:${local.partition}:s3:::vivekium-uploads-*",
      "arn:${local.partition}:s3:::vivekium-uploads-*/*",
      "arn:${local.partition}:s3:::vivekium-media-*",
      "arn:${local.partition}:s3:::vivekium-media-*/*",
    ]
  }

  # Key deletion is not a deployment step (a scheduled key makes every object it
  # protects unreadable after the window).
  statement {
    sid       = "NoKeyDeletion"
    effect    = "Deny"
    actions   = ["kms:ScheduleKeyDeletion"]
    resources = ["*"]
  }

  # The account's threat detection and configuration record are bootstrap
  # resources (guardduty.tf, config.tf); a release must not switch them off.
  statement {
    sid       = "NoSecurityServiceTampering"
    effect    = "Deny"
    actions   = ["guardduty:*", "config:*"]
    resources = ["*"]
  }

  # Resource policies are how another account is given a table, a secret, a
  # queue, a topic, a key, a mail identity, an image, an event bus, a backup
  # vault, a layer, a log destination or a parameter. None of these actions is
  # used by infra/ or the release today: queue and topic policies are set with
  # SetQueueAttributes and SetTopicAttributes, the one key (infra/modules/mail)
  # got its policy at CreateKey, and the policies that remain writable are
  # checked by guard_plan.py in every plan.
  statement {
    sid    = "NoResourcePolicyGrants"
    effect = "Deny"
    actions = [
      "backup:PutBackupVaultAccessPolicy",
      "dynamodb:DeleteResourcePolicy",
      "dynamodb:PutResourcePolicy",
      "ecr:PutRegistryPolicy",
      "ecr:SetRepositoryPolicy",
      "events:PutPermission",
      "kms:PutKeyPolicy",
      "lambda:AddLayerVersionPermission",
      "logs:PutDestinationPolicy",
      "secretsmanager:DeleteResourcePolicy",
      "secretsmanager:PutResourcePolicy",
      "ses:CreateEmailIdentityPolicy",
      "ses:DeleteEmailIdentityPolicy",
      "ses:DeleteIdentityPolicy",
      "ses:PutIdentityPolicy",
      "ses:UpdateEmailIdentityPolicy",
      "sns:AddPermission",
      "sqs:AddPermission",
      "ssm:ModifyDocumentPermission",
      "ssm:PutResourcePolicy",
    ]
    resources = ["*"]
  }

  # A grant hands a key's use to another principal. Lambda, RDS and EC2 create
  # grants on the caller's behalf when they encrypt with a key; those carry
  # kms:GrantIsForAWSResource and stay allowed. A grant made directly does not.
  statement {
    sid       = "NoDirectKeyGrants"
    effect    = "Deny"
    actions   = ["kms:CreateGrant"]
    resources = ["*"]
    condition {
      test     = "BoolIfExists"
      variable = "kms:GrantIsForAWSResource"
      values   = ["false"]
    }
  }

  # Every bucket is BucketOwnerEnforced, so no ACL is ever written; the web
  # assets upload sends none. An ACL write is refused on every bucket.
  statement {
    sid       = "NoAcls"
    effect    = "Deny"
    actions   = ["s3:PutBucketAcl", "s3:PutObjectAcl", "s3:PutObjectVersionAcl"]
    resources = ["*"]
  }

  # Who may read the data buckets is the bucket policy's to say. The release
  # cannot read an object (NoObjectReadsOutsideDeployBuckets), so it must not
  # be able to grant another principal that read either: the policy, the
  # ownership setting and the public access block of these buckets are
  # administrator changes, as for the state bucket.
  statement {
    sid    = "DataBucketAccessIsNotAReleaseResource"
    effect = "Deny"
    actions = [
      "s3:DeleteBucketPolicy",
      "s3:PutBucketOwnershipControls",
      "s3:PutBucketPolicy",
      "s3:PutBucketPublicAccessBlock",
    ]
    resources = [
      "arn:${local.partition}:s3:::vivekium-uploads-*",
      "arn:${local.partition}:s3:::vivekium-uploads-*/*",
      "arn:${local.partition}:s3:::vivekium-media-*",
      "arn:${local.partition}:s3:::vivekium-media-*/*",
    ]
  }

  # Secrets are created empty and filled by the owner; values never enter state
  # (DEVOPS_DELIVERY section 4). The release reads no application data, and
  # the denies above keep it from granting that read to anyone else. It can
  # still deploy code that runs as a workload role; that is what a release is.
  statement {
    sid    = "NoApplicationDataReads"
    effect = "Deny"
    actions = [
      "athena:GetQueryResults",
      "dynamodb:BatchGetItem",
      "dynamodb:GetItem",
      "dynamodb:GetRecords",
      "dynamodb:GetShardIterator",
      "dynamodb:PartiQLSelect",
      "dynamodb:Query",
      "dynamodb:Scan",
      "kinesis:GetRecords",
      "logs:FilterLogEvents",
      "logs:GetLogEvents",
      "logs:GetLogRecord",
      "logs:GetQueryResults",
      "logs:StartLiveTail",
      "logs:StartQuery",
      "secretsmanager:BatchGetSecretValue",
      "secretsmanager:GetSecretValue",
      "sqs:ReceiveMessage",
    ]
    resources = ["*"]
  }

  # Lambda decrypts environment variables with KMS as the caller, so a blanket
  # kms:Decrypt deny hides every function's configuration from Terraform and
  # silently drops environment changes. Environment variables hold no secrets
  # (DEVOPS_DELIVERY section 4); every other path to kms:Decrypt stays closed.
  statement {
    sid       = "NoDecryptExceptLambdaConfiguration"
    effect    = "Deny"
    actions   = ["kms:Decrypt"]
    resources = ["*"]
    condition {
      test     = "StringNotLike"
      variable = "kms:ViaService"
      values   = ["lambda.*.amazonaws.com"]
    }
  }

  # Parameters in THIS account only. Public AWS parameters (AMI lookups under
  # /aws/service/) carry no account id and stay readable for Terraform.
  statement {
    sid    = "NoOwnParameterReads"
    effect = "Deny"
    actions = [
      "ssm:GetParameter",
      "ssm:GetParameterHistory",
      "ssm:GetParameters",
      "ssm:GetParametersByPath",
    ]
    resources = ["arn:${local.partition}:ssm:*:${local.account_id}:parameter/*"]
  }

  # Reading objects is not a deployment capability. State and the web and
  # artifact buckets (named vivekium-web-* and vivekium-artifacts-*; application
  # data buckets must never use those prefixes) stay readable.
  statement {
    sid     = "NoObjectReadsOutsideDeployBuckets"
    effect  = "Deny"
    actions = ["s3:GetObject*"]
    not_resources = [
      "${local.state_bucket}/${var.release_state_prefix}*",
      "arn:${local.partition}:s3:::vivekium-web-*/*",
      "arn:${local.partition}:s3:::vivekium-artifacts-*/*",
    ]
  }

  # The state bucket predates Terraform and is not managed by it. A release may
  # use its own prefix and nothing else in that bucket.
  statement {
    sid    = "StateBucketIsNotAReleaseResource"
    effect = "Deny"
    actions = [
      "s3:DeleteBucket",
      "s3:DeleteBucketPolicy",
      "s3:PutBucketAcl",
      "s3:PutBucketOwnershipControls",
      "s3:PutBucketPolicy",
      "s3:PutBucketPublicAccessBlock",
      "s3:PutBucketVersioning",
      "s3:PutEncryptionConfiguration",
      "s3:PutLifecycleConfiguration",
    ]
    resources = [local.state_bucket]
  }

  # State history is kept: a release never deletes an object version.
  statement {
    sid       = "StateHistoryIsKept"
    effect    = "Deny"
    actions   = ["s3:DeleteObjectVersion"]
    resources = ["${local.state_bucket}/*"]
  }

  # The trail's log files and bucket settings are the audit record. Denying
  # trail changes alone would leave s3:* free to delete or expire the logs.
  statement {
    sid       = "AuditLogsAreNotAReleaseResource"
    effect    = "Deny"
    actions   = ["s3:Delete*", "s3:Put*"]
    resources = [aws_s3_bucket.trail.arn, "${aws_s3_bucket.trail.arn}/*"]
  }

  # The bootstrap state records the pipeline's own trust.
  statement {
    sid       = "BootstrapStateIsOffLimits"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = ["${local.state_bucket}/bootstrap/*"]
  }
}

resource "aws_iam_role_policy" "release_services" {
  name   = "approved-services"
  role   = aws_iam_role.release.id
  policy = data.aws_iam_policy_document.release_services.json
}

resource "aws_iam_role_policy" "release_iam" {
  name   = "scoped-iam"
  role   = aws_iam_role.release.id
  policy = data.aws_iam_policy_document.release_iam.json
}

resource "aws_iam_role_policy" "release_guardrails" {
  name   = "guardrails"
  role   = aws_iam_role.release.id
  policy = data.aws_iam_policy_document.release_guardrails.json
}
