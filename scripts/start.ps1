param([switch]$CheckOnly, [switch]$Offline, [switch]$Lightweight, [ValidateRange(1024,65535)][int]$Port=8010)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$pythonPath = Join-Path $projectRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 or newer is required.' }
}
& $pythonPath -c "import importlib.util, sys; sys.exit(not all(importlib.util.find_spec(name) for name in 'fastapi uvicorn sklearn rapidfuzz tokenizers onnxruntime'.split()))"
if ($LASTEXITCODE -ne 0) {
    & $pythonPath -m pip install -r requirements.lock
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}
& $pythonPath scripts/validate_data.py
if ($LASTEXITCODE -ne 0) { throw 'Snapshot validation failed.' }
if (-not $CheckOnly) {
    $runtimeOptions = @()
    if ($Offline) { $runtimeOptions += '--offline' }
    if ($Lightweight) { $runtimeOptions += '--lightweight' }
    & $pythonPath scripts/prepare_runtime.py @runtimeOptions
    if ($LASTEXITCODE -ne 0) { throw 'Research runtime preparation failed. Use -Lightweight to skip optional model downloads.' }
    if ($Offline) { $env:FOLIATRACE_OFFLINE = '1' }
    $readerProcess = $null
    $readerServer = Join-Path $projectRoot '.runtime/reader/llama-server.exe'
    $readerModel = Join-Path $projectRoot 'models/reader/model.gguf'
    if (-not $env:LOCAL_MODEL_URL -and (Test-Path -LiteralPath $readerServer) -and (Test-Path -LiteralPath $readerModel)) {
        $readerRunning = $false
        try { $readerRunning = [bool](Invoke-RestMethod -Uri 'http://127.0.0.1:8011/v1/models' -TimeoutSec 2).data } catch {}
        if (-not $readerRunning) {
            . (Join-Path $PSScriptRoot 'reader_launch.ps1')
            $launch = Get-ReaderLaunch $projectRoot
            $readerArguments = @('-m', ('"' + $readerModel + '"'), '--host', '127.0.0.1', '--port', '8011', '-c', '8192', '-np', '1') + $launch.Arguments + @('--alias', 'Qwen3-4B-Q4_K_M', '--jinja', '--reasoning-budget', '0')
            $readerProcess = Start-Process -FilePath $launch.Server -ArgumentList $readerArguments -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $projectRoot '.runtime/reader-stdout.log') -RedirectStandardError (Join-Path $projectRoot '.runtime/reader-stderr.log')
            Write-Host "Starting the installed local AI reader in the background on the $($launch.Label)."
        }
    }
    Write-Host "Opening FoliaTrace Evidence Desk at http://127.0.0.1:$Port (Ctrl+C to stop)."
    try {
        & $pythonPath app.py --port $Port
        if ($LASTEXITCODE -ne 0) { throw 'FoliaTrace stopped with an error.' }
    } finally {
        if ($readerProcess -and -not $readerProcess.HasExited) { Stop-Process -Id $readerProcess.Id }
    }
}
