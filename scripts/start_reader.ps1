param([ValidateRange(1024,65535)][int]$Port=8011)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'reader_launch.ps1')
$launch = Get-ReaderLaunch $projectRoot
if (-not (Test-Path -LiteralPath $launch.Server)) { throw 'Run .\.venv\Scripts\python.exe scripts/setup_reader.py first.' }
Write-Host "Local reader on the $($launch.Label)."
$arguments = @('-m', (Join-Path $projectRoot 'models/reader/model.gguf'), '--host', '127.0.0.1', '--port', $Port, '-c', '8192', '-np', '1') + $launch.Arguments + @('--alias', 'Qwen3-4B-Q4_K_M', '--jinja', '--reasoning-budget', '0')
& $launch.Server @arguments
