# Owner-run: stores the Cal.com webhook secret in the local .env and in Parameter
# Store (/vivekium/production/CAL_WEBHOOK_SECRET, SecureString). Never prints it.
#   powershell -ExecutionPolicy Bypass -File .\scripts\set-cal-webhook-secret.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$envFile = Join-Path $root '.env'
$name = 'CAL_WEBHOOK_SECRET'
$parameter = "/vivekium/production/$name"
$aws = @('--profile', 'vivekium-admin', '--region', 'ap-south-1')
$utf8 = New-Object Text.UTF8Encoding $false

# Native commands report through $LASTEXITCODE, so their stderr must not stop the script.
$ErrorActionPreference = 'Continue'
git -C $root check-ignore -q .env
$ignored = $LASTEXITCODE -eq 0
$tracked = git -C $root ls-files -- .env
if (-not $ignored -or $tracked) { Write-Host 'STOPPED: .env is not gitignored. Nothing was written.'; exit 1 }
$null = & aws sts get-caller-identity @aws
if ($LASTEXITCODE -ne 0) {
    Write-Host 'STOPPED: not signed in to AWS. Run: aws sso login --profile vivekium-admin   then run this again. Nothing was written.'
    exit 1
}
$ErrorActionPreference = 'Stop'

$secure = Read-Host 'Cal.com webhook secret (press Enter to generate one)' -AsSecureString
$secret = (New-Object Net.NetworkCredential('', $secure)).Password.Trim()
$generated = -not $secret
$tmp = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
try {
    if ($generated) {
        $bytes = New-Object byte[] 32
        $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
        $rng.GetBytes($bytes); $rng.Dispose()
        $secret = -join ($bytes | ForEach-Object { $_.ToString('x2') })
    }
    elseif ($secret.Length -lt 16 -or $secret -match '[\s"''#$\\`]') {
        Write-Host 'STOPPED: use at least 16 characters, with no spaces, quotes, #, $, backslash or backtick. Nothing was written.'
        exit 1
    }

    # A short-lived file, not an argument: arguments are visible in the process list.
    [IO.File]::WriteAllText($tmp, $secret, $utf8)
    $ErrorActionPreference = 'Continue'
    $null = & aws ssm put-parameter --name $parameter --type SecureString --value "file://$tmp" --overwrite @aws
    $stored = $LASTEXITCODE -eq 0
    $ErrorActionPreference = 'Stop'
    if (-not $stored) { Write-Host "STOPPED: AWS refused $parameter. .env was not changed."; exit 1 }
    Write-Host "written  $parameter"

    $text = if (Test-Path $envFile) { [IO.File]::ReadAllText($envFile) } else { '' }
    $kept = [regex]::Replace($text, "(?m)^$name=[^\r\n]*(\r?\n|\z)", '')
    if ($kept -and -not $kept.EndsWith("`n")) { $kept += [Environment]::NewLine }
    [IO.File]::WriteAllText($envFile, "$kept$name=$secret" + [Environment]::NewLine, $utf8)
    Write-Host "written  .env ($name)"

    if ($generated) {
        Set-Clipboard -Value $secret
        Write-Host 'A new secret is on your clipboard. Paste it into the Secret field of the Cal.com webhook.'
        Write-Host 'Then clear the clipboard:  Set-Clipboard -Value " "   (and Win+V, Clear all, if clipboard history is on)'
    }
    else { Write-Host 'Use the same value in Cal.com. If you copied it, clear the clipboard:  Set-Clipboard -Value " "' }
}
finally {
    if (Test-Path $tmp) { Remove-Item $tmp -Force }
    Remove-Variable secret, secure, bytes, text, kept -ErrorAction SilentlyContinue
}
