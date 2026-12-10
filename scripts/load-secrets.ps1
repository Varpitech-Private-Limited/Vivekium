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

function New-RandomSecret {
    $bytes = New-Object byte[] 48
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    [Convert]::ToBase64String($bytes)
}

$envMap = Read-DotEnv (Join-Path $root '.env')
$web = Read-DotEnv (Join-Path $root 'frontend\.env.local')

foreach ($name in 'OPENAI_GPT_TERRA', 'OPENAI_GPT_LUNA', 'VOYAGE_CONTEXT_4', 'VOYAGE_RERANK_2_5',
    'FIREBASE_SERVICE_ACCOUNT_JSON', 'TAVILY_API_KEY', 'RAZORPAY_KEY_ID', 'RAZORPAY_KEY_SECRET') {
    if (-not $envMap[$name]) { "MISSING      $name (not in .env)"; continue }
    if ($envMap[$name].StartsWith('{')) { $null = $envMap[$name] | ConvertFrom-Json }
    Set-Secret $name $envMap[$name]
}

# Production gets its own values; the local ones are never reused.
foreach ($name in 'JWT_SECRET', 'LLM_KEY_ENCRYPTION_SECRET') { Set-Secret $name (New-RandomSecret) -KeepExisting }

foreach ($name in ($web.Keys | Where-Object { $_ -like 'NEXT_PUBLIC_FIREBASE_*' } | Sort-Object)) {
    if ($DryRun) { "would set    GitHub variable $name"; continue }
    & gh variable set $name --body $web[$name]
    "variable     $name"
}

if ($envMap['RAZORPAY_KEY_ID'] -like 'rzp_live_*') { 'Razorpay keys are LIVE: real money can move.' }
elseif ($envMap['RAZORPAY_KEY_ID']) { 'Razorpay keys are test keys: no real money moves.' }
