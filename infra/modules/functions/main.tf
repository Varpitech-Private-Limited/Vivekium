data "aws_partition" "current" {}
data "aws_region" "current" {}
data "aws_caller_identity" "current" {}

locals {
  partition = data.aws_partition.current.partition
  region    = data.aws_region.current.region
  account   = data.aws_caller_identity.current.account_id

  # Two workers run one handler (task 3.5). An SQS event source refuses a
  # function whose timeout exceeds its queue's visibility timeout, so `worker`
  # (120 s) takes the queues a person waits on and `worker-long` (900 s, the
  # Lambda ceiling) the long ones; `consumer` below says which takes which.
  # `command` is the backend image's entrypoint role (backend/docker-entrypoint.sh);
  # null keeps the image's own CMD. AWS_LWA_PORT is what starts the Lambda Web
  # Adapter in the backend image (backend/lambda-adapter-gate.sh), so only the
  # api sets it; the web image always runs the adapter, on its PORT.
  functions = {
    api = {
      command = ["api"], timeout = 120, memory = 1024, reserved = 100
      env     = { AWS_LWA_PORT = "8000", AWS_LWA_READINESS_CHECK_PATH = "/api/health", REQUIRE_JWT_SECRET = "true" }
    }
    # The Sarvam relay (AI_INTERVIEW_DESIGN 7.1): the api image and app, whose
    # NDJSON events route streams through a RESPONSE_STREAM function URL.
    # 330 s covers a 300 s stream, the drain and the connect. `image` names
    # the image it runs; every other function runs its own key's image. It
    # signs and verifies nothing (the events route takes a single-use token
    # from the store), so it holds no JWT_SECRET and does not require one.
    voice-relay = {
      command = ["api"], timeout = 330, memory = 512, reserved = 30, image = "api"
      env = {
        AWS_LWA_PORT                 = "8000"
        AWS_LWA_READINESS_CHECK_PATH = "/api/health"
        AWS_LWA_INVOKE_MODE          = "response_stream"
        VOICE_RELAY_ONLY             = "true"
        PARAMETER_PATH               = local.relay_parameter_path
      }
    }
    web = { command = null, timeout = 30, memory = 1024, reserved = 100, env = {} }
    worker = {
      command = ["lambda", "app.workers.entrypoints.lambda_worker.lambda_handler"], timeout = 120, memory = 1024, reserved = 20
      env     = { REQUIRE_JWT_SECRET = "true" }
    }
    worker-long = {
      command = ["lambda", "app.workers.entrypoints.lambda_worker.lambda_handler"], timeout = 900, memory = 1024, reserved = 15
      env     = { REQUIRE_JWT_SECRET = "true" }
    }
    # Run by the release before `live` moves (task 3.9); the only reader of the master secret.
    migrate = {
      command = ["lambda", "app.workers.entrypoints.migrate.lambda_handler"], timeout = 900, memory = 1024, reserved = null
      env     = { DB_SECRET_ARN = var.db_secret_arn }
    }
  }

  # Reserved concurrency (W-34): a flood on the public functions cannot take the
  # whole account pool (400 today, AWS keeps 100 unreserved) nor starve the
  # workers, and it bounds database connections (at most two per instance). The worker
  # caps cover the queue intake (waiting-person 10 + mail 2; scoring 5 + bulk 2
  # + data-duties 1) with headroom; migrate runs once per release.

  # Up to two connections per function instance (REL-D05): an instance serves
  # one request at a time, but a request may open one side session (the
  # pipeline-halt audit row commits on its own), and with one slot that side
  # session waited the 30 s pool timeout. The pool opens lazily, so most
  # instances still hold one. Kept small: there is no RDS Proxy (W-35). The
  # database closes a connection idle 5 minutes so it can pause. DB_IAM_USER
  # signs in with an IAM token; no password exists.
  # Spans and metrics carry no content (otel.py allowlist); NO_CONTENT holds any
  # third-party instrumentation to the same rule.
  otel_env = var.otel_exporter_otlp_endpoint == "" ? {} : {
    OTEL_EXPORTER_OTLP_ENDPOINT                        = var.otel_exporter_otlp_endpoint
    OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT = "NO_CONTENT"
  }
  env = merge(var.environment, {
    DB_IAM_USER             = "vivekium_app"
    PGSSLROOTCERT           = "/app/certs/rds-global-bundle.pem"
    DB_POOL_SIZE            = "2"
    DB_MAX_OVERFLOW         = "0"
    DB_POOL_RECYCLE_SECONDS = "240"
    DB_ENDPOINT             = var.db_endpoint
    DB_NAME                 = var.db_name
    TABLE_NAME              = element(split("/", var.table_arn), 1)
    QUEUE_URLS              = jsonencode({ for key, q in var.queues : key => q.url })
    PARAMETER_PATH          = var.parameter_path
  })

  # Queue key to the worker that consumes it. Every queue in var.queues must
  # be named here, or the plan fails on the lookup.
  consumer = {
    waiting-person = "worker"
    mail           = "worker"
    scoring        = "worker-long"
    bulk           = "worker-long"
    data-duties    = "worker-long"
  }

  url_domain = { for key, url in aws_lambda_function_url.this : key => trimsuffix(trimprefix(url.function_url, "https://"), "/") }
}

