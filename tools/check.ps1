$ErrorActionPreference="Stop"
Set-Location (Split-Path $PSScriptRoot)
$env:DITHER_HOME="$pwd\qa\tmp\profile"
$env:TEMP=$env:TMP="$pwd\.cache\tmp"
New-Item -ItemType Directory -Force qa\desktop | Out-Null
.venv\Scripts\python -m unittest discover -v
if ($LASTEXITCODE -ne 0) {throw "Unit or integration test failed"}
Copy-Item tests\astronaut.png qa\desktop\portrait.png
.venv\Scripts\python -c "from tests.test_video import film; film('qa/desktop/input.mp4')"
if ($LASTEXITCODE -ne 0) {throw "Fixture encoding failed"}
.venv\Scripts\python main.py --verify qa/desktop
if ($LASTEXITCODE -ne 0) {throw "UI verification failed"}
