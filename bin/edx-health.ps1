# EDX-HEALTH launcher for Windows (PowerShell).
#   edx-health              the desktop window (needs RBIScript); without RBIScript, the hub
#   edx-health serve        the phone app and watch webhooks on port 8420 (needs only Python 3)
#   edx-health url          the address to open on your phone
#   edx-health services     install | remove | status: run the hub, inbox and reminders in the background
#   edx-health update       get the newest release
#   edx-health help         everything else (status, log, cycle, med, import, export, backup...)
$ErrorActionPreference = "Stop"
# $args, not a param() block: PowerShell would read a script argument such as --url as one of its own parameters
$Rest = @($args)

$App = if ($env:EDX_HEALTH_DIR) { $env:EDX_HEALTH_DIR } else { Split-Path -Parent $PSScriptRoot }
$Server = Join-Path $App "server\edx_health_server.py"
if (-not (Test-Path $Server)) {
    Write-Error "EDX-HEALTH's files aren't in $App. Install again: https://github.com/Edx-X11/EDX-HEALTH#install"
    exit 1
}

function Find-Python {
    foreach ($name in "python", "python3", "py") {
        $found = Get-Command $name -ErrorAction SilentlyContinue
        # the Microsoft Store stub called python.exe only opens the Store
        if ($found -and $found.Source -notlike "*\WindowsApps\*") { return $found.Source }
    }
    return $null
}
$Python = Find-Python
$HaveRbis = [bool](Get-Command rbis -ErrorAction SilentlyContinue)

function Assert-Python {
    if (-not $Python) { Write-Error "This needs Python 3, which wasn't found on PATH (https://www.python.org/downloads/)."; exit 1 }
}
function Assert-Rbis([string]$What) {
    if (-not $HaveRbis) {
        Write-Host "'edx-health $What' needs RBIScript (and Java 21): https://script.etworks.xyz/" -ForegroundColor Yellow
        Write-Host "Without it you still have the phone app and webhooks: edx-health serve"
        exit 1
    }
}

$Main = Join-Path $App "src\main.rbis"
$Daemon = Join-Path $App "src\daemon.rbis"
$Cmd = if ($Rest.Count -gt 0) { $Rest[0] } else { "" }
$Tail = if ($Rest.Count -gt 1) { $Rest[1..($Rest.Count - 1)] } else { @() }

switch ($Cmd) {
    "serve"   { Assert-Python; & $Python $Server @Tail; exit $LASTEXITCODE }
    "url"     { Assert-Python; & $Python $Server --url; exit $LASTEXITCODE }
    "widget"  { Assert-Python; & $Python $Server --widget; exit $LASTEXITCODE }
    "services" {
        Assert-Rbis "services"
        $action = if ($Tail.Count -gt 0) { $Tail[0] } else { "status" }
        switch ($action) {
            "install" { & rbis service install $Daemon }
            "remove"  { & rbis service remove $Daemon }
            "status"  { & rbis service list }
            default   { Write-Host "usage: edx-health services install | remove | status"; exit 2 }
        }
        exit $LASTEXITCODE
    }
    "update" {
        # run a copy: the installer replaces this folder, itself included
        $copy = Join-Path ([IO.Path]::GetTempPath()) "edx-health-install.ps1"
        Copy-Item (Join-Path $App "installers\install.ps1") $copy -Force
        $env:EDX_HEALTH_DIR = $App
        & powershell -NoProfile -ExecutionPolicy Bypass -File $copy
        exit $LASTEXITCODE
    }
    "" {
        if ($HaveRbis) { & rbis $Main; exit $LASTEXITCODE }
        Assert-Python
        Write-Host "RBIScript isn't installed, so there's no desktop window: starting the hub instead."
        & $Python $Server; exit $LASTEXITCODE
    }
    { $_ -in "version", "--version" } {
        if ($HaveRbis) { & rbis $Main version; exit $LASTEXITCODE }
        $v = if (Test-Path (Join-Path $App "VERSION")) { (Get-Content (Join-Path $App "VERSION") -Raw).Trim() } else { "dev" }
        Write-Host "EDX-HEALTH $v (hub only: RBIScript isn't installed)"
    }
    default { Assert-Rbis $Cmd; & rbis $Main @Rest; exit $LASTEXITCODE }
}
