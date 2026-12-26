# Verification report • 0.9.0

Host captured on December 26–27, 2026 local time. Windows 11 Home Single Language x64 build 26200, Core i5-13420H, 8 cores / 12 threads, 16 GB RAM, Intel UHD and NVIDIA GeForce RTX 2050 4 GB with driver 546.18. Hardware was read from Windows. Camera enumeration found ACER HD User Facing. Core tests used no physical camera frames.

## Automated results

- 19 unittest tests passed. Run python -m unittest discover -v in the prepared environment. Ruff checks passed. An initial mask test incorrectly sampled a feathered edge, and a wallpaper UI test selected the wrong numbered preset. Both now select their intended targets by geometry or name.
- Render tests cover circles, squares, two font configurations, fit/fill/original, all four styles, transparency, source/gray, hybrid, media-dependent optimization, both ONNX outputs, clipping, CPU/GPU parity, and full-grid versus proxy consistency. An oversized allocation correctly raises a memory error.
- Additional fixtures covered a procedurally generated skyline, fine horizontal lines, a complementary gradient, a small high-contrast object, dark and bright ramps, EXIF rotation and corrupted files. The red fraction of red plus green correlated at 0.99989 with the gradient. The test checks hue across the full width and individual channels in complete cells only. Including a half-filled edge changed red correlation from 0.9704 to 0.9693. Background simplification reduced the average within-cell brightness deviation in the texture strip from 32.76 to 3.02.
- PNG, JPEG and WebP reopened successfully. The lossless PNG matched the renderer's RGBA bytes. SVG parsed with no image element. TXT line lengths and count matched the grid. Interrupted writes preserved existing contents.
- In a twelve-frame translation, a manually selected region followed 88 pixels of motion within the 8-pixel acceptance threshold. The trailing strip was clear. Stationary frames retained their glyphs, a hard cut reset history and a later manual selection took effect at the chosen timestamp.
- A 48-frame VFR clip with alternating intervals and two audio impulses exported to MP4, WebM and GIF. Decoding verified frame count, variable intervals and duration. MP4 and WebM impulse positions were within 40 ms of reference. GIF had no audio. A silent 12 fps conversion decoded to 24 frames. Seek, exact previous/next stepping and cancellation checks passed.
- The simulated desktop capture tests exercised explicit activation, mirror, device switching, disconnection and release. Presets restored the selected settings, recents stayed off and a clean close cleared the recovery path. A synthetic live input recorded a playable MP4. A native unregistered DirectShow graph loaded the production filter via DllGetClassObject, connected a Windows sample grabber and received both red and blue synthetic glyph signals. This proves DLL delivery in the test graph only.
- Native source UI and frozen executable checks passed. The final runner records 13 states covering landing, preferences, image, comparison, mobile, fullscreen, small window, export, missing-file error, video, movie export, camera and narrow camera. Scripted interactions cover loading, style, undo/redo, wallpaper sizing, playback, step and workspace release. The executable opened from another directory and exported local fixtures. See qa/desktop. The physical display was set to 125%. Qt factors 0.8, 1.2 and 1.6 also passed, approximating 100%, 150% and 200% without changing the OS. Review led to resizing the camera list, clearing stale zoom information, improving the trefoil, and correcting the video dialog text.

## Measurements

Raw output is in qa/results.json. Times depend on contention, drivers and input. The engine test used pre-generated moving images and omitted capture, UI and encoding.

| Test | Result |
| --- | --- |
| 1280 × 720 Performance, 100 warm CPU frames | 81.37 fps mean throughput, 11.84 ms median, 19.66 ms p95 |
| Same with RTX 2050 OpenCL matching | 92.08 fps, 10.26 ms median, 18.27 ms p95 |
| First OpenCL render including initialization | 1,048.86 ms |
| 3840 × 2160 Ultra, three warm runs | 36.21–38.98 ms |
| 7680 × 4320 Ultra, three warm runs | 119.98–124.73 ms |
| 8K PNG including rerender | 0.918 s, reopened at requested size, process peak 455.2 MiB |
| Stationary noisy input, changed cells | 10.09% independent vs 0.05% stabilized |
| 120-second VFR CPU export, 384 × 216 | 2,880 frames, 120.020833 s output, 18.69 s encode, 417–434 MiB sampled process working set |

The high-resolution tests used the 512-square NASA fixture, fit on a larger requested canvas with a true full-resolution grid. The first image was rendered at 384 columns and the second at 768. These are output-resolution tests, not native 8K camera decode measurements. The saved portrait at 64 × 64 had RGB correlation 0.9927 and Sobel-magnitude correlation 0.9920 against its source. Mean channels fell from 141.6 / 105.8 / 96.5 to 72.7 / 55.9 / 51.3. Correlation captures structure but understates the darkening caused by empty character areas.

The six-second 1080p orbit sample decoded to 144 frames. The 720p geometric clip used Intel Quick Sync. NVIDIA encoding failed a driver API probe. The CPU H.264 fallback, GPU glyph matching and Intel hardware path were independently exercised. Camera performance cannot be inferred from these numbers.

See KNOWN_ISSUES.md for untested configurations.

## Longer streaming test and package verification

The ten-minute synthetic VFR source with stereo test impulses encoded through the CPU in 108.6 s. Decoding returned all 14,400 pictures and a duration of 600.020833 s. At 21 sample points, process working set ranged from 93.2 to 118 MiB and finished at 110.4 MiB. This separate process ran alongside packaging. See qa/long-run.json. The long run repeated the benchmark's film and export functions at 600 seconds and sampled 20 intervals.

The final Windows x64 executable passed the 13-state verification from a separate working directory. The 0.9.0 per-user installer ran silently on the Windows 11 host in an empty test folder on D. Setup returned 0, created the Start shortcut and versioned uninstall entry, and all 441 installed payload files matched their source SHA-256 values. The installed copy passed all 13 UI states and exports. The uninstaller returned 0. The test directory, shortcut and both generated registry keys were absent afterward. This is a same-machine check. The portable ZIP passed its integrity test for all 553 entries. SHA-256 values matched all three built packages.

A second native DirectShow test after the transport cleanup change received both signals again. The optional installer was compiled but requires administrator access. The development shell had no administrator token, and no machine-wide registration was made. Physical capture remained off. Manual qualification should cover virtual device discovery, frame cadence, privacy, lock release, client switching and removal on a clean machine with an authorized user.
