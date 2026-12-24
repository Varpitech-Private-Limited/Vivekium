# The one composition (DEVOPS_DELIVERY section 4). Each module is described in
# its own folder; this file only wires them together.

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

locals {
  name_prefix = "vivekium"
  # Built, not looked up: the release role may not list IAM policies, and bootstrap owns this name.
  workload_boundary_arn = "arn:${data.aws_partition.current.partition}:iam::${data.aws_caller_identity.current.account_id}:policy/vivekium-workload-boundary"
  # One repository holds both images; each runs by its own digest.
  repository   = "${data.aws_caller_identity.current.account_id}.dkr.ecr.${var.region}.amazonaws.com/${var.ecr_repository}"
  python_image = { uri = "${local.repository}@${var.python_image_digest}", digest = var.python_image_digest }
  node_image   = { uri = "${local.repository}@${var.node_image_digest}", digest = var.node_image_digest }
  app_origin   = "https://app.${var.domain}"
  domain_names = [
    var.domain,
    "www.${var.domain}",
    "app.${var.domain}",
    "demo.${var.domain}",
  ]
  # Vivekium's own staff. Not in domain_names: that list becomes the names on a
  # public certificate, and this host is not published anywhere.
  admin_host = "admin.${var.domain}"
}

module "network" {
  source      = "../modules/network"
  name_prefix = local.name_prefix
}

module "observability" {
  source            = "../modules/observability"
  name_prefix       = local.name_prefix
  alert_email       = var.alert_email
  function_names    = merge({ for k, f in module.functions.functions : k => f.name }, { webhooks = module.webhooks.function.name })
  queues            = module.queues.queues
  db_cluster_id     = module.database.cluster_id
  api_function_name = module.functions.functions["api"].name
  # Scoring logs the V-HINT review tokens; the alarms read the log group of the
  # worker that consumes the scoring queue.
  scoring_log_group_name = "/aws/lambda/${module.functions.functions[module.functions.queue_consumers["scoring"]].name}"
}

module "nat" {
  source      = "../modules/nat"
  name_prefix = local.name_prefix
  vpc_id      = module.network.vpc_id
  vpc_cidr    = module.network.vpc_cidr
  # Both zones: ap-south-1a had no t4g.nano capacity on 2026-12-09, and the
  # group then starts the replacement in ap-south-1b.
  public_subnet_ids        = module.network.public_subnet_ids
  private_route_table_ids  = module.network.private_route_table_ids
  alarm_topic_arn          = module.observability.alarm_topic_arn
  permissions_boundary_arn = local.workload_boundary_arn
  # Pinned 2026-12-11: a newer image must not roll the NAT during a release.
  ami_id = "ami-07509c0220a6594e1"
}

module "database" {
  source                    = "../modules/database"
  name_prefix               = local.name_prefix
  vpc_id                    = module.network.vpc_id
  subnet_ids                = module.network.private_subnet_ids
  client_security_group_ids = [module.functions.security_group_id, module.media_task.security_group_id]
}

module "tables" {
  source      = "../modules/tables"
  name_prefix = local.name_prefix
}

module "storage" {
  source      = "../modules/storage"
  name_prefix = local.name_prefix
  app_origin  = local.app_origin
  # A person waits on the check of a file they uploaded (task 3.7).
  upload_events_queue = module.queues.queues["waiting-person"]
}

module "queues" {
  source      = "../modules/queues"
  name_prefix = local.name_prefix
}

