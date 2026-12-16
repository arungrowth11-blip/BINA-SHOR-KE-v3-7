# Single local entry point for zero-credit Creator Factory preparation and gated finishing.
# Examples:
#   .\scripts\BSK-Flow.ps1 doctor
#   .\scripts\BSK-Flow.ps1 start -ReelId bsk_v4_left_spoon_01
#   .\scripts\BSK-Flow.ps1 status -RunDir output\google_flow\<run>
param(
    [ValidateSet("start", "setup", "prepare", "status", "validate", "finalize", "doctor", "batch-fingerprint", "validate-batch", "record-job", "mark-uncertain", "resolve-uncertain", "metricool-template", "metricool-import", "descript-validate")]
    [string]$Action = "start",
    [string]$ReelId = "",
    [string]$RunDir = "",
    [string]$CsvPath = "",
    [string]$SceneId = "",
    [string]$JobId = "",
    [string]$JobStatus = ""
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Pipeline = Join-Path $Root "scripts\flow_mcp_pipeline.py"
$Control = Join-Path $Root "scripts\factory_control.py"
$Tracking = Join-Path $Root "scripts\flow_batch_tracking.py"
$Metricool = Join-Path $Root "scripts\metricool_analytics.py"
$DescriptReview = Join-Path $Root "scripts\descript_transcript_review.py"
$SetupScript = Join-Path $Root "scripts\setup_flow_mcp_windows.ps1"

function Resolve-Python {
    $candidate = Join-Path $Root ".venv\Scripts\python.exe"
    if (Test-Path $candidate) { return $candidate }
    $command = Get-Command python -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    return $null
}

function Get-SelectedRun {
    if ($RunDir.Trim()) {
        $resolved = Resolve-Path -LiteralPath $RunDir -ErrorAction SilentlyContinue
        if (-not $resolved -or -not (Test-Path $resolved.Path -PathType Container)) {
            throw "Requested run folder does not exist: $RunDir"
        }
        return Get-Item $resolved.Path
    }
    $outputRoot = Join-Path $Root "output\google_flow"
    if (-not (Test-Path $outputRoot)) { return $null }
    $candidates = @()
    foreach ($directory in (Get-ChildItem $outputRoot -Directory)) {
        $manifestPath = Join-Path $directory.FullName "flow_manifest.json"
        if (-not (Test-Path $manifestPath)) { continue }
        try {
            $manifest = Get-Content $manifestPath -Raw | ConvertFrom-Json
            $created = $directory.CreationTimeUtc
            if ($manifest.created_at_ist) {
                try { $created = [DateTimeOffset]::Parse([string]$manifest.created_at_ist).UtcDateTime } catch {}
            }
            $candidates += [PSCustomObject]@{ Directory = $directory; CreatedAt = $created; CreatedOnDisk = $directory.CreationTimeUtc }
        } catch { Write-Warning "Ignoring unreadable Flow manifest: $manifestPath" }
    }
    $latest = $candidates | Sort-Object @{ Expression = "CreatedAt"; Descending = $true }, @{ Expression = "CreatedOnDisk"; Descending = $true } | Select-Object -First 1
    if ($latest) { return $latest.Directory }
    return $null
}

function Invoke-CheckedPython([string[]]$Arguments, [string]$FailureMessage) {
    $python = Resolve-Python
    if (-not $python) { throw "Python 3.11+ not found. Run: .\scripts\BSK-Flow.ps1 setup" }
    $result = & $python @Arguments 2>&1
    $exitCode = $LASTEXITCODE
    $result | ForEach-Object { Write-Host $_ }
    if ($exitCode -ne 0) { throw $FailureMessage }
}

function Invoke-Doctor {
    Invoke-CheckedPython @($Control, "doctor") "Local prerequisites are missing. Run setup, then doctor again."
}

function Invoke-SourceValidation {
    $arguments = @($Control, "validate")
    if ($ReelId.Trim()) { $arguments += @("--reel-id", $ReelId.Trim()) }
    Invoke-CheckedPython $arguments "Source manifest has quality or owner-approval blockers; no prompts or jobs were prepared."
}

function Invoke-Prepare {
    Invoke-Doctor
    Invoke-SourceValidation
    $python = Resolve-Python
    $pipelineArgs = @($Pipeline, "export-prompts")
    if ($ReelId.Trim()) { $pipelineArgs += @("--reel-id", $ReelId.Trim()) }
    $pipelineOutput = & $python @pipelineArgs 2>&1
    $pipelineExitCode = $LASTEXITCODE
    $pipelineOutput | ForEach-Object { Write-Host $_ }
    if ($pipelineExitCode -ne 0) { throw "Prompt/handoff preparation failed. No Flow job was submitted." }
    $runLine = $pipelineOutput | ForEach-Object { "$_" } | Where-Object { $_ -like "RUN_DIR=*" } | Select-Object -Last 1
    if (-not $runLine) { throw "Prompt export did not report its exact run folder." }
    $runPath = $runLine.Substring("RUN_DIR=".Length).Trim()
    if (-not (Test-Path $runPath -PathType Container)) { throw "Prompt export run folder does not exist: $runPath" }
    Write-Host "Prepared zero-credit local handoffs: $runPath"
    Write-Host "Next: review script/voice gates, itemized live Flow cost, and the explicit batch approval file."
    Write-Host "No generation job, schedule, or social post was submitted."
}

switch ($Action) {
    "setup" {
        & $SetupScript
        if (-not $?) { throw "Desktop setup failed. No Flow job was submitted." }
    }
    "doctor" { Invoke-Doctor }
    "validate" {
        if ($RunDir.Trim()) {
            $run = Get-SelectedRun
            $python = Resolve-Python
            if (-not $python) { throw "Python 3.11+ not found. Run setup first." }
            Invoke-CheckedPython @($Pipeline, "validate-clips", "--run-dir", $run.FullName) "Downloaded scene validation failed."
        } else { Invoke-SourceValidation }
    }
    "start" { Invoke-Prepare }
    "prepare" { Invoke-Prepare }
    "status" {
        $python = Resolve-Python
        if (-not $python) { throw "Python 3.11+ not found. Run setup first." }
        $arguments = @($Control, "status")
        $run = Get-SelectedRun
        if ($run) { $arguments += @("--run-dir", $run.FullName) }
        Invoke-CheckedPython $arguments "Could not read local Flow run status."
        if ($run) {
            $manifest = Get-Content (Join-Path $run.FullName "flow_manifest.json") -Raw | ConvertFrom-Json
            $clips = Join-Path $run.FullName "flow_clips"
            $found = 0
            for ($i = 1; $i -le [int]$manifest.expected_scene_count; $i++) {
                if (Test-Path (Join-Path $clips ("scene_{0:D2}.mp4" -f $i))) { $found++ }
            }
            Write-Host "Downloaded scene files: $found / $($manifest.expected_scene_count)"
            if ($found -eq [int]$manifest.expected_scene_count) {
                Invoke-CheckedPython @($Pipeline, "validate-clips", "--run-dir", $run.FullName) "Downloaded scenes failed clip validation."
            }
        }
    }
    "batch-fingerprint" {
        $run = Get-SelectedRun
        if (-not $run) { throw "No Flow run selected." }
        Invoke-CheckedPython @($Tracking, "fingerprint", "--run-dir", $run.FullName) "Could not calculate the itemized batch fingerprint."
    }
    "validate-batch" {
        $run = Get-SelectedRun
        if (-not $run) { throw "No Flow run selected." }
        Invoke-CheckedPython @($Tracking, "validate", "--run-dir", $run.FullName) "Exact live settings/cost/owner approval did not pass. Do not submit."
    }
    "record-job" {
        $run = Get-SelectedRun
        if (-not $run -or -not $SceneId.Trim() -or -not $JobId.Trim() -or -not $JobStatus.Trim()) { throw "record-job requires -RunDir, -SceneId, -JobId and -JobStatus." }
        Invoke-CheckedPython @($Tracking, "record-job", "--run-dir", $run.FullName, "--scene-id", $SceneId, "--job-id", $JobId, "--status", $JobStatus) "Flow job receipt was not recorded. No remote operation was attempted."
    }
    "mark-uncertain" {
        $run = Get-SelectedRun
        if (-not $run -or -not $SceneId.Trim()) { throw "mark-uncertain requires -RunDir and -SceneId." }
        Invoke-CheckedPython @($Tracking, "mark-uncertain", "--run-dir", $run.FullName, "--scene-id", $SceneId) "Could not mark this scene uncertain. Inspect Flow queue manually before any further action."
    }
    "resolve-uncertain" {
        $run = Get-SelectedRun
        if (-not $run -or -not $SceneId.Trim() -or -not $JobId.Trim() -or -not $JobStatus.Trim()) { throw "resolve-uncertain requires -RunDir, -SceneId, -JobId and -JobStatus for the exact existing Flow job." }
        Invoke-CheckedPython @($Tracking, "resolve-uncertain", "--run-dir", $run.FullName, "--scene-id", $SceneId, "--job-id", $JobId, "--status", $JobStatus) "Existing Flow job reconciliation failed. Never submit a replacement while uncertain."
    }
    "metricool-template" {
        $python = Resolve-Python
        if (-not $python) { throw "Python 3.11+ not found. Run setup first." }
        if (-not $CsvPath.Trim()) { $CsvPath = Join-Path $Root "output\metricool_import_template.csv" }
        Invoke-CheckedPython @($Metricool, "--template", $CsvPath) "Could not write the empty normalized Metricool CSV template."
    }
    "metricool-import" {
        if (-not $CsvPath.Trim()) { throw "metricool-import requires -CsvPath pointing to an owner-exported normalized CSV." }
        Invoke-CheckedPython @($Metricool, "--import-csv", $CsvPath) "Metricool CSV import stopped without writing conflicting or invalid data."
    }
    "descript-validate" {
        $run = Get-SelectedRun
        if (-not $run) { throw "descript-validate requires -RunDir pointing to a prepared run." }
        Invoke-CheckedPython @($DescriptReview, "--run-dir", $run.FullName) "Descript transcript is missing or differs from the exact script. Audio/listening approval is still a separate gate."
    }
    "finalize" {
        $python = Resolve-Python
        if (-not $python) { throw "Python 3.11+ not found. Run setup first." }
        $run = Get-SelectedRun
        if (-not $run) { throw "No prepared Flow run exists." }
        Invoke-CheckedPython @($Tracking, "verify-complete", "--run-dir", $run.FullName) "Batch cost approval or completed-job receipt gate failed; finalization remains blocked."
        Invoke-CheckedPython @($Pipeline, "validate-clips", "--run-dir", $run.FullName) "Clip validation failed; finalization stopped."
        $finalArgs = @($Pipeline, "finalize", "--run-dir", $run.FullName)
        Invoke-CheckedPython $finalArgs "Finalization stopped safely. Check the generated QA reports."
        Write-Host "PRIVATE REVIEW KIT READY (NOT PUBLISHED): $($run.FullName)"
    }
}
