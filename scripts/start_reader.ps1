param([ValidateRange(1024,65535)][int]$Port=8011)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$server = Get-ChildItem -LiteralPath (Join-Path $projectRoot '.runtime/reader') -Filter llama-server.exe -Recurse | Select-Object -First 1
if (-not $server) { throw 'Run .\.venv\Scripts\python.exe scripts/setup_reader.py first.' }
& $server.FullName -m (Join-Path $projectRoot 'models/reader/model.gguf') --host 127.0.0.1 --port $Port -c 8192 -np 1 -t 4 --alias Qwen3-4B-Q4_K_M --jinja --reasoning-budget 0
