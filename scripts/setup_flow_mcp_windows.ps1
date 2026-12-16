# BINA SHOR KE — one-time Windows workstation bootstrap
# Run from the repository root: powershell -ExecutionPolicy Bypass -File scripts\BSK-Flow.ps1 setup
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Refresh-Path {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$machine;$user"
}

function Install-WingetPackage([string]$Id, [string]$Label) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "winget is not installed. Install Microsoft's App Installer, then rerun this script."
    }
    Write-Host "Installing $Label..."
    winget install --id $Id --exact --silent --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) {
        throw "winget could not install $Label (exit $LASTEXITCODE). No Flow generation was started."
    }
    Refresh-Path
}

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Install-WingetPackage "OpenJS.NodeJS.LTS" "Node.js LTS"
}
$nodeVersion = (& node -p "process.versions.node").Trim()
$nodeParts = $nodeVersion.Split(".") | ForEach-Object { [int]$_ }
if (($nodeParts[0] -lt 22) -or ($nodeParts[0] -eq 22 -and $nodeParts[1] -lt 13)) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "Node.js 22.13+ is required; upgrade Node.js, then rerun this script."
    }
    winget upgrade --id OpenJS.NodeJS.LTS --exact --silent --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) {
        throw "Could not upgrade Node.js automatically. Install Node.js 22.13+ and rerun."
    }
    Refresh-Path
    $nodeVersion = (& node -p "process.versions.node").Trim()
    $nodeParts = $nodeVersion.Split(".") | ForEach-Object { [int]$_ }
}
if (($nodeParts[0] -lt 22) -or ($nodeParts[0] -eq 22 -and $nodeParts[1] -lt 13)) {
    throw "Node.js 22.13+ is required. Found $nodeVersion."
}

if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or -not (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
    Install-WingetPackage "Gyan.FFmpeg" "FFmpeg and FFprobe"
}
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or -not (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
    throw "FFmpeg/FFprobe were not found after installation. Restart PowerShell and rerun."
}

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python 3.11+ is required. Install Python, then rerun this script."
}
$pythonVersion = (& python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')").Trim()
$py = $pythonVersion.Split(".") | ForEach-Object { [int]$_ }
if ($py[0] -lt 3 -or ($py[0] -eq 3 -and $py[1] -lt 11)) {
    throw "Python 3.11+ is required. Found $pythonVersion."
}

$venvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    python -m venv (Join-Path $Root ".venv")
    if ($LASTEXITCODE -ne 0) { throw "Could not create the project virtual environment." }
}
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "Could not update pip inside .venv." }
& $venvPython -m pip install --disable-pip-version-check -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Core BSK Python requirements failed to install." }

$x86ProgramFiles = [Environment]::GetEnvironmentVariable("ProgramFiles(x86)")
$browserCandidates = @(
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "$x86ProgramFiles\Google\Chrome\Application\chrome.exe",
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
    "$x86ProgramFiles\Microsoft\Edge\Application\msedge.exe"
)
$browser = $browserCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $browser) {
    Install-WingetPackage "Microsoft.Edge" "Microsoft Edge browser"
    $browserCandidates += "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
    $browser = $browserCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $browser) { throw "Chrome or Edge is required. Install one and rerun." }

$fontDir = "$env:WINDIR\Fonts"
if (-not (Test-Path $fontDir)) { throw "Windows font directory was not found: $fontDir" }
[Environment]::SetEnvironmentVariable("BSK_FONT_DIR", $fontDir, "User")
[Environment]::SetEnvironmentVariable("BSK_SUBTITLE_FONT_NAME", "Nirmala UI", "User")
[Environment]::SetEnvironmentVariable("BSK_BRAND_FONT_NAME", "Arial", "User")
$env:BSK_FONT_DIR = $fontDir
$env:BSK_SUBTITLE_FONT_NAME = "Nirmala UI"
$env:BSK_BRAND_FONT_NAME = "Arial"

if (-not (Test-Path ".codex\config.toml")) {
    throw "Project MCP configuration .codex\config.toml is missing. Open the repository root."
}

Write-Host ""
Write-Host "BINA SHOR KE desktop prerequisites are ready."
Write-Host "Node.js: $nodeVersion | Python: $pythonVersion"
Write-Host "Browser: $browser"
Write-Host "FFmpeg: $((Get-Command ffmpeg).Source) | FFprobe: $((Get-Command ffprobe).Source)"
Write-Host "Narration: owner-recorded human audio is required; no TTS model was installed."
Write-Host "Project MCP config: .codex\config.toml"
Write-Host ""
Write-Host "NEXT: Open this repository as a trusted project in ChatGPT desktop/Codex and start the Google Flow MCP server."
Write-Host "Sign in only in the visible Google browser window. Check the supported model and total displayed credit cost."
Write-Host "No generation is submitted and no Flow credit is spent by this setup."
Write-Host "Never paste passwords, OTPs, API tokens or browser cookies into chat or Git."
