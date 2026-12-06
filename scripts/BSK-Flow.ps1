# BINA SHOR KE - single local operator entry point
# One-command first-run and preparation:
#   powershell -ExecutionPolicy Bypass -File scripts\BSK-Flow.ps1 start
param(
    [ValidateSet("start", "setup", "prepare", "status", "finalize")]
    [string]$Action = "start",
    [string]$ReelId = "",
    [string]$RunDir = ""
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Pipeline = Join-Path $Root "scripts\flow_mcp_pipeline.py"
$SetupScript = Join-Path $Root "scripts\setup_flow_mcp_windows.ps1"
$OutputRoot = Join-Path $Root "output\google_flow"

function Resolve-Python {
    $candidate = Join-Path $Root ".venv\Scripts\python.exe"
    if (Test-Path $candidate) { return $candidate }
    $command = Get-Command python -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    return $null
}

function Import-UserRuntimeEnvironment {
    foreach ($name in @("BSK_INDUS_TTS_DIR", "BSK_FONT_DIR", "BSK_SUBTITLE_FONT_NAME", "BSK_BRAND_FONT_NAME")) {
        $current = [Environment]::GetEnvironmentVariable($name, "Process")
        $saved = [Environment]::GetEnvironmentVariable($name, "User")
        if (-not $current -and $saved) {
            [Environment]::SetEnvironmentVariable($name, $saved, "Process")
        }
    }
}

function Invoke-Setup {
    & $SetupScript
    if ($LASTEXITCODE -ne 0) { throw "Desktop setup failed. No Flow generation was submitted." }
    Import-UserRuntimeEnvironment
}

function Get-SelectedRun {
    if ($RunDir.Trim()) {
        if (-not (Test-Path $RunDir -PathType Container)) {
            throw "Requested run folder does not exist: $RunDir"
        }
        return Get-Item $RunDir
    }
    if (-not (Test-Path $OutputRoot)) { return $null }
    $candidates = @()
    foreach ($directory in (Get-ChildItem $OutputRoot -Directory)) {
        $manifestPath = Join-Path $directory.FullName "flow_manifest.json"
        if (-not (Test-Path $manifestPath)) { continue }
        try {
            $manifest = Get-Content $manifestPath -Raw | ConvertFrom-Json
            $created = $directory.CreationTimeUtc
            if ($manifest.created_at_ist) {
                try { $created = [DateTimeOffset]::Parse([string]$manifest.created_at_ist).UtcDateTime } catch {}
            }
            $candidates += [PSCustomObject]@{
                Directory = $directory
                CreatedAt = $created
                CreatedOnDisk = $directory.CreationTimeUtc
            }
        } catch {
            Write-Warning "Ignoring unreadable Flow manifest: $manifestPath"
        }
    }
    $latest = $candidates | Sort-Object @{ Expression = "CreatedAt"; Descending = $true }, @{ Expression = "CreatedOnDisk"; Descending = $true } | Select-Object -First 1
    if ($latest) { return $latest.Directory }
    return $null
}

function Invoke-Prepare {
    $python = Resolve-Python
    if (-not $python) { throw "Python was not found. Run: .\scripts\BSK-Flow.ps1 setup" }
    if (-not (Test-Path $Pipeline)) { throw "Flow pipeline script is missing: $Pipeline" }
    $pipelineArgs = @("export-prompts")
    if ($ReelId.Trim()) { $pipelineArgs += @("--reel-id", $ReelId.Trim()) }
    $pipelineOutput = & $python $Pipeline @pipelineArgs 2>&1
    $pipelineExitCode = $LASTEXITCODE
    $pipelineOutput | ForEach-Object { Write-Host $_ }
    if ($pipelineExitCode -ne 0) { throw "Prompt preparation failed." }
    $runLine = $pipelineOutput | ForEach-Object { "$_" } | Where-Object { $_ -like "RUN_DIR=*" } | Select-Object -Last 1
    if (-not $runLine) { throw "Prompt export did not report its exact run folder." }
    $runPath = $runLine.Substring("RUN_DIR=".Length).Trim()
    if (-not (Test-Path $runPath -PathType Container)) { throw "Prompt export run folder does not exist: $runPath" }
    $run = Get-Item $runPath
    Write-Host ""
    Write-Host "Prepared: $($run.FullName)"
    Write-Host "Open this repository as a trusted project in ChatGPT desktop/Codex."
    Write-Host "The local Flow agent task now continues through clip validation, render and private review-kit generation."
    Write-Host "Only pause: visible Google sign-in and one approval for the exact six-scene batch cost."
    Write-Host "No Facebook/Instagram publishing is enabled."
}

switch ($Action) {
    "setup" {
        Invoke-Setup
        break
    }
    "start" {
        Import-UserRuntimeEnvironment
        $python = Resolve-Python
        $modelDir = $env:BSK_INDUS_TTS_DIR
        if (-not $modelDir) { $modelDir = Join-Path $env:LOCALAPPDATA "BinaShorKe\models\indus-pocket-tts" }
        $ready = (
            $python -and
            (Test-Path $Pipeline) -and
            (Test-Path (Join-Path $modelDir "speak.py")) -and
            (Test-Path (Join-Path $modelDir "voices\inaya.safetensors")) -and
            (Get-Command node -ErrorAction SilentlyContinue) -and
            (Get-Command ffmpeg -ErrorAction SilentlyContinue) -and
            (Get-Command ffprobe -ErrorAction SilentlyContinue) -and
            (Test-Path (Join-Path $Root ".codex\config.toml"))
        )
        if (-not $ready) {
            Write-Host "Missing local prerequisites detected. Running the one-time desktop setup..."
            Invoke-Setup
        }
        Import-UserRuntimeEnvironment
        $python = Resolve-Python
        if (-not $python) { throw "Python environment is still unavailable after setup." }
        $modelDir = $env:BSK_INDUS_TTS_DIR
        if (-not $modelDir) { $modelDir = Join-Path $env:LOCALAPPDATA "BinaShorKe\models\indus-pocket-tts" }
        $env:BSK_INDUS_TTS_DIR = $modelDir

        & $python -m compileall -q (Join-Path $Root "scripts")
        if ($LASTEXITCODE -ne 0) { throw "Python source preflight failed." }

        $smoke = Join-Path $env:TEMP ("bsk_tts_preflight_" + [guid]::NewGuid().ToString("N") + ".wav")
        try {
            & $python (Join-Path $Root "scripts\local_tts_smoke.py") --output $smoke
            if ($LASTEXITCODE -ne 0 -or -not (Test-Path $smoke)) {
                throw "Local Hindi TTS preflight failed. No Flow credits were spent."
            }
        } finally {
            Remove-Item $smoke -Force -ErrorAction SilentlyContinue
        }
        Invoke-Prepare
        break
    }
    "prepare" {
        Invoke-Prepare
        break
    }
    "status" {
        $python = Resolve-Python
        if (-not $python) { throw "Python was not found. Run setup first." }
        $run = Get-SelectedRun
        if (-not $run) { throw "No prepared Flow run exists. Run: .\scripts\BSK-Flow.ps1 start" }
        $manifest = Get-Content (Join-Path $run.FullName "flow_manifest.json") -Raw | ConvertFrom-Json
        $clips = Join-Path $run.FullName "flow_clips"
        $found = 0
        for ($i = 1; $i -le [int]$manifest.expected_scene_count; $i++) {
            if (Test-Path (Join-Path $clips ("scene_{0:D2}.mp4" -f $i))) { $found++ }
        }
        Write-Host "Reel: $($manifest.title)"
        Write-Host "Scenes downloaded: $found / $($manifest.expected_scene_count)"
        Write-Host "Run folder: $($run.FullName)"
        if ($found -eq [int]$manifest.expected_scene_count) {
            & $python $Pipeline validate-clips --run-dir $run.FullName
            if ($LASTEXITCODE -ne 0) { throw "Downloaded scenes failed validation." }
            Write-Host "All scenes pass clip validation."
        }
        break
    }
    "finalize" {
        $python = Resolve-Python
        if (-not $python) { throw "Python was not found. Run setup first." }
        $run = Get-SelectedRun
        if (-not $run) { throw "No prepared Flow run exists." }
        & $python $Pipeline validate-clips --run-dir $run.FullName
        if ($LASTEXITCODE -ne 0) { throw "Clip validation failed; finalization stopped." }
        & $python $Pipeline finalize --run-dir $run.FullName
        if ($LASTEXITCODE -ne 0) { throw "Finalization stopped safely. Check the generated QA reports." }
        Write-Host ""
        Write-Host "REVIEW KIT READY (NOT PUBLISHED): $($run.FullName)"
        break
    }
}
