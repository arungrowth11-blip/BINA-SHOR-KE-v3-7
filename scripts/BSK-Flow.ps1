# BINA SHOR KE — single entry point for local Flow production
# Examples:
#   .\scripts\BSK-Flow.ps1 setup
#   .\scripts\BSK-Flow.ps1 prepare
#   .\scripts\BSK-Flow.ps1 status
#   .\scripts\BSK-Flow.ps1 finalize
param(
    [ValidateSet("setup", "prepare", "status", "finalize")]
    [string]$Action = "prepare",
    [string]$ReelId = ""
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $Python = (Get-Command python -ErrorAction Stop).Source
}
$Pipeline = Join-Path $Root "scripts\flow_mcp_pipeline.py"
$OutputRoot = Join-Path $Root "output\google_flow"

function Get-LatestRun {
    if (-not (Test-Path $OutputRoot)) { return $null }
    return Get-ChildItem $OutputRoot -Directory |
        Where-Object { Test-Path (Join-Path $_.FullName "flow_manifest.json") } |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1
}

switch ($Action) {
    "setup" {
        & (Join-Path $Root "scripts\setup_flow_mcp_windows.ps1")
        if ($LASTEXITCODE -ne 0) { throw "Desktop setup failed." }
        break
    }
    "prepare" {
        if (-not (Test-Path $Pipeline)) { throw "Flow pipeline script is missing." }
        $args = @("export-prompts")
        if ($ReelId.Trim()) { $args += @("--reel-id", $ReelId.Trim()) }
        & $Python $Pipeline @args
        if ($LASTEXITCODE -ne 0) { throw "Prompt preparation failed." }
        $run = Get-LatestRun
        if (-not $run) { throw "Prompt export did not create a run folder." }
        Write-Host ""
        Write-Host "Prepared: $($run.FullName)"
        Write-Host "Open the repository in ChatGPT desktop/Codex as a trusted project."
        Write-Host "Ask the local Google Flow MCP agent to execute FLOW_MCP_TASK.md for this run."
        Write-Host "The agent must inspect the current Flow UI and show the full credit cost before submission."
        break
    }
    "status" {
        $run = Get-LatestRun
        if (-not $run) { throw "No prepared Flow run exists. Run: .\scripts\BSK-Flow.ps1 prepare" }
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
            & $Python $Pipeline validate-clips --run-dir $run.FullName
            if ($LASTEXITCODE -ne 0) { throw "Downloaded scenes failed validation." }
            Write-Host "All scenes pass clip validation. Run finalize when ready."
        }
        break
    }
    "finalize" {
        $run = Get-LatestRun
        if (-not $run) { throw "No prepared Flow run exists." }
        & $Python $Pipeline validate-clips --run-dir $run.FullName
        if ($LASTEXITCODE -ne 0) { throw "Clip validation failed; finalization stopped." }
        & $Python $Pipeline finalize --run-dir $run.FullName
        if ($LASTEXITCODE -ne 0) { throw "Finalization stopped safely. Check the generated QA reports." }
        Write-Host ""
        Write-Host "REVIEW KIT READY (NOT PUBLISHED): $($run.FullName)"
        break
    }
}
