$ErrorActionPreference="Stop"
Set-Location (Split-Path $PSScriptRoot)
$env:DITHER_HOME="$pwd\qa\tmp\v1-profile"
$env:TEMP=$env:TMP="$pwd\.cache\tmp"
New-Item -ItemType Directory -Force qa\v1 | Out-Null
.venv\Scripts\python -m unittest discover -v
if ($LASTEXITCODE -ne 0) {throw "Unit or integration test failed"}
Copy-Item tests\astronaut.png qa\v1\portrait.png
.venv\Scripts\python -c "from tests.test_video import film; film('qa/v1/input.mp4')"
if ($LASTEXITCODE -ne 0) {throw "Fixture encoding failed"}
.venv\Scripts\python main.py --verify qa/v1
if ($LASTEXITCODE -ne 0) {throw "UI verification failed"}
