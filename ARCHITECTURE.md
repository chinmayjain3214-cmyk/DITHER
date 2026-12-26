# Architecture

DITHER is a native Windows x64 desktop application. The host had Python 3.13 and no installed Rust, Visual Studio C++ compiler, Node package manager or FFmpeg command. Qt Widgets, PyAV, OpenCV, Pillow, NumPy and a project-local C compiler provide native media processing without a webview, JavaScript bridge or external service. Frames stay in contiguous local arrays. The project does not use the suggested Tauri stack.

## Editor and concurrency

- main.py configures the Qt palette, taskbar identity, fonts and rotating logs. studio.py owns the open media, undo/redo, shortcuts, presets and workspace transitions. panel.py builds the adjustment and export controls. canvas.py projects a depth-tested parametric trefoil into a character grid, and manages editor pan, zoom, comparison and normalized masks.
- config.py holds the serializable Settings dataclass and local preferences. Presets omit per-file regions. File recovery excludes live camera data. Settings are written to a temporary file before replacement.
- jobs.py serializes preview requests, drops superseded work and checks cancellation between major stages. Changes are debounced for 85 ms. The main thread presents QImages. A separate export worker supports pause and cancellation, and each renderer owns its temporal state. The landing timer stops when hidden, minimized or motion is disabled.

## Rendering

1. stills.py applies EXIF orientation and converts embedded profiles to sRGB where supported. video.py uses stream sample aspect ratio and rotation. A uniform scale and translation feed both the original comparison and the artwork. Fit, Fill and Original ratio determine placement. The cell grid uses actual advances, ascent, descent, user spacing and selected pixel size. Partial edge cells clip to the content box.
2. atlas.py oversamples the selected font fourfold and measures coverage, optical density, spatial response, moments, texture and stroke descriptors. The cache retains twelve configurations. Unsupported characters are skipped. Braille has a dedicated dot atlas. Precision and Classic use the same matcher with distinct character sets. Custom uses the supported unique printable characters of the input.
3. vision.py estimates subject importance on a small copy. Optional local ONNX models detect faces and people. Colour distinctness from the border, contrast and a spatial prior cover other objects. A click floods a colour-connected component. Boxes support positive and negative masks. Dense backward optical flow propagates selections and masks. A high frame-difference score resets history. Manual video corrections are reapplied at their display timestamps.
4. engine.py prefilters and resamples each cell to 4 × 4. A tone LUT, bilateral smoothing, local equalization with limited residual, background smoothing and unsharp masking prepare luminance and source RGB. Auto Optimize derives its values from percentiles, local noise, edge variation and output width.
5. native/match.cl compiles as OpenCL 1.2 and as ordinary C in native/render.c. Profile controls the density candidate radius or exhaustive search. Contrast-normalized patch response, shape moments, foreground importance, edge power and temporal hysteresis affect the choice. Colour uses local means and luminance covariance with bounded coverage compensation. The background is an intentional cell fill. Only Hybrid blends original pixels.
6. backend.py shares a serialized GPU queue and reusable device buffers. CPU fallback divides work over up to eight native calls. The multithreaded raster stage paints directly to a final RGBA bitmap without an expanded grid of glyph images. Interactive proxies match the same cells with reduced atlas and output raster sizes. Full export uses original media and the actual output dimensions.

## Streams and output

PyAV decodes with D3D11 when available. A streaming loop preserves display times, uses one pending picture to derive variable frame intervals and resamples the first audio track for AAC or Opus. H.264 preferences include NVENC, Intel Quick Sync and libx264. VP9 and GIF use CPU encoders. Auto can retry a failed hardware conversion on CPU. Atomic destination-side temporary files are validated before replacement. SVG serializes repeated vector paths and separate cell fills. TXT writes Unicode cell data.

Capture has a single-slot latest-frame queue. Recording and virtual output sample the latest completed render from independent timed workers. The optional camera is a separately installed Unity Capture x64 DirectShow filter. virtual.py sends RGBA8 frames through named Windows session objects. native/check_filter.c tests the actual filter with the Windows sample grabber.

[MFCreateVirtualCamera](https://learn.microsoft.com/en-us/windows/win32/api/mfvirtualcamera/nf-mfvirtualcamera-mfcreatevirtualcamera) requires build 22000 or later and appends Windows Virtual Camera to the friendly name. DirectShow was selected to permit the exact requested device name and cover compatible Windows 10 configurations. This limits discovery to compatible clients. No kernel driver or system security changes are needed.
