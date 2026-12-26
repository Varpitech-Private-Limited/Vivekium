# Owner-run, once: copies vendor secrets from .env into Parameter Store as
# /vivekium/production/<ENV NAME> (SecureString) and the public Firebase web
# config into GitHub repository variables. Never prints a value.
#   .\scripts\load-secrets.ps1 -DryRun    names only, writes nothing
#   .\scripts\load-secrets.ps1
param([switch]$DryRun)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$aws = @('--profile', 'vivekium-admin', '--region', 'ap-south-1')

function Read-DotEnv($path) {
    $map = @{}
    foreach ($line in [IO.File]::ReadAllLines($path)) {
        if ($line -match '^([A-Z0-9_]+)=(.*)$') {
            $name = $Matches[1]; $value = $Matches[2].Trim()
            if ($value -match '^"(.*)"$' -or $value -match "^'(.*)'$") { $value = $Matches[1] }
            if ($value) { $map[$name] = $value }
        }
    }
    $map
}

function Set-Secret($name, $value, [switch]$KeepExisting) {
    if ($DryRun) { "would write  /vivekium/production/$name"; return }
    $tmp = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
    try {
        # A file, not an argument: PowerShell 5.1 strips quotes from JSON arguments.
        [IO.File]::WriteAllText($tmp, $value)
        $extra = @(); if (-not $KeepExisting) { $extra = @('--overwrite') }
        $ErrorActionPreference = 'Continue'
        $out = & aws ssm put-parameter --name "/vivekium/production/$name" --type SecureString --value "file://$tmp" @extra @aws 2>&1
        if ($LASTEXITCODE -eq 0) { "written      $name" }
        elseif ($KeepExisting -and "$out" -match 'ParameterAlreadyExists') { "kept         $name" }
        else { "FAILED       $name : $out" }
    }
    finally { Remove-Item $tmp -Force -ErrorAction SilentlyContinue }
}

function New-RandomSecret($length = 48) {
    $bytes = New-Object byte[] $length
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    [Convert]::ToBase64String($bytes)
}

function Get-Secret($name) {
    $ErrorActionPreference = 'Continue'
    $out = & aws ssm get-parameter --name "/vivekium/production/$name" --with-decryption --query Parameter.Value --output text @aws 2>&1
    if ($LASTEXITCODE -eq 0) { return "$out".Trim() }
    # Any other failure must stop here: a fresh value would then differ between the two paths.
    if ("$out" -notmatch 'ParameterNotFound') { throw "cannot read $name : $out" }
}

$envMap = Read-DotEnv (Join-Path $root '.env')
$web = Read-DotEnv (Join-Path $root 'frontend\.env.local')

foreach ($name in 'OPENAI_GPT_TERRA', 'OPENAI_GPT_LUNA', 'OPENAI_GPT_SOL', 'VOYAGE_CONTEXT_4', 'VOYAGE_RERANK_2_5',
    'FIREBASE_SERVICE_ACCOUNT_JSON', 'TAVILY_API_KEY', 'RAZORPAY_KEY_ID', 'RAZORPAY_KEY_SECRET',
    'GOOGLE_OAUTH_CLIENT_ID', 'GOOGLE_OAUTH_CLIENT_SECRET', 'MICROSOFT_OAUTH_CLIENT_ID',
    'MICROSOFT_OAUTH_CLIENT_SECRET', 'GMAIL_PUBSUB_TOPIC', 'SARVAM_API_KEY') {
    if (-not $envMap[$name]) { "MISSING      $name (not in .env)"; continue }
    if ($envMap[$name].StartsWith('{')) { $null = $envMap[$name] | ConvertFrom-Json }
    Set-Secret $name $envMap[$name]
}

# Production gets its own values; the local ones are never reused.
foreach ($name in 'JWT_SECRET', 'LLM_KEY_ENCRYPTION_SECRET') { Set-Secret $name (New-RandomSecret) -KeepExisting }

# Seals stored mailbox refresh tokens: a Fernet key is 32 bytes, URL-safe base64.
Set-Secret 'MAILBOX_TOKEN_KEYS' (New-RandomSecret 32).Replace('+', '-').Replace('/', '_') -KeepExisting

# One value on two paths: the api puts it in the push URL, the webhook function checks it.
$token = if ($DryRun) { 'dry-run' } else { Get-Secret 'MAILBOX_WEBHOOK_TOKEN' }
if (-not $token) { $token = (New-RandomSecret).Replace('+', '-').Replace('/', '_') }
Set-Secret 'MAILBOX_WEBHOOK_TOKEN' $token -KeepExisting
Set-Secret 'webhooks/MAILBOX_WEBHOOK_TOKEN' $token

foreach ($name in ($web.Keys | Where-Object { $_ -like 'NEXT_PUBLIC_FIREBASE_*' } | Sort-Object)) {
    if ($DryRun) { "would set    GitHub variable $name"; continue }
    & gh variable set $name --body $web[$name]
    "variable     $name"
}

if ($envMap['RAZORPAY_KEY_ID'] -like 'rzp_live_*') { 'Razorpay keys are LIVE: real money can move.' }
elseif ($envMap['RAZORPAY_KEY_ID']) { 'Razorpay keys are test keys: no real money moves.' }
