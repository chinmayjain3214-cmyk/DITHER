# DITHER release checklist

## Audit at 365e1a0 (0.9.0)

The running production application passed its 13-state smoke test. All 19 existing tests passed and pip reported consistent dependencies. Review included source, native kernels, tests, packaging and screenshots. No TODO markers or dummy processing were found. The principal outstanding items were functional gaps. Checkmarks below describe baseline coverage. Open items must be retested for the new build.

| Requirement | Baseline evidence or gap |
| --- | --- |
| Original 1–4. Native, private, offline, composable architecture | [x] Qt/C/NumPy/PyAV, local models, no services, CPU fallback. Keep. |
| 5.1–2. Measured geometry, font metrics and structural glyph selection | [x] Two OFL fonts, cached patch descriptors, CPU/OpenCL, geometry tests. [ ] Revisit clipping, dark ink and raster quality. |
| 5.3–7. Enhancement, colour, background, density, pure and hybrid | [x] Implemented. [ ] Hybrid bypasses grayscale/invert on its pixel layer. Defaults dark at distance. |
| 6.1–4. Subjects, segmentation, edits and tracking | [x] YuNet, PP-HumanSeg, saliency, editable selections, optical flow and cuts. [ ] Face input distortion, mask drift, random-seek history. |
| 7. Four styles and typography | [x] Precision, Classic, Braille, Custom, bitmap and smooth. [ ] Check custom text entry and shortcuts. |
| 8.1–4. Movie conversion, motion, muxing, controls | [x] VFR, AAC/Opus, three formats, navigation and CPU/Intel. [ ] Silent playback, one-frame analysis, cancellation during initial analysis, accuracy of preview timing. |
| 9. Capture, switching, snapshots, live performance | [x] Simulated capture. [ ] Small layout clips camera label. Physical device tests require permission. |
| 10. Real virtual output | [x] DirectShow filter and synthetic loopback. [ ] Elevated install, discovery in other clients and removal need external verification. |
| 11–12. Canvas presets, fit/fill, eight formats, atomic export | [x] Validated formats. [ ] Improve storage handling and avoid duplicate Simple encoding. |
| 13. Branding, sculpture, editor, interactions, responsiveness | [x] Existing controls and landing preserved. [ ] New layouts, keyboard access and fullscreen need qualification. |
| 14. Controls and profiles | [x] Shared controls. [ ] Optimizer lacks content, hardware and motion decisions. |
| 15. Performance | [x] C workers, GPU queue, local models. [ ] Remove duplicate OpenCV video backend from production. |
| 16. Reliability | [x] Atomic exports, recovery and logs. [ ] Fix opening another file during active export, stale results and transient video lifetime. |
| 17–18. Testing, release and distribution | [x] Baseline installer tested. [ ] Versioned staging, retest and document unresolved signing and redistribution concerns. |
| 19–23. Scope, milestones and delivery | [x] Source and prior packages present. [ ] Update progress and final report after verification. |
| New 2. Landing choice | [ ] No experience selector or stored preference. |
| 3.1. Simple image | [ ] No finished-result workspace or direct PNG save. |
| 3.2. Simple video | [ ] No automatic conversion, managed result, final playback or copy-on-save. |
| 3.3. Simple camera | [ ] Needs explicit one-click activation and adaptive, minimal live layout. |
| 4. Automatic optimization | [ ] Evaluate measured alternatives, sample representative frames and protect small subjects. |
| 5–7. Advanced and transitions | [ ] Keep separate histories and automatic output across switches and in-flight jobs. |
| 8–10. Quality, visual QA and edge cases | [ ] Inspect new output and real windows, automate failures and mode changes. |
| 11–13. Release and handoff | [ ] Verify staged application, installer, source, screenshots, documentation and limitations. |
