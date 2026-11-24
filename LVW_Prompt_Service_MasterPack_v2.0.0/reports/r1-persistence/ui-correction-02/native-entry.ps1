param(
    [Parameter(Mandatory=$true)][string]$Pack,
    [Parameter(Mandatory=$true)][string]$StableRoot,
    [Parameter(Mandatory=$true)][string]$ScratchRoot,
    [Parameter(Mandatory=$true)][ValidateRange(18765,18785)][int]$Port
)
# SOURCE ONLY until bound with these exact arguments in the finite root ACK.
# No visible window/browser, model startup, profile, permanent configuration,
# file deletion or process termination is performed by this entry adapter.
$ErrorActionPreference = 'Stop'
foreach ($PathValue in @($Pack, $StableRoot, $ScratchRoot)) {
    if ($PathValue -notmatch '^[A-Za-z]:\\' -or $PathValue.Contains('"')) {
        throw 'Expected a presealed local Windows drive path'
    }
}
$Batch = Join-Path $Pack 'START_LVW.cmd'
if (-not (Test-Path -LiteralPath $Batch -PathType Leaf)) { throw 'Missing candidate batch' }
$env:LVW_STABLE_ROOT_OVERRIDE = $StableRoot
$env:LVW_SCRATCH_ROOT_OVERRIDE = $ScratchRoot
$env:LVW_PORT_OVERRIDE = [string]$Port
$env:LVW_NO_BROWSER = '1'
$env:LVW_NO_PAUSE = '1'
# Accidental analysis is not granted an unbudgeted fallback in this zero-model case.
$env:LVW_AUTHORIZATION_CHILD = ''
$env:LVW_LAUNCH_TOKEN = ''
$env:LVW_REQUIRE_BUDGET = '1'
Set-Location -LiteralPath $Pack
$ErrorActionPreference = 'Continue'
& "$env:WINDIR\System32\cmd.exe" /d /c ('call "' + $Batch + '"')
exit $LASTEXITCODE
