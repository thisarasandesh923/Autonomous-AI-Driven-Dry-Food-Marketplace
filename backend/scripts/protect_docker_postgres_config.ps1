param(
    [Parameter(Mandatory = $true)]
    [string]$Path
)

$ErrorActionPreference = 'Stop'
$base = Join-Path $env:LOCALAPPDATA 'DryLeaf'
$resolvedBase = [IO.Path]::GetFullPath($base).TrimEnd('\') + '\'
$resolvedPath = [IO.Path]::GetFullPath($Path)
if (-not $resolvedPath.StartsWith($resolvedBase, [StringComparison]::OrdinalIgnoreCase)) {
    throw "The local PostgreSQL configuration must stay under this user's LocalAppData\DryLeaf directory."
}

$currentSid = [Security.Principal.WindowsIdentity]::GetCurrent().User
$systemSid = New-Object Security.Principal.SecurityIdentifier('S-1-5-18')
if (-not (Test-Path -LiteralPath $resolvedPath)) {
    New-Item -ItemType Directory -Path $resolvedPath | Out-Null
    $acl = New-Object Security.AccessControl.DirectorySecurity
    $acl.SetAccessRuleProtection($true, $false)
    $acl.SetOwner($currentSid)
    foreach ($sid in @($currentSid, $systemSid)) {
        $rule = New-Object Security.AccessControl.FileSystemAccessRule(
            $sid,
            [Security.AccessControl.FileSystemRights]::FullControl,
            [Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit',
            [Security.AccessControl.PropagationFlags]::None,
            [Security.AccessControl.AccessControlType]::Allow
        )
        $acl.AddAccessRule($rule)
    }
    Set-Acl -LiteralPath $resolvedPath -AclObject $acl
}

$actual = Get-Acl -LiteralPath $resolvedPath
$allowed = @($actual.Access | Where-Object {
    $_.AccessControlType -eq [Security.AccessControl.AccessControlType]::Allow
})
$identities = @($allowed | ForEach-Object { $_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value } | Sort-Object -Unique)
$expected = @($currentSid.Value, $systemSid.Value) | Sort-Object -Unique
if (-not $actual.AreAccessRulesProtected -or $allowed.Count -ne 2 -or
    (Compare-Object $identities $expected).Count -ne 0 -or
    @($actual.Access | Where-Object { $_.AccessControlType -eq [Security.AccessControl.AccessControlType]::Deny }).Count -gt 0) {
    throw 'The local PostgreSQL configuration directory ACL is not restricted to the current user and SYSTEM.'
}

Write-Output 'Local PostgreSQL configuration directory permissions verified.'
