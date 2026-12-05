# BINA SHOR KE — one-time Windows workstation bootstrap
# Run from any folder: powershell -ExecutionPolicy Bypass -File .\scripts\setup_flow_mcp_windows.ps1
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

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Install-WingetPackage "Git.Git" "Git for the pinned local TTS runtime"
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
& $venvPython -m pip install --disable-pip-version-check -r requirements-asr.txt
if ($LASTEXITCODE -ne 0) { throw "CPU Hindi ASR requirements failed to install." }

# Pinned, local, CPU-only Hindi/Hinglish voice. No per-request API or GPU is used.
Write-Host "Installing CPU-only PyTorch and pinned Pocket-TTS runtime..."
& $venvPython -m pip install --disable-pip-version-check torch --index-url https://download.pytorch.org/whl/cpu
if ($LASTEXITCODE -ne 0) { throw "CPU-only PyTorch installation failed." }
& $venvPython -m pip install --disable-pip-version-check "pocket-tts @ git+https://github.com/kyutai-labs/pocket-tts@0c2db3b" huggingface_hub
if ($LASTEXITCODE -ne 0) { throw "Pinned Pocket-TTS runtime installation failed." }

$modelDir = Join-Path $env:LOCALAPPDATA "BinaShorKe\models\indus-pocket-tts"
New-Item -ItemType Directory -Force -Path $modelDir | Out-Null
$hf = Join-Path $Root ".venv\Scripts\hf.exe"
if (-not (Test-Path $hf)) { throw "Hugging Face CLI was not installed into .venv." }
if (-not (Test-Path (Join-Path $modelDir "speak.py"))) {
    Write-Host "Downloading the public Hindi voice model (one-time download)..."
    & $hf download Indus-Labs/indus-pocket-tts --local-dir $modelDir
    if ($LASTEXITCODE -ne 0) { throw "Could not download the Hindi voice model. No video was submitted." }
}
if (-not (Test-Path (Join-Path $modelDir "speak.py")) -or -not (Test-Path (Join-Path $modelDir "voices\inaya.safetensors"))) {
    throw "Hindi voice model files are incomplete at $modelDir."
}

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
[Environment]::SetEnvironmentVariable("BSK_INDUS_TTS_DIR", $modelDir, "User")
$env:BSK_FONT_DIR = $fontDir
$env:BSK_SUBTITLE_FONT_NAME = "Nirmala UI"
$env:BSK_BRAND_FONT_NAME = "Arial"
$env:BSK_INDUS_TTS_DIR = $modelDir

if (-not (Test-Path ".codex\config.toml")) {
    throw "Project MCP configuration .codex\config.toml is missing. Open the repository root."
}

# Smoke-test the exact local voice and WAV format before asking Flow for any credits.
$smoke = Join-Path $env:TEMP "bsk_indus_tts_smoke.wav"
& $venvPython (Join-Path $Root "scripts\local_tts_smoke.py") --output $smoke
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $smoke)) {
    throw "Hindi TTS smoke test failed. No Flow credits were spent."
}
Remove-Item $smoke -Force -ErrorAction SilentlyContinue

Write-Host ""
Write-Host "BINA SHOR KE desktop prerequisites are ready."
Write-Host "Node.js: $nodeVersion | Python: $pythonVersion"
Write-Host "Browser: $browser"
Write-Host "FFmpeg: $((Get-Command ffmpeg).Source) | FFprobe: $((Get-Command ffprobe).Source)"
Write-Host "Local Hindi TTS: $modelDir (Inaya female voice, CPU)"
Write-Host "Project MCP config: .codex\config.toml"
Write-Host ""
Write-Host "NEXT: Open this repository as a trusted project in ChatGPT desktop/Codex and start the Google Flow MCP server."
Write-Host "Sign in only in the visible Google browser window. Check the supported model and total displayed credit cost."
Write-Host "No generation is submitted and no Flow credit is spent by this setup."
Write-Host "Never paste passwords, OTPs, API tokens or browser cookies into chat or Git."