resource "aws_security_group" "functions" {
  name        = "${var.name_prefix}-functions"
  description = "Lambda functions: no inbound, all outbound through the NAT instance"
  vpc_id      = var.vpc_id

  egress {
    description = "Database, AWS endpoints and vendor APIs"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_cloudwatch_log_group" "this" {
  # checkov:skip=CKV_AWS_158: no customer-managed keys (idle cost rule); CloudWatch Logs encrypts at rest with its own key
  for_each          = local.functions
  name              = "/aws/lambda/${var.name_prefix}-${each.key}"
  retention_in_days = var.log_retention_days
}

resource "aws_lambda_function" "this" {
  # checkov:skip=CKV_AWS_115: migrate runs once per release and holds none; every other function is reserved (see the comment on local.functions)
  # checkov:skip=CKV_AWS_50: X-Ray is outside the workload boundary; logs carry the request id
  for_each = local.functions

  function_name = "${var.name_prefix}-${each.key}"
  role          = aws_iam_role.this[each.key].arn
  package_type  = "Image"
  image_uri     = var.images[try(each.value.image, each.key)].uri
  architectures = ["arm64"]
  memory_size   = each.value.memory
  timeout       = each.value.timeout
  publish       = true

  reserved_concurrent_executions = each.value.reserved

  dynamic "image_config" {
    for_each = each.value.command == null ? [] : [each.value.command]
    content {
      command = image_config.value
    }
  }

  environment {
    variables = merge(local.env, local.otel_env, each.value.env, { IMAGE_DIGEST = var.images[try(each.value.image, each.key)].digest })
  }

  vpc_config {
    subnet_ids         = var.subnet_ids
    security_group_ids = [aws_security_group.functions.id]
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.this[each.key].name
  }

  depends_on = [aws_iam_role_policy.this]
}

# The release moves `live` to a tested version; Terraform never does.
resource "aws_lambda_alias" "live" {
  for_each         = aws_lambda_function.this
  name             = "live"
  function_name    = each.value.function_name
  function_version = each.value.version

  lifecycle {
    ignore_changes = [function_version, routing_config]
  }
}

# Behind CloudFront only (AWS_IAM with origin access control). The relay's URL
# streams its response, so a 300 s NDJSON stream is not buffered to the end.
resource "aws_lambda_function_url" "this" {
  for_each           = { api = "BUFFERED", web = "BUFFERED", voice-relay = "RESPONSE_STREAM" }
  function_name      = aws_lambda_function.this[each.key].function_name
  qualifier          = aws_lambda_alias.live[each.key].name
  authorization_type = "AWS_IAM"
  invoke_mode        = each.value
}

# One message per invocation, so a task has the whole function timeout; the
# handler still reports partial batch failures, so a larger batch stays safe.
resource "aws_lambda_event_source_mapping" "worker" {
  for_each                = var.queues
  event_source_arn        = each.value.arn
  function_name           = aws_lambda_alias.live[local.consumer[each.key]].arn
  batch_size              = 1
  function_response_types = ["ReportBatchItemFailures"]

  scaling_config {
    maximum_concurrency = max(2, lookup(var.queue_concurrency, each.key, 2))
  }
}
