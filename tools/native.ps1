$ErrorActionPreference="Stop"
Set-Location (Split-Path $PSScriptRoot)
$env:ZIG_GLOBAL_CACHE_DIR="$pwd\.cache\zig"
$env:ZIG_LOCAL_CACHE_DIR="$pwd\.cache\ziglocal"
$env:TEMP=$env:TMP="$pwd\.cache\tmp"
New-Item -Force -ItemType Directory $env:TEMP | Out-Null
.venv\Scripts\python -m ziglang cc -shared -O3 -mcpu=baseline -ffp-contract=off -o native/render.dll native/render.c
if ($LASTEXITCODE -ne 0) { throw "Native build failed" }
