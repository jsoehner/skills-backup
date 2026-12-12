<#
.SYNOPSIS
    Reusable pfSense Web UI helper with automatic CSRF handling.

.DESCRIPTION
    Authenticates to the pfSense Web UI (CSRF two-step flow) and performs
    GET/POST requests, refreshing the CSRF token on every invocation so it
    works correctly across separate process calls.

    Credentials are read from environment variables — never hardcode them:
      $env:PFS_USER = 'admin'
      $env:PFS_PASS = '...'

.PARAMETER Uri
    Full URL to fetch (use http:// or https:// as the device requires).

.PARAMETER Method
    GET (default) or POST.

.PARAMETER Body
    Hashtable of form fields for POST. csrftoken is injected automatically.

.PARAMETER Raw
    Return the raw response body instead of parsed content.

.EXAMPLE
    & .\pfs.ps1 -Uri 'http://192.168.1.254/system_usermanager.php' -Raw

.EXAMPLE
    & .\pfs.ps1 -Uri 'http://192.168.1.254/some_page.php' -Method POST `
        -Body @{ field1 = 'value1' }
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$Uri,

    [ValidateSet('GET', 'POST')]
    [string]$Method = 'GET',

    [hashtable]$Body,

    [switch]$Raw
)

$ErrorActionPreference = 'Stop'

if (-not $env:PFS_USER) { throw 'PFS_USER environment variable is not set.' }
if (-not $env:PFS_PASS) { throw 'PFS_PASS environment variable is not set.' }

$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession

function Get-CsrfToken {
    param([Microsoft.PowerShell.Commands.WebRequestSession]$Session)
    $page = Invoke-WebRequest -Uri $Uri -WebSession $Session -UseBasicParsing -ErrorAction SilentlyContinue
    if (-not $page) { return $null }
    if ($page.Content -match 'var csrfMagicToken = "([^"]+)"') {
        return $Matches[1]
    }
    return $null
}

# Step 1: initial GET to establish session and capture CSRF token
$init = Invoke-WebRequest -Uri $Uri -WebSession $session -UseBasicParsing -ErrorAction SilentlyContinue
$token = $null
if ($init -and $init.Content -match 'var csrfMagicToken = "([^"]+)"') {
    $token = $Matches[1]
}

# If we still need to log in, do the login POST
if ($init -and $init.Content -match 'name="login"') {
    $loginBody = @{
        usernamefld = $env:PFS_USER
        passwordfld = $env:PFS_PASS
        login       = 'Sign in'
    }
    if ($token) { $loginBody['csrftoken'] = $token }
    Invoke-WebRequest -Uri $Uri -Method POST -Body $loginBody -WebSession $session -UseBasicParsing | Out-Null
    # Re-capture token after login (it rotates)
    $after = Invoke-WebRequest -Uri $Uri -WebSession $session -UseBasicParsing
    if ($after.Content -match 'var csrfMagicToken = "([^"]+)"') {
        $token = $Matches[1]
    }
}

# Step 2: perform the requested action
if ($Method -eq 'POST') {
    if (-not $Body) { throw 'POST requires a -Body hashtable.' }
    if ($token) { $Body['csrftoken'] = $token }
    $r = Invoke-WebRequest -Uri $Uri -Method POST -Body $Body -WebSession $session -UseBasicParsing
} else {
    $r = Invoke-WebRequest -Uri $Uri -WebSession $session -UseBasicParsing
}

if ($Raw) {
    return $r.Content
}
return $r
