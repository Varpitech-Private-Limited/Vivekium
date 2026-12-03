# Account checks, 2026-12-02 (measurement)

Read-only checks of AWS account `589885114704` at the start of the rebuild (step 0 of [the rebuild prompt](../engineering/rebuild-prompt.md)), plus the two quota requests filed in Phase 1. Run with the administrator profile, region `ap-south-1`, by the agent on the evening of 2026-12-02. No secret value was read or printed. Prices and quotas change; read them again before relying on them.

## Bedrock (`ap-south-1`)

| Model | Call | Result |
|---|---|---|
| `global.openai.gpt-6-luna` | Converse, "Say ok", 16 tokens | Refused: `AccessDeniedException ... openai.gpt-6-luna is not available for this account.` |
| `global.anthropic.claude-haiku-5-5` | Converse, "Say ok", 16 tokens | Refused: `AccessDeniedException ... anthropic.claude-haiku-5-5 is not available for this account.` |
| `amazon.titan-embed-text-v2:0` | InvokeModel, `{"inputText":"ok"}` | **Works.** Embedding length 1024, 2 input tokens. |

The earlier refusal text ("account is currently being verified") no longer appears. `get-foundation-model-availability` shows `agreementAvailability: NOT_AVAILABLE` for Luna and Haiku (authorization, entitlement and region all available) and `AVAILABLE` for Titan.

**Later the same night, under I-48:** the agent accepted the Marketplace offer for each model (`create-foundation-model-agreement` with the offer token; offers `offer-gmo53nkzc5or6` for Luna and `offer-u3aih6zr7uw5u` for Haiku) and sent the Anthropic use-case form (company Varpitech LLP, website `https://vivekium.com`, external users, human resources, recruitment use case; `get-use-case-for-model-access` now returns the stored form). Right after, `agreementAvailability` read `PENDING` for both and the two Converse calls were still refused with the same message. A model counts as working only when a call returns text, recorded below.

**2026-12-03, about 01:00 IST:** both agreements moved to `ERROR` with `INVALID_PAYMENT_INSTRUMENT:A valid payment instrument must be provided.` Calls still refused. **Owner action:** add or fix the payment method that pays this account's Marketplace charges (Billing, Payment preferences; for a member account, the management account's), then the agent re-runs `create-foundation-model-agreement` for both models. Entering payment details is the owner's alone.

## Quotas (`ap-south-1`)

| Quota | Code | Current | AWS default | Adjustable |
|---|---|---|---|---|
| Lambda concurrent executions | L-B99A9384 | 400 | 1000 | yes |
| Bedrock GPT-6 Luna global tokens per minute | L-CCC92354 | 4,000,000 | 4,000,000 | yes |
| Bedrock Haiku 5.5 global tokens per minute | L-F26CA8D1 | **0** | 10,000,000 | yes |
| Titan Embed Text v2 requests per minute | L-26C560CE | 600 | 6000 | no |
| Titan Embed Text v2 tokens per minute | L-DE641971 | 300,000 | 300,000 | no |
| Transcribe concurrent streams | L-0599F82B | 25 | 25 | yes |
| Fargate on-demand vCPU | L-3032A538 | 30 | 6 | yes |

No requests-per-minute quota is listed for Luna or Haiku. Haiku stays unusable until its tokens-per-minute quota is raised, even after the agreement is accepted.

**Requested 2026-12-02 (Phase 1), status PENDING at filing:**

| Quota | Desired | Request id | Why |
|---|---|---|---|
| Lambda concurrent executions | 1000 | `26afb2c87bc241ccaf2f3ab92a62ea469STIFtKJ` | CLOUD_WORKLOADS "raise"; the API scales by environments and new accounts start low |
| Transcribe concurrent streams | 75 | `2c211ff115a440f698edfb9b9bf987abVrvlcxGl` | 25 concurrent assessments, surge test at three times that (RELIABILITY_PERFORMANCE) |

Haiku tokens per minute (to 10,000,000) was refused for now: `This account has reached the maximum number of open service quota increase (SQI) requests.` The two requests above hold both slots; it is filed when one closes.

**2026-12-03:** the Lambda request closed: `get-service-quota L-B99A9384` returns `1000.0`. In the freed slot, Haiku tokens per minute to 10,000,000 was filed: request `65a4241e715444d282240b35cded5e5exntOD3ay`, status `PENDING`. Transcribe is still `CASE_OPENED`. The Haiku agreement still reads `ERROR INVALID_PAYMENT_INSTRUMENT`, so Luna and Haiku stay unusable until the owner adds a valid payment method to the account.

## Image registry

`vivekium-app` in ECR (immutable tags, scan on push, lifecycle: untagged after 7 days, 30 release images kept) added to `infra/bootstrap/registry.tf` and applied by the administrator: `Apply complete! Resources: 2 added, 0 changed, 0 destroyed.`

## SES (`ap-south-1`)

In the sandbox: production access off, sending enabled, enforcement `HEALTHY`, 200 messages per 24 hours at 1 per second, none sent. No email identity exists. No production-access request filed.

**2026-12-03, after the phase 2 release (task 1.5 done, 1.6 filed):** `get-email-identity vivekium.com` shows `VerifiedForSendingStatus: True`, DKIM `SUCCESS`, MAIL FROM `mail.vivekium.com` `SUCCESS`. Configuration set `vivekium` sends `BOUNCE,COMPLAINT,DELIVERY,REJECT` to EventBridge; the account suppression list covers `BOUNCE` and `COMPLAINT`. Production access requested with `put-account-details` (transactional, `https://vivekium.com`, mail from `contact@vivekium.com`); `get-account` then read `ProductionAccessEnabled: False`, review `PENDING`. Processing of the queued bounce events inside the application is phase 3 work; the request describes it as the design.

## Tools on the workstation

AWS CLI 2.36.19; Docker 29.10.1; Node 24.14.0; Python 3.14.3 through `py` (`python` resolves to the Store alias); Terraform 1.16.2 from WinGet at `%LOCALAPPDATA%\Microsoft\WinGet\Packages\Hashicorp.Terraform_Microsoft.Winget.Source_8wekyb3d8bbwe\terraform.exe` (an older 1.9.8 is first on `PATH` and is not used).
