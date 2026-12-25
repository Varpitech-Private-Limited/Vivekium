"""Properties of the new Terraform foundation that the design depends on.

The rebuild's cost and safety goals live in a handful of attribute values that
a later edit can flip without any plan looking wrong: a database that never
sleeps, a NAT gateway billing by the hour, a role without the boundary, a
secret generated into state. Each test below pins one of them, reading the
module source (DEVOPS_DELIVERY sections 4 and 9, CLOUD_WORKLOADS).
"""
from __future__ import annotations

import ast
import pathlib
import re

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
MODULES = REPO / "infra" / "modules"
PRODUCTION = REPO / "infra" / "production"
NEW_TREE = [MODULES, PRODUCTION, REPO / "infra" / "bootstrap"]


def _tf_files(roots=NEW_TREE):
    for root in roots:
        yield from sorted(root.rglob("*.tf"))


def _source(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def _module_source(name: str) -> str:
    folder = MODULES / name
    assert folder.is_dir(), f"infra/modules/{name} is missing"
    return "\n".join(_source(p) for p in sorted(folder.glob("*.tf")))


def _blocks(source: str, kind: str, type_: str):
    """Yield the body of each `kind "type_" "name" {...}` block, by brace matching."""
    for match in re.finditer(rf'{kind}\s+"{type_}"\s+"[^"]+"\s*\{{', source):
        depth, i = 1, match.end()
        while depth and i < len(source):
            depth += {"{": 1, "}": -1}.get(source[i], 0)
            i += 1
        yield source[match.end() : i - 1]


def _variable_default(source: str, name: str) -> str:
    match = re.search(rf'variable\s+"{name}"\s*\{{(.*?)\n\}}', source, re.S)
    assert match, f"variable {name} not declared"
    default = re.search(r"default\s*=\s*([^\n]+)", match.group(1))
    assert default, f"variable {name} has no default"
    return default.group(1).strip()


def test_every_module_is_wired_into_the_one_composition():
    composition = "\n".join(_source(p) for p in PRODUCTION.glob("*.tf"))
    for folder in sorted(p for p in MODULES.iterdir() if p.is_dir()):
        assert f'"../modules/{folder.name}"' in composition, f"{folder.name} is not used by infra/production"


def test_database_sleeps_when_idle_and_cannot_be_deleted_by_accident():
    source = _module_source("database")
    assert _variable_default(source, "min_capacity") == "0"
    assert int(_variable_default(source, "seconds_until_auto_pause")) <= 3600
    assert _variable_default(source, "deletion_protection") == "true"
    assert "manage_master_user_password" in source
    assert not re.search(r"publicly_accessible\s*=\s*true", source)


def test_no_hourly_network_charges():
    for path in _tf_files():
        source = _source(path)
        assert 'resource "aws_nat_gateway"' not in source, f"{path}: NAT gateway bills hourly; the design uses one NAT instance"
        for body in _blocks(source, "resource", "aws_vpc_endpoint"):
            assert re.search(r'vpc_endpoint_type\s*=\s*"Gateway"', body), f"{path}: interface endpoints bill hourly"


def test_five_queues_each_with_a_dead_letter_queue():
    source = _module_source("queues")
    default = re.search(r'variable\s+"queues"\s*\{(.*?)\n\}', source, re.S).group(1)
    names = set(re.findall(r'"?([a-z-]+)"?\s*=\s*\{\s*visibility_timeout_seconds', default))
    assert names == {"waiting-person", "scoring", "bulk", "mail", "data-duties"}
    assert "redrive_policy" in source


def test_live_alias_is_the_one_thing_terraform_does_not_own():
    ignores = []
    for path in _tf_files([MODULES, PRODUCTION]):
        for match in re.finditer(r"ignore_changes\s*=\s*\[([^\]]*)\]", _source(path)):
            ignores.append((path.relative_to(REPO).as_posix(), match.group(1)))
    assert ignores, "the live alias must ignore function_version"
    for where, fields in ignores:
        if where.startswith("infra/modules/database/"):
            # Aurora upgrades its own minor version; a pinned one would plan a rejected downgrade.
            assert fields.strip() == "engine_version", f"{where}: only engine_version may be ignored here"
            continue
        if where == "infra/modules/nat/main.tf":
            # W-33: each NAT instance the group launches takes the Elastic IP itself at boot.
            assert fields.strip() == "instance, network_interface, associate_with_private_ip", f"{where}: only the address binding may be ignored"
            continue
        assert "function_version" in fields, f"{where}: ignore_changes [{fields}] hides drift outside the live alias exception"
    assert all(
        where.startswith(("infra/modules/functions/", "infra/modules/webhooks/", "infra/modules/database/", "infra/modules/nat/"))
        for where, _ in ignores
    )


def test_every_workload_role_carries_the_boundary():
    for path in _tf_files([MODULES, PRODUCTION]):
        folder = "\n".join(_source(p) for p in path.parent.glob("*.tf"))
        for body in _blocks(_source(path), "resource", "aws_iam_role"):
            assert "permissions_boundary" in body, f"{path}: role without the workload boundary"
            name = re.search(r"^\s*name\s*=\s*([^\n]+)", body, re.M)
            assert name, f"{path}: workload role without a fixed name"
            value = name.group(1)
            local = re.fullmatch(r"local\.(\w+)", value.strip())
            if local:
                value = re.search(rf"^\s*{local.group(1)}\s*=\s*([^\n]+)", folder, re.M).group(1)
            assert "vivekium-wl-" in value, f"{path}: workload role names start vivekium-wl-"


@pytest.mark.parametrize("generator", ["random_password", "random_string", "tls_private_key"])
def test_no_secret_is_generated_into_state(generator):
    for path in _tf_files():
        assert f'resource "{generator}"' not in _source(path), f"{path}: a generated secret lands in Terraform state"


def test_mail_records_are_protected():
    dns = _source(PRODUCTION / "dns.tf")
    zone = next(_blocks(dns, "resource", "aws_route53_zone"))
    mx = next(_blocks(dns, "resource", "aws_route53_record"))
    assert "prevent_destroy = true" in zone and "prevent_destroy = true" in mx


def _module_call(source: str, name: str) -> str:
    match = re.search(rf'module\s+"{name}"\s*\{{(.*?)\n\}}', source, re.S)
    assert match, f"module {name} is not called"
    return match.group(1)


def test_the_worker_sends_mail_only_as_the_platform_identity():
    """Register I-20: SES only, through the configuration set. The worker may
    send as the mail module's identity and set, never as any identity."""
    iam = _source(MODULES / "functions" / "iam.tf")
    assert "configuration-set/*" not in iam
    # identity/* appears once: the sandbox recipient grant, pinned to the
    # platform senders by ses:FromAddress (EMAIL_DELIVERY_2026-12-14).
    assert iam.count("identity/*") == 1
    assert re.search(
        r'sid\s*=\s*"SandboxRecipients".*?identity/\*"\]\s*\n\s*condition\s*\{\s*\n'
        r'\s*test\s*=\s*"StringEquals"\s*\n\s*variable\s*=\s*"ses:FromAddress"\s*\n'
        r'\s*values\s*=\s*var\.mail_from_addresses',
        iam, re.S,
    )
    assert re.search(r'actions\s*=\s*\["ses:SendEmail", "ses:SendRawEmail"\]\s*\n\s*resources\s*=\s*var\.mail_resource_arns', iam)
    call = _module_call(_source(PRODUCTION / "main.tf"), "functions")
    assert "mail_resource_arns     = [module.mail.identity_arn, module.mail.configuration_set_arn]" in call
    assert 'mail_from_addresses    = ["contact@${var.domain}", "noreply@${var.domain}"]' in call
    assert "SES_CONFIGURATION_SET          = module.mail.configuration_set_name" in call
    assert 'EMAIL_PROVIDER          = "google_smtp"' in call
    assert 'EMAIL_FAILOVER_PROVIDER = "ses"' in call


def test_mail_events_reach_the_api_route_that_records_them():
    """They went to a queue nothing read, so no bounce was ever recorded."""
    mail = (MODULES / "mail" / "main.tf").read_text(encoding="utf-8")
    assert "sns_destination" in mail
    assert "kms_master_key_id = aws_kms_key.events.arn" in mail
    assert "aws_sqs_queue" not in mail and "aws_cloudwatch_event" not in mail
    call = (PRODUCTION / "main.tf").read_text(encoding="utf-8")
    assert "SES_SNS_TOPIC_ARN              = module.mail.events_topic_arn" in call
    assert "/api/v1/email-senders/events/ses" in call


def test_each_function_runs_the_image_of_its_runtime():
    """Phase 3 task 3.1: one Python image (api, workers, migrate) and one
    Node image (web), each promoted by its own digest."""
    composition = _source(PRODUCTION / "main.tf")
    images = re.search(r"images\s*=\s*\{([^}]*)\}", _module_call(composition, "functions"))
    assert images, "the functions module takes one image per function"
    pairs = dict(re.findall(r"([\w-]+)\s*=\s*local\.(\w+)", images.group(1)))
    assert pairs == {
        "api": "python_image", "worker": "python_image", "worker-long": "python_image",
        "migrate": "python_image", "web": "node_image",
    }


def test_only_the_http_functions_start_the_web_adapter_in_the_python_image():
    """backend/lambda-adapter-gate.sh starts the adapter where AWS_LWA_PORT is
    set; on the worker it would take the runtime away from awslambdaric. The
    api and the Sarvam relay (the api app, streaming) serve HTTP."""
    source = _module_source("functions")
    assert len(re.findall(r"AWS_LWA_PORT\s*=", source)) == 2
    api = re.search(r"\n\s*api\s*=\s*\{(.*?)\n\s*\}", source, re.S)
    assert api and "AWS_LWA_PORT" in api.group(1)
    relay = re.search(r"\n\s*voice-relay\s*=\s*\{(.*?)\n    \}", source, re.S)
    assert relay and "AWS_LWA_PORT" in relay.group(1)


def test_the_sarvam_relay_streams_from_the_api_image_behind_cloudfront():
    """AI_INTERVIEW_DESIGN 7.1: the relay runs the api image and app, streams its
    NDJSON through a RESPONSE_STREAM URL behind origin access control, holds
    only its parameters and the relay store (no database, bucket, model,
    queue or Transcribe grant) and serves only the relay routes, and CloudFront sends only
    GET /api/voice-relay/* to it, before the /api/* behaviour."""
    functions = _module_source("functions")
    relay = re.search(r"\n\s*voice-relay\s*=\s*\{(.*?)\n    \}", functions, re.S).group(1)
    assert 'command = ["api"], timeout = 330, memory = 512, reserved = 30, image = "api"' in relay
    assert 'AWS_LWA_INVOKE_MODE          = "response_stream"' in relay
    assert 'VOICE_RELAY_ONLY             = "true"' in relay
    assert functions.count('VOICE_RELAY_ONLY             = "true"') == 1
    assert "var.images[try(each.value.image, each.key)].uri" in functions
    assert 'voice-relay = "RESPONSE_STREAM"' in functions
    assert 'authorization_type = "AWS_IAM"' in functions
    iam = _source(MODULES / "functions" / "iam.tf")
    assert 'contains(["api", "worker", "worker-long"], each.key) ? data.aws_iam_policy_document.data.json' in iam
    assert 'each.key == "voice-relay" ? data.aws_iam_policy_document.relay.json' in iam
    start = iam.index('data "aws_iam_policy_document" "relay"')
    narrow = iam[start: iam.index('data "aws_iam_policy_document"', start + 1)]
    granted = set(re.findall(r'"((?:\w|-)+:\w+)"', "".join(re.findall(r"actions\s*=\s*\[(.*?)\]", narrow, re.S))))
    assert granted == {
        "ssm:GetParametersByPath", "dynamodb:DeleteItem", "dynamodb:GetItem",
        "dynamodb:PutItem", "dynamodb:Query", "dynamodb:UpdateItem",
    }, granted
    # Its own parameter path and its own key namespaces, not the platform's.
    assert "parameter${local.relay_parameter_path}" in narrow and "var.parameter_path" not in narrow
    assert 'variable = "dynamodb:LeadingKeys"' in narrow and "values   = local.relay_key_prefixes" in narrow
    assert "PARAMETER_PATH               = local.relay_parameter_path" in relay
    assert "REQUIRE_JWT_SECRET" not in relay
    assert 'each.key == "api" ? data.aws_iam_policy_document.voice_stream.json' in iam

    edge = _source(MODULES / "edge" / "distribution.tf")
    assert '"voice-relay" = var.voice_relay_function_url_domain' in edge
    assert '"voice-relay" = var.voice_relay_function_name' in edge
    relay_at = edge.index('path_pattern               = "/api/voice-relay/*"')
    assert relay_at < edge.index('path_pattern               = "/api/*"')
    behaviour = edge[relay_at: edge.index("ordered_cache_behavior", relay_at)]
    assert 'target_origin_id           = "voice-relay"' in behaviour
    assert 'allowed_methods            = ["GET", "HEAD"]' in behaviour
    assert "cache_policy_id            = data.aws_cloudfront_cache_policy.disabled.id" in behaviour
    assert "all_except_host.id" in behaviour
    assert "body_hash" not in behaviour
    call = _module_call(_source(PRODUCTION / "main.tf"), "edge")
    assert "voice_relay_function_url_domain = module.functions.voice_relay_function_url_domain" in call


def test_only_the_migration_function_reads_the_master_secret():
    """Task 3.3: the applications sign in as an IAM user; the master secret is
    granted to the migrate function alone, and no application env carries it."""
    iam = _source(MODULES / "functions" / "iam.tf")
    assert iam.count("secretsmanager:GetSecretValue") == 1
    assert re.search(r'each\.key == "migrate" \? data\.aws_iam_policy_document\.migrate\.json', iam)
    main = _source(MODULES / "functions" / "main.tf")
    shared_env = re.search(r"env = merge\(var\.environment, \{(.*?)\}\)", main, re.S).group(1)
    assert "DB_SECRET_ARN" not in shared_env
    assert 'DB_IAM_USER             = "vivekium_app"' in shared_env
    # REL-D05: two, so one in-request side session does not wait 30 s; kept small (W-35).
    assert 'DB_POOL_SIZE            = "2"' in shared_env and 'DB_MAX_OVERFLOW         = "0"' in shared_env


def test_the_database_closes_idle_connections_so_it_can_pause():
    """Task 3.3: warm functions must not hold the database awake."""
    db = _source(MODULES / "database" / "main.tf")
    assert re.search(r'name\s*=\s*"idle_session_timeout"\s+value\s*=\s*"300000"', db)
    assert re.search(r"db_cluster_parameter_group_name\s*=\s*aws_rds_cluster_parameter_group\.this\.name", db)


def test_the_release_migrates_after_apply_and_before_live_moves():
    """Task 3.9: the migration function runs on the new version, and a failure
    stops the release before any smoke test or alias move."""
    release = (REPO / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    steps = re.findall(r"^      - name: (.+)$", release, re.M)
    order = [steps.index(n) for n in (
        "Apply the reviewed plan",
        "Migrate the database",
        "Smoke test the new versions directly",
        "Move live to the new versions",
    )]
    assert order == sorted(order)
    migrate = release.split("- name: Migrate the database", 1)[1].split("- name:", 1)[0]
    assert "FunctionError" in migrate and "exit 1" in migrate


def test_google_domain_verification_survives_delegation():
    dns = _source(PRODUCTION / "dns.tf")
    block = dns.split('resource "aws_route53_record" "google_verification" {', 1)[1].split("\n}", 1)[0]
    name = re.search(r'^\s*name\s*=\s*"([^"]+)"', block, re.M).group(1)
    records = re.search(r'^\s*records\s*=\s*\["([^"]+)"\]', block, re.M).group(1)
    assert name == "23v3mhqw52er.${var.domain}"
    assert records == "gv-e36zvhuoxfype4.dv.googlehosted.com"


def test_nat_leaves_ap_south_1a_and_domain_names_are_optional():
    """2026-12-09: no t4g.nano in ap-south-1a, and the old holder kept the four names.
    W-33: the self-replacing group spans both zones, so a capacity failure in one
    zone starts the replacement in the other."""
    main = (PRODUCTION / "main.tf").read_text(encoding="utf-8")
    assert "public_subnet_ids        = module.network.public_subnet_ids" in main
    assert "vpc_zone_identifier = var.public_subnet_ids" in (REPO / "infra" / "modules" / "nat" / "main.tf").read_text(encoding="utf-8")
    edge = (REPO / "infra" / "modules" / "edge" / "distribution.tf").read_text(encoding="utf-8")
    assert "aliases             = var.attach_domain_names ? local.hosts : []" in edge
    variables = (PRODUCTION / "variables.tf").read_text(encoding="utf-8")
    block = variables.split('variable "attach_domain_names" {', 1)[1].split("\n}", 1)[0]
    assert "default     = true" in block


def test_the_hosts_are_cloudfront_aliases_not_squarespace_copies():
    """2026-12-10: the owner delegated the domain; a release must not restore Squarespace."""
    dns = (PRODUCTION / "dns.tf").read_text(encoding="utf-8")
    assert "ext-sq.squarespace.com" not in dns and "198.185.159" not in dns
    # The interim Squarespace records left the state in 2026-12 (their `removed` blocks
    # are gone); they must not be declared again.
    assert 'resource "aws_route53_record" "apex_web"' not in dns and 'resource "aws_route53_record" "www_web"' not in dns
    main = (PRODUCTION / "main.tf").read_text(encoding="utf-8")
    assert re.search(r"create_alias_records\s*=\s*true", main)


def test_the_nat_swaps_before_installing_and_a_new_script_means_a_new_instance():
    """2026-12-10: dnf hung on 412 MB and the instance never forwarded."""
    script = (REPO / "infra" / "modules" / "nat" / "user_data.sh.tftpl").read_text(encoding="utf-8")
    assert script.index("swapon /swapfile") < script.index("dnf install")
    assert '[ "$installed" = 1 ]' in script
    nat = (REPO / "infra" / "modules" / "nat" / "main.tf").read_text(encoding="utf-8")
    # W-33: a new script is a new launch template version, rolled out by instance refresh.
    assert "version = aws_launch_template.this.latest_version" in nat and "instance_refresh {" in nat
    production = (PRODUCTION / "main.tf").read_text(encoding="utf-8")
    assert re.search(r'module "nat".*?ami_id\s*=\s*"ami-[0-9a-f]+"', production, re.S), "production pins the NAT image"


def test_the_parameter_path_is_granted_as_the_loader_asks_for_it():
    """The loader calls GetParametersByPath with the trailing slash."""
    iam = (REPO / "infra" / "modules" / "functions" / "iam.tf").read_text(encoding="utf-8")
    assert iam.count('parameter${var.parameter_path}",') == 2  # api and workers, migrate
    assert iam.count('parameter${local.relay_parameter_path}",') == 1
    assert iam.count('sid     = "OwnParameters"') == 3
    assert 'relay_parameter_path = "${var.parameter_path}voice-relay/"' in iam
    main = (PRODUCTION / "main.tf").read_text(encoding="utf-8")
    assert re.search(r'parameter_path\s+= "/vivekium/production/"', main)


def test_no_function_may_read_its_parameter_path_recursively():
    """The loader reads one level; a recursive read of /vivekium/production/
    would return the webhooks' and the relay's parameters too."""
    iam = _source(MODULES / "functions" / "iam.tf")
    base = iam[iam.index('data "aws_iam_policy_document" "base"'): iam.index('data "aws_iam_policy_document" "data"')]
    deny = re.search(r'sid\s*=\s*"NoRecursiveParameters"(.*?)\n  \}', base, re.S).group(1)
    assert 'effect    = "Deny"' in deny and '"ssm:GetParametersByPath"' in deny
    assert 'variable = "ssm:Recursive"' in deny and 'values   = ["true"]' in deny
    config = _source(REPO / "backend" / "app" / "core" / "config.py")
    assert "Path=path, WithDecryption=True, Recursive=False" in config


def test_the_relay_key_prefixes_cover_every_key_the_relay_uses():
    """dynamodb:LeadingKeys on the relay role: a new relay key outside these
    prefixes would be refused live, so the prefixes are checked against the code."""
    import fnmatch

    from app.services import voice_relay

    iam = _source(MODULES / "functions" / "iam.tf")
    prefixes = re.findall(r'"([^"]+)"', re.search(r"relay_key_prefixes = \[(.*?)\]", iam).group(1))
    keys = [
        voice_relay._session_pk("s"), voice_relay._audio_pk("s"), voice_relay._open_pk("c", "u"),
        voice_relay._COOLDOWN_KEY, f"{voice_relay._PREFIX}:failures:1", f"{voice_relay._PREFIX}:failed:1",
        voice_relay.used_key("c", 1), voice_relay.failed_key("c", 1), voice_relay.uncertain_key("c", 1),
        "ratelimit:voice_relay_events:ip:203.0.113.9",
    ]
    for key in keys:
        assert any(fnmatch.fnmatchcase(key, p) for p in prefixes), key
    assert not any(fnmatch.fnmatchcase("ratelimit:login:ip:203.0.113.9", p) for p in prefixes)
    # The two strings the rate-limit key is built from.
    assert '"voice_relay_events"' in _source(REPO / "backend" / "app" / "api" / "voice_relay.py")
    assert 'f"ratelimit:{bucket}:{identifier}"' in _source(REPO / "backend" / "app" / "services" / "rate_limit.py")
    relay_source = _source(REPO / "backend" / "app" / "services" / "voice_relay.py")
    assert set(re.findall(r'f"(voice:\w+):', relay_source)) == {"voice:used", "voice:failed", "voice:uncertain"}


def test_every_queue_has_one_worker_whose_timeout_fits_it():
    """Rebuild 3.5: each queue is consumed by one worker, with partial batch
    failures reported, and an SQS event source refuses a function whose timeout
    exceeds the queue's visibility timeout."""
    queues = _module_source("queues")
    default = re.search(r'variable\s+"queues"\s*\{(.*?)\n\}', queues, re.S).group(1)
    visibility = {
        name: int(seconds)
        for name, seconds in re.findall(r'"?([a-z-]+)"?\s*=\s*\{\s*visibility_timeout_seconds\s*=\s*(\d+)', default)
    }
    functions = _module_source("functions")
    consumer = dict(re.findall(
        r'^\s*([a-z-]+)\s*=\s*"(worker(?:-long)?)"\s*$',
        re.search(r"consumer\s*=\s*\{(.*?)\}", functions, re.S).group(1),
        re.M,
    ))
    assert set(consumer) == set(visibility)
    timeouts = {
        name: int(seconds)
        for name, seconds in re.findall(
            r'^\s*(worker(?:-long)?)\s*=\s*\{\s*command\s*=\s*\[[^\]]*\],\s*timeout\s*=\s*(\d+)',
            functions,
            re.M,
        )
    }
    assert set(timeouts) == {"worker", "worker-long"}
    for queue, worker in consumer.items():
        assert timeouts[worker] <= visibility[queue], (queue, worker)
    [mapping] = list(_blocks(functions, "resource", "aws_lambda_event_source_mapping"))
    assert 'function_response_types = ["ReportBatchItemFailures"]' in mapping
    assert "local.consumer[each.key]" in mapping


# What the code asks AWS for against what the deployment gives it (audit of
# 2026-12-11): none of these showed in CI or in a health check.

APP = REPO / "backend" / "app"
_PRODUCTION = REPO / "infra" / "production" / "main.tf"


def _boto_services() -> set[str]:
    found = set()
    for path in APP.rglob("*.py"):
        if "scripts" in path.parts:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "client"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "boto3"
                and node.args
                and isinstance(node.args[0], ast.Constant)
            ):
                found.add(node.args[0].value)
    return found


def test_the_application_invokes_no_other_function():
    """The job description and company research writers invoked two Lambdas
    that exist only in the retired pilot, so both buttons answered 503."""
    assert "lambda" not in _boto_services()


def test_every_aws_service_the_code_calls_is_granted_somewhere():
    granted = "".join(_source(p) for p in MODULES.rglob("*.tf"))
    # IAM prefixes where they differ from the boto3 client name.
    prefix = {"sesv2": "ses", "rds": "rds-db"}
    missing = {
        service for service in _boto_services()
        if not re.search(rf'"{prefix.get(service, service)}:', granted)
    }
    assert not missing, missing


def test_only_the_api_may_open_a_transcribe_stream_and_nothing_runs_a_batch_job():
    """Spoken answers stream from the browser over a WebSocket the api presigns;
    batch transcription (StartTranscriptionJob) is removed from the product."""
    iam = _source(MODULES / "functions" / "iam.tf")
    (voice,) = [b for b in _blocks(iam, "data", "aws_iam_policy_document") if "transcribe:" in b]
    assert '"transcribe:StartStreamTranscriptionWebSocket"' in voice
    assert 'each.key == "api" ? data.aws_iam_policy_document.voice_stream.json' in iam
    for path in (MODULES, PRODUCTION):
        for tf in path.rglob("*.tf"):
            text = _source(tf)
            assert "transcribe:StartTranscriptionJob" not in text, tf
            assert "transcribe:GetTranscriptionJob" not in text, tf
    call = _module_call(_source(PRODUCTION / "main.tf"), "functions")
    assert 'TRANSCRIBE_STREAMING_ENABLED = "true"' in call
    assert 'TRANSCRIBE_REGION            = var.region' in call
    assert 'TRANSCRIBE_LANGUAGE_CODE     = "en-IN"' in call
    assert "TRANSCRIBE_BUCKET" not in call and "TRANSCRIBE_ENABLED " not in call


def test_a_voice_stream_cap_pages_and_transcribe_spend_has_its_own_budget():
    observability = _module_source("observability")
    (metric_filter,) = [
        b for b in _blocks(observability, "resource", "aws_cloudwatch_log_metric_filter")
        if "voice_stream_limit_hit" in b
    ]
    assert 'var.function_names["api"]' in metric_filter
    assert any(
        "VoiceStreamLimitHit" in b or "voice_stream_limit_hit" in b
        for b in _blocks(observability, "resource", "aws_cloudwatch_metric_alarm")
    )
    # A fallback from Sarvam to Transcribe, from the relay or the browser, alarms.
    (fallback,) = [
        b for b in _blocks(observability, "resource", "aws_cloudwatch_log_metric_filter")
        if "voice_provider_fallback" in b
    ]
    assert 'toset(["api", "voice-relay"])' in fallback and "VoiceProviderFallback" in fallback
    assert any(
        "VoiceProviderFallback" in b for b in _blocks(observability, "resource", "aws_cloudwatch_metric_alarm")
    )
    budget = _source(PRODUCTION / "budget.tf")
    (transcribe,) = [b for b in _blocks(budget, "resource", "aws_budgets_budget") if "Amazon Transcribe" in b]
    assert "var.transcribe_monthly_budget_usd" in transcribe
    assert "subscriber_email_addresses = [var.alert_email]" in transcribe
    assert _variable_default(_source(PRODUCTION / "variables.tf"), "transcribe_monthly_budget_usd") == "10"


def test_the_nightly_sweeps_are_switched_on():
    """All twenty rules sat DISABLED at the module's phase 2 default."""
    call = _module_call(_source(_PRODUCTION), "schedules")
    assert re.search(r"^\s*enabled\s*=\s*true\s*$", call, re.M)


def test_the_registry_expires_the_prefixes_the_release_really_uses():
    """S6: the rule once named `sha-`, which no tag starts with, so nothing expired."""
    registry = _source(REPO / "infra" / "bootstrap" / "registry.tf")
    release = (REPO / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert 'tag="${1}-sha-' in release, "release.yml no longer tags <image>-sha-<12>"
    for prefix in ('"python-sha-"', '"node-sha-"'):
        assert re.search(rf"tagPrefixList\s*=\s*\[{prefix}\].*countNumber\s*=\s*30", registry)
    assert '["sha-"]' not in registry


def test_the_api_and_web_functions_alarm_on_http_5xx_at_the_live_alias():
    """S7: a broken API answers 500 as a normal response, which `Errors` never counts."""
    alarms = _module_source("observability")
    (alarm,) = _blocks(alarms, "resource", "aws_cloudwatch_metric_alarm\" \"url_5xx") if False else [
        b for b in _blocks(alarms, "resource", "aws_cloudwatch_metric_alarm") if "Url5xxCount" in b
    ]
    assert '["api", "web"]' in alarm and ":live" in alarm and "ALARM_RUNBOOK.md" in alarm


def test_python_dependencies_are_locked_with_hashes_and_the_image_carries_no_test_tools():
    """S1, S2: the same commit must install the same packages, and pytest, mypy and
    hypothesis do not belong in the production image."""
    backend = REPO / "backend"
    lock = (backend / "requirements.txt").read_text(encoding="utf-8")
    assert "--hash=sha256:" in lock and "uv pip compile" in lock
    names = {m.group(1).lower() for m in re.finditer(r"^([A-Za-z0-9_.-]+)==", lock, re.M)}
    assert not names & {"pytest", "mypy", "hypothesis", "moto", "pytest-asyncio", "pytest-cov"}
    dev = (backend / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "pytest==" in dev and "mypy==" in dev and "fastapi==" in dev
    assert "requirements.txt" in (backend / "Dockerfile").read_text(encoding="utf-8")


def test_base_images_are_pinned_by_digest_and_node_is_a_supported_release():
    """S4: Node 20 has had no security fixes since 2026-04-30, and `npm ci` must not fall back to `npm install`."""
    for name in ("backend", "frontend"):
        froms = re.findall(r"^FROM (\S+)", (REPO / name / "Dockerfile").read_text(encoding="utf-8"), re.M)
        assert froms and all(re.search(r"@sha256:[0-9a-f]{64}$", f) for f in froms), (name, froms)
    frontend = (REPO / "frontend" / "Dockerfile").read_text(encoding="utf-8")
    assert "node:24-slim" in frontend and "npm install" not in frontend


def test_the_release_role_cannot_delete_the_database_or_a_backup():
    """W-40: the only deletion left is the temporary release-<sha> snapshot."""
    roles = _source(REPO / "infra" / "bootstrap" / "roles.tf")
    guard = re.search(r'data "aws_iam_policy_document" "release_guardrails" \{(.*)\n\}', roles, re.S).group(1)
    for action in ("rds:DeleteDBCluster", "rds:DeleteDBInstance", "rds:DeleteDBClusterAutomatedBackup",
                   "rds:DeleteDBSnapshot", "backup:DeleteRecoveryPoint", "dynamodb:DeleteBackup"):
        assert f'"{action}"' in guard, action
    snap = re.search(r'sid\s*=\s*"OnlyTemporaryReleaseSnapshotsMayBeDeleted"(.*?)\n  \}', guard, re.S).group(1)
    assert '"rds:DeleteDBClusterSnapshot"' in snap and "cluster-snapshot:release-*" in snap and "not_resources" in snap
    release = (REPO / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert 'snapshot="release-${GITHUB_SHA::12}"' in release, "release.yml no longer names its snapshots release-<sha>"


def test_the_release_role_cannot_hand_out_lasting_or_outside_access():
    """SECURITY_HARDENING_2026-12-25: no trust rewrite, no public function URL,
    no invoke permission but CloudFront's, no data bucket policy or ACL write."""
    roles = _source(REPO / "infra" / "bootstrap" / "roles.tf")
    guard = re.search(r'data "aws_iam_policy_document" "release_guardrails" \{(.*)\n\}', roles, re.S).group(1)

    def deny(sid: str) -> str:
        body = re.search(rf'sid\s*=\s*"{sid}"(.*?)\n  \}}', guard, re.S).group(1)
        assert 'effect    = "Deny"' in body or 'effect = "Deny"' in body, sid
        return body

    assert '"iam:UpdateAssumeRolePolicy"' in deny("NoTrustPolicyChanges")
    assert '"iam:UpdateAssumeRolePolicy"' not in re.search(
        r'data "aws_iam_policy_document" "release_iam" \{(.*?)\n\}', roles, re.S).group(1)
    public = deny("NoPublicFunctionUrls")
    assert all(f'"lambda:{a}"' in public for a in ("AddPermission", "CreateFunctionUrlConfig", "UpdateFunctionUrlConfig"))
    assert 'variable = "lambda:FunctionUrlAuthType"' in public and '["NONE"]' in public
    invoke = deny("OnlyCloudFrontMayInvoke")
    assert 'test     = "StringNotEquals"' in invoke and 'variable = "lambda:Principal"' in invoke
    assert 'values   = ["cloudfront.amazonaws.com"]' in invoke
    # Every invoke permission the release applies is CloudFront's.
    edge = _source(MODULES / "edge" / "distribution.tf")
    principals = re.findall(r'\bprincipal\s+=\s+"([^"]+)"', "\n".join(_source(f) for f in _tf_files([MODULES, PRODUCTION])))
    assert principals and set(principals) == {"cloudfront.amazonaws.com"}, principals
    assert edge.count('resource "aws_lambda_permission"') == 2
    data = deny("DataBucketAccessIsNotAReleaseResource")
    for action in ("PutBucketPolicy", "DeleteBucketPolicy", "PutBucketPublicAccessBlock", "PutBucketOwnershipControls"):
        assert f'"s3:{action}"' in data, action
    acls = deny("NoAcls")
    assert '["s3:PutBucketAcl", "s3:PutObjectAcl", "s3:PutObjectVersionAcl"]' in acls and 'resources = ["*"]' in acls
    state = re.search(r'sid\s*=\s*"StateBucketIsNotAReleaseResource"(.*?)\n  \}', guard, re.S).group(1)
    assert set(re.findall(r'"(s3:\w+)"', state)) == {
        "s3:DeleteBucket", "s3:DeleteBucketPolicy", "s3:PutBucketAcl", "s3:PutBucketOwnershipControls",
        "s3:PutBucketPolicy", "s3:PutBucketPublicAccessBlock", "s3:PutBucketVersioning",
        "s3:PutEncryptionConfiguration", "s3:PutLifecycleConfiguration",
    }
    # Nothing the release applies or runs writes an ACL.
    for path in [*_tf_files([MODULES, PRODUCTION]), *(REPO / ".github" / "workflows").glob("*.yml"),
                 *(REPO / "scripts" / "release").glob("*.sh"), REPO / "scripts" / "release" / "move_live.py"]:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\bacl\s*=|--acl\b|put-(bucket|object)-acl|access_control_policy", text), path
        assert "object_ownership" not in text or 'object_ownership = "BucketOwnerEnforced"' in text, path
    assert "vivekium-uploads-*" in data and "vivekium-media-*" in data
    grants = deny("NoResourcePolicyGrants")
    for action in ("dynamodb:PutResourcePolicy", "dynamodb:DeleteResourcePolicy", "secretsmanager:PutResourcePolicy",
                   "secretsmanager:DeleteResourcePolicy", "sqs:AddPermission", "kms:PutKeyPolicy",
                   "sns:AddPermission", "ses:PutIdentityPolicy", "ses:CreateEmailIdentityPolicy",
                   "ses:UpdateEmailIdentityPolicy", "ecr:SetRepositoryPolicy", "ecr:PutRegistryPolicy",
                   "events:PutPermission", "backup:PutBackupVaultAccessPolicy", "lambda:AddLayerVersionPermission",
                   "logs:PutDestinationPolicy", "ssm:PutResourcePolicy", "ssm:ModifyDocumentPermission"):
        assert f'"{action}"' in grants, action
    assert 'resources = ["*"]' in grants and "condition" not in grants
    key_grants = deny("NoDirectKeyGrants")
    assert '"kms:CreateGrant"' in key_grants and 'test     = "BoolIfExists"' in key_grants
    assert 'variable = "kms:GrantIsForAWSResource"' in key_grants and '["false"]' in key_grants
    # The resources these would break are not in the modules today.
    modules = "\n".join(_source(f) for f in _tf_files([MODULES, PRODUCTION]))
    for kind in ("aws_dynamodb_resource_policy", "aws_secretsmanager_secret_policy", "aws_kms_grant",
                 "aws_ecr_repository_policy", "aws_ecr_registry_policy", "aws_cloudwatch_event_permission",
                 "aws_cloudwatch_event_bus_policy", "aws_backup_vault_policy", "aws_lambda_layer_version_permission",
                 "aws_cloudwatch_log_destination_policy", "aws_ssm_resource_policy", "aws_ses_identity_policy",
                 "aws_sesv2_email_identity_policy"):
        assert f'resource "{kind}"' not in modules, kind
    assert "APPLIED BY THE ADMINISTRATOR ONLY" in roles
    # What IAM cannot condition on, the release plan guard refuses.
    guard_plan = _source(REPO / "scripts" / "release" / "guard_plan.py")
    assert "def access_violations(" in guard_plan and "access = access_violations(plan)" in guard_plan


def test_guardduty_and_config_are_in_bootstrap_and_the_release_cannot_stop_them():
    """W-36: smallest settings, daily Config recording, MEDIUM findings mailed."""
    detection = _source(REPO / "infra" / "bootstrap" / "detection.tf")
    assert 'resource "aws_guardduty_detector"' in detection and "enable                       = true" in detection
    assert 'recording_frequency = "DAILY"' in detection and "all_supported = false" in detection
    assert 'numeric = [">=", 4]' in detection
    roles = _source(REPO / "infra" / "bootstrap" / "roles.tf")
    assert re.search(r'"NoSecurityServiceTampering".*?"guardduty:\*", "config:\*"', roles, re.S)


def test_public_and_worker_functions_hold_reserved_concurrency():
    """W-34: no WAF, so a flood is bounded by reservation (the account pool is 400,
    AWS keeps 100 unreserved) and the budget warns at 50 and 80 percent."""
    main = _source(MODULES / "functions" / "main.tf")
    values = dict(re.findall(r'\b(api|web|worker|worker-long|migrate|voice-relay)\s*=\s*\{[^{}]*?reserved = (\d+|null)', main))
    assert values == {
        "api": "100", "web": "100", "worker": "20", "worker-long": "15", "migrate": "null",
        "voice-relay": "30",
    }, values
    assert sum(int(v) for v in values.values() if v != "null") <= 300
    assert "reserved_concurrent_executions = each.value.reserved" in main
    budget = _source(PRODUCTION / "budget.tf")
    assert "threshold = 50" in budget and "threshold = 80" in budget


def test_only_abandoned_uploads_expire_by_age():
    """INF-10: kept candidate data leaves with its job (V-30), not by a timer."""
    storage = _source(MODULES / "storage" / "main.tf")
    assert 'prefix = rule.value' in storage and '"assessment-raw/"' in storage
    assert '"project-intake/"' in storage
    # incoming/, assessment-raw/ and project-intake/: files nothing was kept from.
    assert storage.count("expiration {\n        days") == 3