module "functions" {
  source                   = "../modules/functions"
  name_prefix              = local.name_prefix
  permissions_boundary_arn = local.workload_boundary_arn
  images                   = { api = local.python_image, worker = local.python_image, worker-long = local.python_image, migrate = local.python_image, web = local.node_image }
  # Without these the backend boots as `development`: interactive docs open and
  # development defaults on a public domain. Secrets are SecureString parameters
  # under parameter_path, typed by the owner and read at cold start (task 3.2).
  environment = merge(module.schedules.function_environment, {
    ENVIRONMENT  = "production"
    FRONTEND_URL = local.app_origin
    # Staff sign in here and only here (backend/app/core/admin_host.py).
    ADMIN_URL = "https://admin.${var.domain}"
    # The business site holds the sign-in page and calls the API here (V-51).
    CORS_ALLOWED_ORIGINS = "https://${var.domain}"
    # Google and Microsoft send a connecting company back here (register I-58).
    MAILBOX_OAUTH_REDIRECT_BASE = local.app_origin
    # The provider sign-in (register I-35); the migrate function seeds its row.
    OWNER_EMAIL = "manjunath@${var.domain}"
    # The bucket browsers upload to and every application file lives in (task 3.7).
    S3_BUCKET = module.storage.buckets["uploads"].name

    # Google Workspace SMTP relay first, Amazon SES only when Google certainly
    # did not accept a message (register I-60, docs/operations/EMAIL_DELIVERY.md).
    EMAIL_PROVIDER          = "google_smtp"
    EMAIL_FAILOVER_PROVIDER = "ses"
    # The SES failover; also names every SES send.
    SES_CONFIGURATION_SET          = module.mail.configuration_set_name
    SES_SNS_TOPIC_ARN              = module.mail.events_topic_arn
    PLATFORM_SENDER_EMAIL          = "contact@${var.domain}"
    PLATFORM_SECURITY_SENDER_EMAIL = "noreply@${var.domain}"

    # Spoken answers: the api presigns an Amazon Transcribe streaming WebSocket
    # the browser opens itself; audio never reaches the backend or a bucket.
    TRANSCRIBE_STREAMING_ENABLED = "true"
    TRANSCRIBE_REGION            = "ap-south-1"
    TRANSCRIBE_LANGUAGE_CODE     = "en-IN"
  })
  mail_resource_arns     = [module.mail.identity_arn, module.mail.configuration_set_arn]
  mail_from_addresses    = ["contact@${var.domain}", "noreply@${var.domain}"]
  parameter_path         = "/vivekium/production/"
  vpc_id                 = module.network.vpc_id
  subnet_ids             = module.network.private_subnet_ids
  queues                 = module.queues.queues
  table_arn              = module.tables.table_arn
  bucket_arns            = { for k in ["uploads", "media"] : k => module.storage.buckets[k].arn }
  db_cluster_resource_id = module.database.cluster_resource_id
  db_secret_arn          = module.database.master_user_secret_arn
  db_endpoint            = module.database.endpoint
  db_name                = module.database.database_name
  media_task = {
    cluster_arn         = module.media_task.cluster_arn
    task_definition_arn = module.media_task.task_definition_arn
    container_name      = module.media_task.container_name
    security_group_id   = module.media_task.security_group_id
    role_arns           = [module.media_task.task_role_arn, module.media_task.execution_role_arn]
  }
}

# Razorpay and inbound-mail webhooks: check, queue, answer; no database (task 3.10).
# The owner types RAZORPAY_WEBHOOK_SECRET and INBOUND_WEBHOOK_SECRET under its path.
module "webhooks" {
  source                   = "../modules/webhooks"
  name_prefix              = local.name_prefix
  permissions_boundary_arn = local.workload_boundary_arn
  image                    = local.python_image
  queue_key                = "waiting-person"
  queue                    = module.queues.queues["waiting-person"]
  parameter_path           = "/vivekium/production/webhooks/"
  environment              = { ENVIRONMENT = "production" }
}

module "media_task" {
  source                   = "../modules/media_task"
  name_prefix              = local.name_prefix
  permissions_boundary_arn = local.workload_boundary_arn
  image_uri                = local.python_image.uri
  # The task runs the same code as the workers, so it takes their settings and
  # their data access: without them it looked for a database on localhost.
  environment      = module.functions.environment
  data_policy_json = module.functions.data_policy_json
  vpc_id           = module.network.vpc_id
  subnet_ids       = module.network.private_subnet_ids
}

module "edge" {
  source = "../modules/edge"
  providers = {
    aws           = aws
    aws.us_east_1 = aws.us_east_1
  }
  name_prefix                     = local.name_prefix
  domain_names                    = local.domain_names
  unlisted_domain_names           = [local.admin_host]
  zone_id                         = aws_route53_zone.this.zone_id
  create_alias_records            = true
  attach_domain_names             = var.attach_domain_names
  api_function_url_domain         = module.functions.api_function_url_domain
  web_function_url_domain         = module.functions.web_function_url_domain
  api_function_name               = module.functions.functions["api"].name
  web_function_name               = module.functions.functions["web"].name
  webhooks_function_url_domain    = module.webhooks.function_url_domain
  webhooks_function_name          = module.webhooks.function.name
  voice_relay_function_url_domain = module.functions.voice_relay_function_url_domain
  voice_relay_function_name       = module.functions.functions["voice-relay"].name
  web_assets_bucket               = merge(module.storage.buckets["web_assets"], { id = module.storage.web_assets_bucket_id })
  web_assets_base_policy_json     = module.storage.web_assets_tls_policy_json
  firebase_auth_host              = var.firebase_auth_host
  permissions_boundary_arn        = local.workload_boundary_arn
  alert_email                     = var.alert_email
}

module "mail" {
  source      = "../modules/mail"
  name_prefix = local.name_prefix
  domain      = var.domain
  zone_id     = aws_route53_zone.this.zone_id

  events_webhook_url = "https://app.${var.domain}/api/v1/email-senders/events/ses"
}

module "schedules" {
  source                   = "../modules/schedules"
  name_prefix              = local.name_prefix
  permissions_boundary_arn = local.workload_boundary_arn
  target_queue_arn         = module.queues.queues["data-duties"].arn
  # The nightly sweeps run (task 3.8). Left at the phase 2 default they never did.
  enabled = true
  # The functions module names each role vivekium-wl-<function name>; reading
  # the name from its output also orders the grant after the role exists.
  client_role_names = [for k in ["api", "worker", "worker-long"] : "vivekium-wl-${module.functions.functions[k].name}"]
}
