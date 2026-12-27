# Windows x64. Only the packaging tools need 7-Zip.
param([switch]$AppOnly)
$ErrorActionPreference="Stop"
Set-Location (Split-Path $PSScriptRoot)
New-Item -Force -ItemType Directory .cache\tmp | Out-Null
$env:TEMP=$env:TMP="$pwd\.cache\tmp"
$env:PIP_CACHE_DIR="$pwd\.cache\pip"
if (!(Test-Path .venv\Scripts\python.exe)) {
    python -c "import sys; assert sys.version_info[:2] == (3,13) and sys.maxsize > 2**32"
    if ($LASTEXITCODE -ne 0) {throw "Use Python 3.13 x64"}
    python -m venv .venv
}
.venv\Scripts\python -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
if ($LASTEXITCODE -ne 0) {throw "Dependency setup failed"}
& .\tools\native.ps1
if ($AppOnly) { return }
function Get-DitherDependency([string]$Url,[string]$File,[string]$Expected) {
    if (!(Test-Path -LiteralPath $File)) {
        .venv\Scripts\python -c "import urllib.request as u,sys; u.urlretrieve(sys.argv[1],sys.argv[2])" $Url $File
        if ($LASTEXITCODE -ne 0) {throw "Download failed for $File"}
    }
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash -ne $Expected) {
        throw "Unexpected SHA256 for $File. Verify the upstream distribution."
    }
}
Get-DitherDependency "https://github.com/electron-userland/electron-builder-binaries/releases/download/nsis-3.0.4.1/nsis-3.0.4.1.7z" ".cache\nsis.7z" "9877DF902530F96357D13A7A31AE2B9DF67F48B11FFC9A1700A7C961574EC5FA"
Get-DitherDependency "https://raw.githubusercontent.com/schellingb/UnityCapture/3ed54c325e0ad71afcf4f246c07e5e17b3d7f2d2/Install/UnityCaptureFilter64.dll" ".cache\UnityCaptureFilter64.dll" "72812F5363D8ECB45632253F8C8C888844B1B62E27616F3C8CC21064CCDE25E5"
& "$env:ProgramFiles\7-Zip\7z.exe" x .cache\nsis.7z '-o.cache\nsis' -y
if ($LASTEXITCODE -ne 0) {throw "NSIS extraction failed"}
