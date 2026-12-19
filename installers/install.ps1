# EDX-HEALTH installer for Windows. Run it again any time to update.
#   irm https://raw.githubusercontent.com/Edx-X11/EDX-HEALTH/main/installers/install.ps1 | iex
#
# It downloads the newest release, checks it against the release's SHA256SUMS, unpacks it into
# %LOCALAPPDATA%\EDX-HEALTH and puts an edx-health command on your PATH. Your data (%USERPROFILE%\RBIHealth) is
# never touched. Settings, as environment variables:
#   EDX_HEALTH_DIR        install somewhere else
#   EDX_HEALTH_NO_RBIS=1  don't install RBIScript when it's missing
#   EDX_HEALTH_SERVICES=1 also start the hub, inbox and reminders in the background
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$Repo = "Edx-X11/EDX-HEALTH"
$Dest = if ($env:EDX_HEALTH_DIR) { $env:EDX_HEALTH_DIR } else { Join-Path $env:LOCALAPPDATA "EDX-HEALTH" }
$Base = if ($env:EDX_HEALTH_DOWNLOAD_BASE) { $env:EDX_HEALTH_DOWNLOAD_BASE } else { "https://github.com/$Repo/releases/latest/download" }
$Asset = "edx-health.zip"

function Say([string]$Text) { Write-Host $Text -ForegroundColor Magenta }
function Fail([string]$Text) { Write-Host $Text -ForegroundColor Red; throw $Text }

Say "EDX-HEALTH  -  installing into $Dest"
$Tmp = Join-Path ([IO.Path]::GetTempPath()) ("edx-health-" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $Tmp | Out-Null
try {
    try {
        Invoke-WebRequest -UseBasicParsing "$Base/SHA256SUMS" -OutFile (Join-Path $Tmp "SHA256SUMS")
        Invoke-WebRequest -UseBasicParsing "$Base/$Asset" -OutFile (Join-Path $Tmp $Asset)
    } catch {
        Fail "Couldn't download the release. Is there a release yet? https://github.com/$Repo/releases"
    }
    $line = Get-Content (Join-Path $Tmp "SHA256SUMS") | Where-Object { $_ -match "\s\*?$([regex]::Escape($Asset))$" } | Select-Object -First 1
    if (-not $line) { Fail "$Asset isn't listed in SHA256SUMS. Nothing was installed." }
    $want = ($line -split "\s+")[0].ToLower()
    $got = (Get-FileHash -Algorithm SHA256 (Join-Path $Tmp $Asset)).Hash.ToLower()
    if ($want -ne $got) { Fail "Checksum mismatch for ${Asset}: the download was damaged or changed. Nothing was installed." }

    $New = Join-Path $Tmp "new"
    Expand-Archive -Path (Join-Path $Tmp $Asset) -DestinationPath $New -Force
    if (-not (Test-Path (Join-Path $New "server\edx_health_server.py"))) { Fail "The release doesn't look right. Nothing was installed." }

    # swap the new files in, keeping the old ones until the new ones are in place
    $Old = "$Dest.old"
    if (Test-Path $Dest) {
        if (-not (Test-Path (Join-Path $Dest "server\edx_health_server.py")) -and (Get-ChildItem $Dest -Force | Select-Object -First 1)) {
            Fail "$Dest exists and isn't an EDX-HEALTH install. Move it away, or set EDX_HEALTH_DIR."
        }
        if (Test-Path $Old) { Remove-Item $Old -Recurse -Force }
        Move-Item $Dest $Old
    }
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Dest) | Out-Null
    try { Move-Item $New $Dest } catch { if (Test-Path $Old) { Move-Item $Old $Dest }; Fail "Couldn't write to $Dest." }
    if (Test-Path $Old) { Remove-Item $Old -Recurse -Force }
} finally {
    Remove-Item $Tmp -Recurse -Force -ErrorAction SilentlyContinue
}

# an edx-health command: a small .cmd that runs the PowerShell launcher
$BinDir = Join-Path $Dest "bin"
$Shim = "@echo off`r`npowershell -NoProfile -ExecutionPolicy Bypass -File `"%~dp0edx-health.ps1`" %*`r`n"
Set-Content -Path (Join-Path $BinDir "edx-health.cmd") -Value $Shim -Encoding ASCII -NoNewline
$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
if (-not (($UserPath -split ";") -contains $BinDir)) {
    [Environment]::SetEnvironmentVariable("Path", (($UserPath.TrimEnd(";") + ";" + $BinDir).TrimStart(";")), "User")
    $env:Path = "$env:Path;$BinDir"
    $PathChanged = $true
}
foreach ($name in "sync", "inbox", "processed", "backups") {
    New-Item -ItemType Directory -Force -Path (Join-Path $HOME "RBIHealth\$name") | Out-Null
}
$Version = if (Test-Path (Join-Path $Dest "VERSION")) { (Get-Content (Join-Path $Dest "VERSION") -Raw).Trim() } else { "" }
Say "Installed EDX-HEALTH $Version. Checksum OK."

# what each part needs
$Python = Get-Command python -ErrorAction SilentlyContinue
if (-not $Python -or $Python.Source -like "*\WindowsApps\*") {
    Write-Host "Next: install Python 3 for the phone app and watch webhooks:  winget install Python.Python.3.12"
}
if (-not (Get-Command rbis -ErrorAction SilentlyContinue)) {
    if ($env:EDX_HEALTH_NO_RBIS -eq "1") {
        Write-Host "RBIScript isn't installed: the desktop window and the edx-health commands need it (https://script.etworks.xyz/)."
    } elseif (Get-Command java -ErrorAction SilentlyContinue) {
        Say "Installing RBIScript (the desktop window and commands run on it)..."
        try { Invoke-RestMethod https://script.etworks.xyz/install.ps1 | Invoke-Expression } catch { Write-Host "RBIScript didn't install; see https://script.etworks.xyz/" }
    } else {
        Write-Host "For the desktop window and the edx-health commands, install Java 21 (winget install EclipseAdoptium.Temurin.21.JDK) and run this installer again."
        Write-Host "The phone app and watch webhooks work without it."
    }
}
if ($env:EDX_HEALTH_SERVICES -eq "1") {
    if (Get-Command rbis -ErrorAction SilentlyContinue) {
        & rbis service install (Join-Path $Dest "src\daemon.rbis")
    } else {
        Write-Host "The background services need RBIScript: once it's installed, run: edx-health services install"
    }
}

Write-Host ""
if ($PathChanged) { Write-Host "Open a new terminal, then run:  edx-health" } else { Write-Host "Run:  edx-health" }
Write-Host "Phone app:  edx-health serve   then open the address from:  edx-health url"
if ($env:EDX_HEALTH_SERVICES -ne "1") { Write-Host "Background:  edx-health services install   (hub, inbox and reminders start with Windows)" }
