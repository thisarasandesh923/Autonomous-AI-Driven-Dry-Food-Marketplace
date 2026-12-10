param([switch]$ResumeCredentials)

$ErrorActionPreference = 'Stop'
$bin = 'D:\postgresql\bin'
$venv = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\.venv')).Path
$root = Join-Path $venv 'dryleaf-final-integration-pg17'
$approved = 'E:\Sprint_2\DryLeaf-Seller\backend\.venv\dryleaf-final-integration-pg17'
if ($root -ne $approved -or ((Test-Path -LiteralPath $root) -and -not $ResumeCredentials)) {
    throw 'The approved Final Integration cluster directory must be absent.'
}
$credentialFiles = @('admin.password', 'app.password', 'jwt.secret')
if ($ResumeCredentials) {
    $existing = @(Get-ChildItem -LiteralPath $root -Force)
    if ($existing.Count -ne $credentialFiles.Count -or
        ($existing | Where-Object { $_.Name -notin $credentialFiles -or $_.Attributes -band [IO.FileAttributes]::ReparsePoint -or $_.PSIsContainer })) {
        throw 'Resume requires only the three previously generated credential files.'
    }
}
$version = & "$bin\postgres.exe" --version
if ($LASTEXITCODE -ne 0 -or $version -ne 'postgres (PostgreSQL) 17.11') {
    throw 'Expected PostgreSQL 17.11 at the approved binary directory.'
}
git -C (Join-Path $PSScriptRoot '..\..') check-ignore -q -- 'backend/.venv/dryleaf-final-integration-pg17/'
if ($LASTEXITCODE -ne 0) { throw 'The approved cluster directory must be ignored by Git.' }

$probe = [System.Net.Sockets.Socket]::new('InterNetwork', 'Stream', 'Tcp')
try {
    $probe.ExclusiveAddressUse = $true
    $probe.Bind([System.Net.IPEndPoint]::new([System.Net.IPAddress]::Loopback, 55433))
} finally { $probe.Dispose() }

# Restrict the credentials and all child files to this Windows identity and SYSTEM.
$owner = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$system = [System.Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$acl = [System.Security.AccessControl.DirectorySecurity]::new()
$acl.SetOwner($owner)
$acl.SetAccessRuleProtection($true, $false)
foreach ($sid in @($owner, $system)) {
    $acl.AddAccessRule([System.Security.AccessControl.FileSystemAccessRule]::new(
        $sid, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'
    ))
}
if (-not $ResumeCredentials) { [System.IO.Directory]::CreateDirectory($root, $acl) | Out-Null }
$actual = Get-Acl -LiteralPath $root
$rules = $actual.GetAccessRules($true, $true, [System.Security.Principal.SecurityIdentifier])
if (-not $actual.AreAccessRulesProtected -or $actual.GetOwner([System.Security.Principal.SecurityIdentifier]) -ne $owner -or
    $rules.Count -ne 2 -or ($rules | Where-Object { $_.IdentityReference -notin @($owner, $system) -or $_.IsInherited })) {
    throw 'Final Integration credential directory ACL verification failed.'
}

if (-not $ResumeCredentials) {
    $random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        foreach ($file in $credentialFiles) {
            $bytes = New-Object byte[] 48
            $random.GetBytes($bytes)
            $stream = [System.IO.File]::Open((Join-Path $root $file), 'CreateNew', 'Write', 'None')
            try {
                $writer = [System.IO.StreamWriter]::new($stream)
                try { $writer.WriteLine([Convert]::ToBase64String($bytes)) } finally { $writer.Dispose() }
            } finally { $stream.Dispose() }
            [Array]::Clear($bytes, 0, $bytes.Length)
        }
    } finally { $random.Dispose() }
}

Get-ChildItem Env: | Where-Object Name -Match '^PG' | ForEach-Object { Remove-Item -LiteralPath "Env:$($_.Name)" }
$data = Join-Path $root 'data'
$pwfile = Join-Path $root 'admin.password'
& "$bin\initdb.exe" -D $data -U dryleaf_integration_admin --auth=scram-sha-256 --encoding=UTF8 --locale=C --pwfile $pwfile
if ($LASTEXITCODE -ne 0) { throw 'Final Integration initdb failed.' }
Add-Content -LiteralPath (Join-Path $data 'postgresql.conf') -Encoding Ascii -Value @(
    "listen_addresses = '127.0.0.1'", 'port = 55433', "password_encryption = 'scram-sha-256'"
)
& "$bin\pg_controldata.exe" $data | Select-String 'Database system identifier|Database cluster state'
