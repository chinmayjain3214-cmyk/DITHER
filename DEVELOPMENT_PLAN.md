# DITHER development sequence

The original application and the continuation use one engine. Git history retains the 0.9.0 baseline. The update is staged separately in dist-v1. REQUIREMENTS.md contains the acceptance checklist. TESTING.md and qa/v1 provide evidence.

| Original phase | Current state | Next validation |
| --- | --- | --- |
| 1. Environment and architecture | Local Windows x64 build chain and isolated runtime verified | Repeat on a clean computer |
| 2–3. Character rendering, subjects and temporal stability | Measured atlas, CPU and GPU kernels, two models, manual masks, time-based corrections and automatic candidate scoring verified | Collect consented footage for extended occlusion and low-light testing |
| 4–5. Landing, workspaces, wallpaper and still export | Both experiences, history, keyboard control, five formats and 8K tested | Mixed-DPI monitor switching |
| 6. Movies | Managed MP4, VFR, soundtrack copy and transcode, preview, cancellation and three formats tested | Hour-long and unusual source formats |
| 7. Webcam | Simulated live, switch, capture, disconnect, adaptive control and recording exercised | Physical device test with explicit permission |
| 8. Virtual camera | x64 source, installer, UI, transport and unregistered filter graph tested locally | Elevated install, third-party client discovery, output delay and removal |
| 9–10. Performance and refinement | Benchmarks, standalone UI at multiple scales and screenshot review recorded | Older and integrated-only GPUs |
| 11–12. QA and packaging | Versioned runtime, notices, portable bundle and installers generated | See TESTING.md for distribution checks and KNOWN_ISSUES.md for remaining gates |

## Remaining qualification order

1. On an authorized test machine, check physical activation, device change, mirror, adaptive rendering, snapshots, recording, frame timing and unplug recovery. Confirm the device is released on Home and quit.
2. With administrator approval and no other Unity Capture registration, install the optional filter. Use a 64-bit DirectShow client to confirm the exact device name and each supported size and cadence. Stop, disconnect and reconnect. Remove it and check discovery again.
3. Run the same source and packaged checks on clean Windows configurations, integrated-only and AMD systems. Measure long-play memory and audio sync. Retain the current fallback unless measurements justify a change.
4. Before shipping the offline bundles, resolve the codec and source distribution review and obtain an owner-approved signing identity. Build from a reviewed checkpoint and repeat installed and portable verification on the signed artifacts.

Keep the last verified packages until replacements pass their checks. Update PROGRESS.md after each milestone.
