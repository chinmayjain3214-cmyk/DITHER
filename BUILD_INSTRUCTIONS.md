# Build and launch on Windows x64

Use Windows 11 x64, Python 3.13 x64 on PATH, PowerShell and 7-Zip installed at its standard Program Files location. The tested development host had 16 GB RAM and about 30 GB free on D. Use a local workspace with a few GB free. Source, fonts, ONNX weights, examples, tests and bootstrap scripts are in this repository. Dependencies are fetched only during setup.

From the repository root in PowerShell, run the following commands.

    .\tools\setup.ps1
    .\.venv\Scripts\python.exe main.py

Setup builds a local environment, installs requirements.txt, builds native/render.dll via Zig, verifies the pinned NSIS and Unity Capture downloads and extracts the installer compiler under .cache. No device registration is performed. If a compiler is blocked by an application sandbox, use a normal authorized Windows development shell. The build does not require disabling antivirus or changing Windows execution policy. Run .\tools\native.ps1 after editing native/render.c or native/match.cl.

## Validation

    .\tools\check.ps1
    .\.venv\Scripts\python.exe -m tools.benchmark
    .\.venv\Scripts\python.exe -m tools.orbit
    .\.venv\Scripts\python.exe -m tools.acceptance
    .\.venv\Scripts\python.exe -m tools.motion_qa

The first command runs regressions, generates local fixtures and launches the UI briefly. Screenshots are written under qa/v1. The second command benchmarks synthetic and licensed inputs including a two-minute movie. The third builds the original ringed-planet test scene and renders its still and six-second video. The fourth measures the automatic portrait and cat results, renders the automatic orbit sample when the source exists, and checks ten minutes of VFR media with 48 kHz AAC. It compares the saved 0.9.0 reference files when available. The final command measures simulated 720p Qt delivery and verifies the original scrolling scene. Generated QA and sample files use fixed filenames. Run in a clean checkout to keep earlier evidence intact. No physical camera is opened by these commands.

Run .\tools\check_camera.ps1 to verify DirectShow output. The test loads the pinned DLL by absolute path on an isolated unregistered channel (slot 74) and checks both coloured quadrant patterns using the negotiated bitmap orientation. It refuses to run on a registered or occupied test channel. It leaves the main DITHER Camera channel alone.

## Release

    .\.venv\Scripts\python.exe tools\package.py

PyInstaller reads DITHER-release.spec and rebuilds dist-v1/DITHER. The older dist/DITHER remains untouched. Keep unrelated files outside this generated directory. The packaging step gathers legal notices, compiles two Unicode NSIS installers, writes the portable ZIP and creates release/SHA256SUMS-1.0.1.txt. Options --freeze-only and --installer-only split those stages. Add --studio-only to leave the unchanged DITHER Camera 1.0.0 installer in place. Rebuilding replaces only the current generated dist-v1/DITHER tree. Qt and FFmpeg remain replaceable DLLs. No signing certificate is configured.

To test the frozen executable in isolation, create a fresh directory with portrait.png from tests/astronaut.png and input.mp4 from qa/v1. Set DITHER_HOME to a temporary settings directory. Run DITHER.exe --verify followed by the full fixture directory path. The runner writes screenshots, still.png, converted.mp4 and passed.json there. It opens no physical camera. For normal use run dist-v1\DITHER\DITHER.exe with no flags or pass one local media path.

The optional DITHER Camera installer needs administrator rights. It targets x64 DirectShow. Close camera clients and uninstall it separately in Installed apps. The studio installer is per-user. See KNOWN_ISSUES.md for outstanding checks.

## Source snapshot and integrity

After committing the reviewed source and test evidence, run these commands in PowerShell from the repository root. Use the version matching the installers. The source archive excludes generated binaries and local caches. Setup rebuilds the native library.

    git archive --format=zip --prefix=DITHER-1.0.1/ --output=release/DITHER-1.0.1-Source.zip HEAD
    Get-ChildItem release/DITHER-1.0.1-* -File | Sort-Object Name | ForEach-Object { (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant() + ' ' + $_.Name } | Set-Content release/SHA256SUMS-1.0.1.txt -Encoding ascii
