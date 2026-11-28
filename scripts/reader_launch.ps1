# Which llama.cpp build runs the local reader. A discrete GPU (NVIDIA, AMD or Intel Arc, through Vulkan)
# runs Qwen3-4B several times faster; without one, or with FOLIATRACE_CPU_ONLY set, the pinned CPU build runs.
function Get-ReaderLaunch([string]$ProjectRoot) {
    $cpu = Join-Path $ProjectRoot '.runtime/reader/llama-server.exe'
    $gpu = Join-Path $ProjectRoot '.runtime/reader-gpu/llama-server.exe'
    $threads = [string][Math]::Max(2, [Math]::Min(8, [Environment]::ProcessorCount - 2))
    if (-not $env:FOLIATRACE_CPU_ONLY -and (Test-Path -LiteralPath $gpu)) {
        $listing = Join-Path $ProjectRoot '.runtime/reader-devices.txt'
        try {
            Start-Process -FilePath $gpu -ArgumentList '--list-devices' -NoNewWindow -Wait -RedirectStandardOutput $listing -RedirectStandardError ($listing + '.err')
            $lines = @(Get-Content -LiteralPath $listing -ErrorAction SilentlyContinue) + @(Get-Content -LiteralPath ($listing + '.err') -ErrorAction SilentlyContinue)
            foreach ($line in $lines) {
                if ($line -match '^\s*(Vulkan\d+):\s*(.+?)\s*\((\d+) MiB') {
                    $device, $name, $memory = $Matches[1], $Matches[2], [int]$Matches[3]
                    # Integrated graphics share system memory and are no faster than the CPU here.
                    if ($memory -ge 3500 -and $name -notmatch 'UHD|Iris|Intel\(R\) (HD )?Graphics|Radeon\(TM\)( \w+)? Graphics|Vega \d|Basic Render') {
                        Set-Content -LiteralPath (Join-Path $ProjectRoot '.runtime/reader-device.txt') -Value "GPU ($name)" -Encoding ascii
                        return @{ Server = $gpu; Arguments = @('--device', $device, '-ngl', '99', '-t', $threads); Label = "GPU ($name)" }
                    }
                }
            }
        } catch {}
    }
    if (Test-Path -LiteralPath (Join-Path $ProjectRoot '.runtime')) { Set-Content -LiteralPath (Join-Path $ProjectRoot '.runtime/reader-device.txt') -Value 'CPU' -Encoding ascii }
    return @{ Server = $cpu; Arguments = @('-t', $threads); Label = 'CPU' }
}
