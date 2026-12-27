# DITHER 1.0.1 for Windows x64

DITHER turns local images, movies and live camera frames into character artwork. It includes both fonts and the local face and person models. Processing works offline without an account.

## Launch

Run **DITHER-1.0.1-Setup-x64.exe** in release and choose a folder. Start DITHER from the Start menu. For portable use, extract the whole portable ZIP and keep DITHER.exe beside _internal. This workspace also has a ready-to-run copy in dist-v1/DITHER. The builds are unsigned. Follow your device's software policy.

## Simple

On first launch **SIMPLE** is selected. Use the arrow keys or click the selector to change modes. DITHER remembers the last choice.

- **Open Image** or drop an image. DITHER chooses the character grid and colour settings. Drag the Compare Original divider to inspect the result. Save Image writes a lossless PNG at the oriented source size.
- **Open Video** starts analysis and conversion. After the progress bar finishes, play or seek through the encoded movie. Save Video copies that MP4 to your chosen location without a second encode. Save before returning Home, opening another file or exiting. These actions discard the temporary movie. You can cancel and retry a conversion.
- **Open Camera** starts the first available camera immediately. Windows camera permission is required. Switch Camera cycles through detected devices. Snapshot saves a PNG. Record starts a silent MP4 after you choose a filename. Virtual camera output starts only on your command. Home, switching media and closing the application release the device and stop outputs.

## Advanced

Switch inside the editor to fine-tune the automatic settings. Returning to Simple keeps the manual adjustments and undo history for that source. The automatic movie can finish in the background during editing. Let it finish or cancel it to free the export queue before exporting your manual version.

1. Use the right panel for Precision, Classic, Braille or Custom characters. Font px set to Auto follows Columns. The footer shows the actual grid. Double-click a slider to reset it. Use the bookmark to save a preset.
2. In Subject & detail, choose Select and click a colour or drag a box. Use Add and Subtract to refine it. Pause a video before selecting. Corrections take effect from the chosen timestamp forward. Clear returns to automatic detection and removes manual corrections.
3. In Canvas & wallpaper choose Source, a preset or custom dimensions. Fit adds margins, Fill crops and Original ratio derives height from width. Horizontal and Vertical position the picture. Adjust Source background intensity for brighter or darker cells.
4. Export to a new file. PNG and WebP support alpha. SVG reuses glyph outlines and cell fills. TXT stores the Unicode grid without colours. Hybrid blends source pixels and requires a raster or movie format. MP4 preserves compatible AAC packets and converts other supported audio to stereo AAC. WebM uses Opus. GIF has no audio. DITHER uses the first audio track.
5. In Camera choose the device, resolution and rate, then press Start camera. Adaptive varies render resolution. Mirror flips the input. No microphone is captured.

Use the wheel to zoom and drag to pan in Advanced. Middle-drag pans during selection. Hold O to inspect the original, 0 to fit and 1 for actual size. F11 toggles fullscreen and Escape exits it. Space plays or pauses video. Ctrl+O opens a file, Ctrl+E saves or exports, Ctrl+Z and Ctrl+Y navigate history and Ctrl+H returns Home. Preferences are available on Home or in Advanced with Ctrl+,.

## Optional virtual output

DITHER 1.0.1 fixes upside-down output in camera clients. If DITHER Camera is already installed, keep it. Close the old studio, launch 1.0.1 and restart virtual output. Mirror changes left and right only.

For a new virtual camera installation, run **DITHER-1.0.0-Camera-x64.exe** separately with administrator approval. This DirectShow filter uses the Unity Capture registration and refuses to overwrite an existing installation. Restart the receiving app. While capturing, choose Start Virtual Camera in Simple or DITHER Camera in Advanced. Select **DITHER Camera** in a 64-bit DirectShow client. Waiting means no receiver has accepted the frames. Stop the output before closing the client. Remove the camera separately from Windows Installed apps after closing clients. Registration and external client support still need hardware qualification.

### Green camera preview in a calling app

A green pattern with a message about image data means the camera filter is waiting for frames. Selecting DITHER Camera in the calling app alone does not start DITHER's output.

1. Save any current edit. In Advanced, choose Camera, select the physical camera and press **Start camera**. Wait for a moving ASCII preview. Click **DITHER Camera** next to Record. The button changes to **Stop virtual**.
2. In Simple, use **Open Camera** and then **Start Virtual Camera** instead.
3. Keep DITHER on Camera. You can minimize its window. Home, an image or a video ends camera output. Check for **VIRTUAL ON** or **Virtual camera live** while the calling app has its camera enabled.
4. If DITHER stays at **VIRTUAL WAITING**, keep output running and toggle the calling app's camera off and on. Check that DITHER Camera is selected. If the green display persists, note DITHER's status and whether its own preview is moving.

## Local data and recovery

Preferences, presets and rotating logs live in %LOCALAPPDATA%\Dither. Recent paths are opt-in. Recovery stores the open file path and settings until clean close. Preferences controls both features. No camera frames are stored in these files. Uninstall preserves personal settings. DITHER_HOME relocates the profile. DITHER_CACHE sets a custom movie scratch folder. Use a local drive with free space for the temporary movie and saved copy. Abandoned conversion files are checked on next launch.

Read KNOWN_ISSUES.md and THIRD_PARTY_LICENSES.md before distribution. The source includes BUILD_INSTRUCTIONS.md, ARCHITECTURE.md, TESTING.md, PROGRESS.md, screenshots in qa/v1 and example exports in examples/v1.
