# Windows web setup verification

The 1.0.1 web installer was exercised on Windows 11 x64 in a fresh folder with spaces in its name. It downloaded the embedded Python distribution and seven Windows wheels, verified all eight digests and created a Start menu shortcut. Launching the shortcut target with its configured arguments and the verification flag passed all 25 desktop checks using test media. The per-user uninstall removed the test folder, Start menu shortcut and Installed apps entry. No physical webcam or meeting was used. Clean-machine qualification remains open.

The full suite passed 38 tests. The four web setup cases cover a valid wheel, a modified download, an invalid archive path and an unapproved package host. The tests use in-memory archives. Ruff formatting and lint checks passed. See [build instructions](BUILD_INSTRUCTIONS.md) to repeat the tests.

# DITHER 1.0.1 orientation verification

The user's Google Meet screenshot showed an upright DITHER preview and an upside-down virtual feed. The old test used solid colours and could detect transport failure but missed row reversal. The installed camera filter matched the pinned binary by SHA-256. Its positive-height RGB bitmap expects the bottom row first.

The revised native sample grabber reads the connected bitmap format and checks four corners in display order. The test loads the same DLL on unregistered slot 74, separate from the active camera channel. It alternates two synthetic character frames, each with four distinct quadrant colours.

| Input to virtual sender | Displayed quadrants, top row / bottom row | Result |
| --- | --- | --- |
| 1280 × 720 before fix | BY / RG and RY / BG | Failed as expected, both vertically reversed |
| 1280 × 720 after fix | RG / BY and BG / RY | Passed |
| 640 × 480 after fix | RG / BY and BG / RY | Passed |
| 1920 × 1080 after fix | RG / BY and BG / RY | Passed |

The receiver negotiated 1920 × 1080 RGB24 for all runs. R, G, B and Y denote red, green, blue and yellow. The sender now copies rows in reverse order directly into the mapped output. The studio image stays unchanged. A unit test also covers already-mirrored input, channel preservation, source immutability and clearing on stop.

All 34 tests and 25 packaged desktop checks passed. Ruff passed. The virtual camera module embedded in DITHER.exe matched the compiled source from the regression run. The native loopback used synthetic data only. No physical capture or live meeting was opened. A live Google Meet retest after this patch remains unverified.

Follow-up connection test with the 1.0.1 sender and the matching DirectShow DLL passed. The isolated receiver opened first and sat for 500 ms without a sender. Starting the live output worker delivered both expected patterns. After closing the receiver, the worker cleared its ready flag and the second receiver received both patterns without restarting the sender. The worker released its thread on stop. The test replaces device enumeration and uses only the unregistered test channel. This verifies the local connection sequence. Live Meet video remains unverified.

---

# DITHER 1.0.0 verification report

Local Windows x64 release candidate. Host configuration was Windows 11 build 26200, Core i5-13420H, 16 GB RAM, Intel UHD, RTX 2050 4 GB and NVIDIA driver 546.18. The prior report is preserved below. All results in this section refer to the 1.0.0 implementation.

## Acceptance summary

- **33 tests passed in 12.113 seconds** in the final unittest run. None skipped. Ruff format and lint passed, and pip check found no broken requirements. InvalidDataError and ValueError were deliberately exercised by broken movie and image tests. OpenCV 5 emitted a detector target warning. The face and person outputs passed independent assertions.
- **25 native screen states** captured in qa/v1, including Simple and Advanced landing, narrow windows, loading, progress, both editors, original comparison, fullscreen, phone wallpaper, export, preferences, error and live fixtures. See [the captured list](qa/v1/passed.json). Native, offscreen and high-scale reviews led to keyboard navigation fixes, a narrow camera layout, a loading animation, a clear save state and corrected export descriptions. The small-window runs included 800 × 540 landing and 812 × 540 simulated camera views.
- Simple first launch, persisted mode, switching while loading, repeated changes with retained source and history, custom typing, export guard, PNG pixel equality, MP4 byte equality, single in-flight encode, cancellation, retry, pause, abort, interrupted writes and dead-session cleanup were exercised. Simulated insufficient storage preserved the previous file. A locked active session survived the cleanup scan.
- Coverage includes a 1 × 1 source, portrait, cat, coloured skyline, gradients, geometric test patterns, animated landscape, scrolling game-style scene, malformed files, EXIF orientation, CPU fallback, OpenCL parity, geometry, masks, still formats and all movie formats. A hard cut resets history. Tests cover short manual correction replay and a textured selection returning at a new position after a two-frame obstruction. These examples do not establish general object identity.
- The engine and the experience coordinator are shared. Interactive image saves use exact pixels when available. A separate large-source exercise opened the earlier 7680 × 4320 test export in Simple. The 1800 × 1012 proxy appeared in 0.852 s. Saving took 0.928 s. Every full-size RGBA byte matched a fresh independent render. The validation process peaked at 1078 MiB while holding the input, saved image and reference. See [large.json](qa/v1/large.json).

## Render comparisons

Both versions used the same two input files. The old outputs are saved under qa/v1 as astronaut-090.png and chelsea-090.png. The automatic 1.0.0 results are in examples/v1. For measurement, each source and result was area-resized to 64 × 64. MAE is mean absolute RGB channel error on a 0–255 scale. Edge correlation compares Sobel magnitude. See [acceptance.json](qa/v1/acceptance.json).

