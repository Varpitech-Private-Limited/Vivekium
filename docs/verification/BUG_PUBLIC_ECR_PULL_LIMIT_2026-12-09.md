# Bug: release build hit the public.ecr.aws pull limit, 2026-12-09

**Seen:** a `release.yml` image build failed pulling its base image from `public.ecr.aws` with a rate-limit error (anonymous pulls). A rerun of the failed jobs passed.

**Cause:** the build pulls base images anonymously, which has a low per-IP limit shared with every GitHub-hosted runner.

**Fix owed (not built):** the build job holds no cloud role by design (`release.yml`, "no cloud role"), so an authenticated pull needs either a read-only public-ECR role for that job or a mirrored copy of `aws-lambda-adapter` in GHCR, which the job already logs in to. The mirror keeps the build job credential-free and is the recommendation. Until then a rerun of the failed job is the workaround.
