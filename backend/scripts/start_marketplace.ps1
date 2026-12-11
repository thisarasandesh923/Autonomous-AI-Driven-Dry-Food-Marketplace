param(
    [ValidateSet('provision', 'verify', 'pytest', 'browser', 'serve', 'persistence', 'stop', 'reapprove', 'approve-new-cluster')]
    [string]$Mode = 'serve'
)

$ErrorActionPreference = 'Stop'
$backend = Split-Path -Parent $PSScriptRoot
$python = Join-Path $backend '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    throw "Backend virtual environment not found at $python. Create it using the repository setup instructions."
}

Push-Location $backend
try {
    & $python -B .\tests\docker_postgres.py --mode $Mode
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}
finally {
    Pop-Location
}