| Image and automatic settings | RGB correlation | Edge correlation | MAE | Mean output channel |
| --- | ---: | ---: | ---: | ---: |
| NASA portrait 0.9.0 | 0.9456 | 0.9199 | 79.03 | 35.60 |
| NASA portrait 1.0.0 | 0.9945 | 0.9899 | 37.98 | 77.16 |
| Chelsea 0.9.0 | 0.7702 | 0.6126 | 74.22 | 41.09 |
| Chelsea 1.0.0 | 0.9629 | 0.8574 | 39.90 | 75.40 |

The sources averaged 114.60 and 115.30 respectively. Small-scale structure and midtones improved. Character gaps still reduce brightness. Compared several cell intensities and inspected faces, fur, glyph boundaries, moving outlines and bright or dark regions. The portrait selected a 128 × 74 actual grid and the cat 113 × 43. These are two test cases, not a general perceptual score.

## Timing and memory

The [benchmark log](qa/v1/results.json) records engine throughput on pre-generated 720p motion with local models enabled. The cold device benchmark initializes OpenCL synchronously. Desktop media loading can start on CPU while it initializes. Times vary with device state and contention.

| Measurement | Observed |
| --- | --- |
| 100 warm 720p Performance frames, CPU | 73.96 fps, median 12.88 ms, p95 21.97 ms |
| Same input, RTX 2050 matching | 85.49 fps, median 11.15 ms, p95 19.76 ms |
| First synchronous OpenCL render | 2619.61 ms |
| Warm 3840 × 2160 Ultra renders | 38.31–39.74 ms |
| Warm 7680 × 4320 Ultra renders | 116.24–122.89 ms |
| 8K PNG including render from the 512-square fixture | 0.927 s, reopened at target size, process peak 455.9 MiB |
| Stationary noise, mean cells changing between frames | 10.13% independent, 0.05% with stabilization |
| CPU VFR transcode, 384 × 216, 120 seconds | 2,880 frames in 16.52 s, duration 120.020833 s, sampled working set 420.1–432.5 MiB |
| CPU VFR transcode, 384 × 216, 600 seconds | 14,400 frames in 85.81 s, duration 600.020833 s, sampled working set 316.8–356.4 MiB |

The 720p warm render rates in this run were below the earlier 0.9.0 measurements. The 120-second transcode was faster. These are single-machine samples. The ten-minute run followed other fixture work in the same process. It compared all 28,126 AAC packets byte for byte and their timestamps rounded to 10 microseconds. The 48-picture VFR regression also decoded MP4, WebM and GIF, checked alternating intervals, tested 12 fps resampling and verified audio impulse placement within 40 ms on both audio formats. Preview PCM seek tests located markers within 1 ms. A five-block silent WinMM probe succeeded. UI verification mutes its own playback. Audible device latency still needs listening tests.

Quick Sync encoded the 720p motion sample and the automatic 960 × 540 orbit MP4. The orbit decoded to 144 pictures over 6 seconds. Inspected pictures 0, 48 and 96. The game-style fixture added a fast pan, lighting change, two crossing vehicles, fine lines and an abrupt scene transition. It decoded to 120 frames at 768 × 432 and 30 fps. Inspected six frames including both sides of the cut. Small overlay text and low-contrast vehicles in the bright section remain less distinct. The camera fixture uses only generated or prerecorded local inputs.

## Camera and package boundaries

- [motion.json](qa/v1/motion.json) records 150 warm synthetic frames at 1280 × 720 with a nominal 30 Hz source. Both modes of computation delivered 30.05 fps over the measured interval. Median / p95 time from fixture dequeue to UI delivery was 15.91 / 23.91 ms on CPU and 17.23 / 24.02 ms with GPU enabled. The GPU may still be starting on early frames. No sensor, physical driver, screen scan-out or receiver delay is included.
- Mocked camera tests cover missing devices, explicit activation, release, mirror, device change, snapshot, recording indicator, retaining a recording during experience changes, playable silent MP4, missing virtual registration, disconnection and cleanup. No recording or broadcasting started automatically.
- The real unregistered x64 DirectShow filter in a local graph reported four red and one blue sample during six synthetic publications. The camera installer was compiled. No physical webcam was opened, no microphone was captured and no machine-level registration was performed. Client discovery, physical operation, real latency and virtual-device installation and removal remain open.
- The standalone executable passed all 25 UI checks at Qt scale factors 1.0 and 1.6 from another working directory. The first preview after import took 0.373 and 0.348 seconds respectively. The installed copy passed the same checks with a 0.321 s first preview. Each first result used CPU. These times exclude app startup.
- The 1.0.0 per-user installer returned zero in an isolated D drive folder. It created the Start shortcut and displayed version 1.0.0. All 439 payload files matched their staged SHA-256 values. The installed executable and uninstaller both returned zero. The test directory, shortcut and both generated registry keys were absent after removal. The portable ZIP passed integrity checks for 551 entries, and all 439 files matched the staged tree byte for byte.
- Unpacked size decreased from 366,139,852 to 304,376,821 bytes. The redundant OpenCV video plug-in and software OpenGL fallback were excluded. OpenCV reported its DirectShow backend is built in. The packaged fonts, weights, icon, kernel, CPU library and notices were inventoried. All prior 0.9.0 package checksums still match. See [production.json](qa/v1/production.json), [the release checklist](REQUIREMENTS.md) and [remaining limits](KNOWN_ISSUES.md).

---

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
