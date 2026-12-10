# Phase 2 first release, 2026-12-03 (measurement)

The new foundation ([phase-2.md](../engineering/rebuild/phase-2.md)) applied to the account by `release.yml`, approved by the agent under the owner's overnight authority (register I-47, I-48). Everything below was read from the run logs and the AWS CLI on 2026-12-03 (IST).

## Runs

| Run | Commit | Outcome | Why |
|---|---|---|---|
| 46979495483 | `38fd9fcb` (PR #33) | failed in "Apply the reviewed plan", nothing changed | `data "aws_iam_policy"` needs `iam:ListPolicies`, which the release role does not have. Fixed in PR #34: the boundary ARN is built from the account and partition |
| 46983664165 | `80254617` (PR #34) | failed after 124 resources were created | `UpdateTimeToLive` on `vivekium-state` called `kms:Decrypt` as the caller (AWS-managed key); the release role has an explicit deny on `kms:Decrypt`. Fixed in PR #35: the table uses the AWS-owned key. The deny stays |
| **46988564913** | `f476c060` (PR #35) | **success** | Plan `32 to add, 0 to change, 2 to destroy` (the tainted empty table, the media task definition's previous revision). `Apply complete! Resources: 32 added, 0 changed, 2 destroyed.` |

A fourth run, 46995148365 (`a7ad77dd`, PR #36), applied `1 added, 3 changed, 1 destroyed` and then stopped at "Smoke test the new versions directly": `api serves another digest`. The new versions ran the new image but kept the old `IMAGE_DIGEST`, because the blanket `kms:Decrypt` deny stops Lambda returning environment variables to the release role, so Terraform saw them as empty and the change never landed. `live` was not moved, so the site kept serving `sha256:96bbb993...`. Fixed by register I-50.

The fifth run, 47000075496 (`aef162d2`, PR #37), proves the fix: its plan showed `~ "IMAGE_DIGEST" = "sha256:96bbb993..." -> "sha256:6381619f..."` on each function (the environment was read, not `+ variables`), `1 to add, 3 to change, 1 to destroy`. It succeeded end to end, tag `release-20261203-aef162d21ac4`, and `https://d1lu46peijo096.cloudfront.net/api/health` then returned `{"status": "ok", "image_digest": "sha256:6381619fd71cd8d799ba099c833c3a99e96db98885a5f01aa01dbf4ac01bfa41"}`.

Between the second and third runs the administrator switched off deletion protection on `vivekium-state` so the release could replace it. A `scan --select COUNT` returned `0` first. The replacement is created with protection on.

The one resource the first plan destroyed was the old `vivekium.com` certificate in us-east-1, which `acm list-certificates` showed as `InUse: False`.

## What the successful run proved

- Image `sha256:96bbb993367e76c93b3eb3e10d8020557f94d75070c1f7acdfb59ef8e76283af` (`sha-f476c060f7ce`), built for arm64, scanned (no fixable critical or high finding), SBOM and provenance attested, copied to ECR by digest.
- Re-plan in the apply job matched the reviewed fingerprint `b81cd3fa2ef2be1a26061e281ba1cc520bc5fcc8bc91b98aa0d69e7821abac3e`.
- Smoke test of the new versions before the alias moved: `api and web new versions answer, serving sha256:96bbb993...`.
- `live` alias moved to version 1 on api, web and worker.
- Site smoke test through CloudFront: `site serves sha256:96bbb993...`.
- Tag `release-20261202-f476c060f7ce` pushed (UTC date).

## Checked independently afterwards

- `https://d1lu46peijo096.cloudfront.net/api/health` returned `HTTP 200` with `{"status": "ok", "image_digest": "sha256:96bbb993..."}`; `/` returned `HTTP 200`.
- Aurora `vivekium`: `available`, PostgreSQL 17.11, minimum 0 ACU, auto-pause after 300 s, deletion protection on. `ServerlessDatabaseCapacity` maximum per 5 minutes: `4.0` at 04:03, then `0.0` from 04:08 to 04:28: the database sleeps when idle.
- Always on: one `t4g.nano` NAT instance, the Route 53 zone, one Secrets Manager secret (database master credential). No NAT gateway. VPC endpoints: gateway only (S3, DynamoDB).
- DNS is unchanged. `vivekium.com` and `www` still point at Squarespace; `app` and `demo` have only certificate validation records. The new stack answers only on its CloudFront domain until the hosts are switched (sign-in across hosts, V-51, phase 7).

## Not proven here

- Anything about the application: the image is the phase 2 placeholder.
- The media task (on demand; not started by this release), mail sending (SES still in the sandbox) and the schedules firing.
- The idle bill in money: needs a full billing day; read it from Cost Explorer after 2026-12-04.
