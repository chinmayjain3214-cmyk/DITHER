# DITHER 0.9.0

Local ASCII art studio for Windows x64. This unsigned release candidate includes a native desktop app, source, test fixtures, two fonts and local people models. No account, uploads or network service is required.

## Start

Run **DITHER-0.9.0-Setup-x64.exe** from release and choose a folder. Launch DITHER from Start. For portable use, extract the entire portable ZIP and launch DITHER.exe beside _internal. In this workspace the unpacked application is already in dist/DITHER. Windows may flag the unsigned binaries. Follow your device's software policy.

1. Choose Open Image or Open Video, or drop a local file. Precision and Pure ASCII start with source colour over black. Auto Optimize samples the media and chooses initial tone, contrast, density and edge settings.
2. Use the right panel to tune the result. Font px set to Auto follows Columns. The status bar reports the actual integer grid. Double-click a slider to reset it. Each group has a reset arrow. Use the bookmark to save a preset.
3. Open Subject & detail. Select by clicking a colour or dragging a box. Add and Subtract refine the selection. In video, pause on the relevant frame before correcting the selection. Tracking runs forward during playback and export. Clear returns to automatic detection and clears manual corrections.
4. Under Canvas & wallpaper choose Source, a preset or custom dimensions. Fit adds margins, Fill crops and Original ratio derives height from the chosen width. Horizontal and Vertical position the picture. For a brighter look, try Source background around 30–50%.
5. Export to a new file. Full exports re-render from the input. PNG and WebP support alpha. SVG reuses vector glyph shapes. TXT stores the character grid without colours. Hybrid includes a source-pixel blend and requires a raster or movie output. MP4 and WebM preserve the first audio track by default as stereo. GIF has no sound.

Use the mouse wheel to zoom and drag to pan. Middle-drag pans during selection. Hold O to check the original. Use Compare to drag the split. Press 0 for fit, 1 for actual size, F11 or Escape for fullscreen, Space for video playback, Ctrl+O to open, Ctrl+E to export, Ctrl+Z and Ctrl+Y for history, Ctrl+H to return home and Ctrl+, for preferences.

## Live video

Open Camera lists devices. Select a device, resolution and rate, then click **Start camera**. Camera capture requires Windows desktop camera permission. Use Snapshot for a still or Record for a silent MP4. Adaptive adjusts the live raster size. Stop outputs before unplugging. Stop camera, Home, opening another file or quitting releases the device. The app does not capture microphone audio.

For a virtual output install **DITHER-0.9.0-Camera-x64.exe** separately with administrator rights, then restart the receiving app. This optional DirectShow filter occupies the standard Unity Capture registration and refuses to replace an existing installation. Click DITHER Camera during capture, then select DITHER Camera in a 64-bit DirectShow client. Waiting means no active receiver has accepted the frames. Stop output explicitly. Uninstall the camera separately from Windows Installed apps after closing clients. Registration and compatibility still need end-user verification.

## Local data

Preferences, preset settings and rotating diagnostic logs live under %LOCALAPPDATA%\Dither. Recent paths are opt-in. Crash recovery by default stores the open file path and editing settings until clean close. Both are independently configurable in Preferences. No webcam frames go into these files. Uninstall preserves personal settings. Use DITHER_HOME to relocate this directory.

See KNOWN_ISSUES.md and THIRD_PARTY_LICENSES.md before distribution. The source repository also includes BUILD_INSTRUCTIONS.md, ARCHITECTURE.md, TESTING.md, PROGRESS.md, screenshots under qa/desktop and example exports under examples.
