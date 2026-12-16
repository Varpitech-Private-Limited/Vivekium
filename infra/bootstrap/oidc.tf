data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

locals {
  account_id    = data.aws_caller_identity.current.account_id
  partition     = data.aws_partition.current.partition
  oidc_host     = "token.actions.githubusercontent.com"
  state_bucket  = "arn:${local.partition}:s3:::${var.state_bucket}"
  boundary_arn  = "arn:${local.partition}:iam::${local.account_id}:policy/vivekium-workload-boundary"
  workload_role = "arn:${local.partition}:iam::${local.account_id}:role/vivekium-wl-*"
  bootstrap_iam = [
    "arn:${local.partition}:iam::${local.account_id}:role/vivekium-gha-*",
    "arn:${local.partition}:iam::${local.account_id}:policy/vivekium-gha-*",
    local.boundary_arn,
    "arn:${local.partition}:iam::${local.account_id}:oidc-provider/${local.oidc_host}",
  ]
}

# GitHub's token issuer. AWS validates the issuer's certificate chain itself, so
# no thumbprint is given. Nothing here is a secret.
resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://${local.oidc_host}"
  client_id_list = ["sts.amazonaws.com"]
}

# ── Trust ────────────────────────────────────────────────────────────────────
#
# THE TRUST IS THE SECURITY BOUNDARY, because the repository is public: anyone
# can read the workflows and open a fork pull request. Three things hold it.
#
#   1. `sub` is the IMMUTABLE form, with the numeric owner and repository ids.
#      A repository deleted and re-created under the same name, or a fork, has
#      different ids and cannot assume these roles.
#   2. `aud` is sts.amazonaws.com and nothing else.
#   3. The release role accepts only a job that names the Production
#      environment, which in GitHub deploys only from main with administrator
#      bypass off (W-32); the required checks on main are the gate (I-61).
#   4. The plan role on a pull request refuses a bot actor (CICD-05).
#
# A condition key the policy language does not recognise matches nothing, so a
# mistake in any of these fails closed.

data "aws_iam_policy_document" "plan_trust" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:aud"
      values   = ["sts.amazonaws.com"]
    }

    # A run on main. A fork pull request receives no OIDC token from GitHub
    # at all.
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:sub"
      values   = ["${var.github_subject_prefix}:ref:refs/heads/main"]
    }
  }

  # A pull request from this repository, started by a person (CICD-05). A
  # pull_request run executes the workflow file and Terraform from the PR head,
  # so a bot-opened branch (Dependabot bumping a provider) would run unreviewed
  # code with this role. `actor` is set by GitHub, not by the PR.
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:sub"
      values   = ["${var.github_subject_prefix}:pull_request"]
    }

    condition {
      test     = "StringNotLike"
      variable = "${local.oidc_host}:actor"
      values   = ["*[bot]"]
    }
  }
}

data "aws_iam_policy_document" "release_trust" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:sub"
      values   = [for name in var.release_environment_names : "${var.github_subject_prefix}:environment:${name}"]
    }

    # The workflow definition must come from main, so a branch cannot edit the
    # job that asks for this role.
    condition {
      test     = "StringLike"
      variable = "${local.oidc_host}:job_workflow_ref"
      values   = ["${var.github_repository}/.github/workflows/*@refs/heads/main"]
    }

    # And the run itself must be on main, exactly. The wildcard above could
    # otherwise be satisfied by a branch whose name ends in @refs/heads/main.
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:ref"
      values   = ["refs/heads/main"]
    }
  }
}
