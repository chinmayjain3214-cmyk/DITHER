$ErrorActionPreference="Stop"
Set-Location (Split-Path $PSScriptRoot)
$env:ZIG_GLOBAL_CACHE_DIR="$pwd\.cache\zig"
$env:ZIG_LOCAL_CACHE_DIR="$pwd\.cache\ziglocal"
$env:TEMP=$env:TMP="$pwd\.cache\tmp"
.venv\Scripts\python -m ziglang cc -O2 -mcpu=baseline -o .cache/check_filter.exe native/check_filter.c -lole32 -lstrmiids -luuid
if ($LASTEXITCODE -ne 0) {throw "DirectShow test compile failed"}
.venv\Scripts\python -m tools.check_filter
if ($LASTEXITCODE -ne 0) {throw "DirectShow frame delivery failed"}
