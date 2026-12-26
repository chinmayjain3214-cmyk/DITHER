# DITHER 1.0.0 acceptance checklist

Checked items have local implementation and test evidence. Open boxes identify validation that still requires hardware, another environment or the software owner's release decision. The historical audit follows for comparison.

| Scope | Verified on this host | Open qualification |
| --- | --- | --- |
| Original 1–4 | [x] Windows desktop, offline pipeline, self-contained fonts and inference assets, CPU fallback | [ ] Fresh machine |
| 5.1–5.7 | [x] Measured character geometry, patch scoring, source colour, tone, backgrounds, pure and hybrid. Aspect, RGB, proxy and edge cases passed. | Darkening remains with sparse glyphs |
| 6.1–6.4 | [x] Person and face inference, saliency, positive and negative masks, time corrections, motion and cut tests, short seek and reappearance tests | [ ] Extended occlusion and identity under drastic changes |
| 7 | [x] Four styles, typography, custom text entry, two fonts, spacing, weights and Unicode grid | Font coverage varies |
| 8 | [x] VFR seek/step, duration-aware playback, preview sound, first-track AAC passthrough and Opus conversion, frame rate override, MP4, GIF, WebM, cancellation | [ ] Long-play device latency, exotic layouts |
| 9 | [x] Camera controls, mirror, switching, simulated disconnect, snapshots and decoded silent recordings | [ ] Physical device and sustained live latency |
| 10 | [x] x64 filter packaged, missing registration handled, Windows graph received real synthetic frames | [ ] Elevated install, client discovery, compatibility and removal |
| 11–12 | [x] Sizing, fit/fill, placement, 8K PNG, five still and three movie formats, validation and atomic writes | Codec and RAM limits apply |
| 13–14 | [x] Monochrome responsive landing, trefoil, shortcuts, comparison, masks, profiles, manual settings, presets, undo and redo | [ ] Mixed-monitor scaling |
| 15–16 | [x] GPU and CPU render parity, hardware encode fallback, background warmup, privacy preferences, recovery, storage and interruption tests | [ ] NVENC on a compatible driver, AMD and integrated-only hosts |
| 17–23 | [x] Benchmarks, QA evidence, source, release instructions, standalone build and installers | [ ] Clean-machine testing, signing and distribution review |
| Continuation 2 | [x] Simple default, local preference, exact captions, keyboard and animated two-state selector | |
| 3.1 | [x] Direct source-size PNG, hidden technical controls, original divider, fullscreen, opening and saving | |
| 3.2 | [x] Automatic sampling, progress, time estimate, cancel, retry, review, seek, copy without re-encoding, cleanup and lock protection | Scratch space required |
| 3.3 | [x] Explicit single-click start, automatic rate adaptation, indicators, device switching and independent opt-in outputs with fixtures | [ ] Physical and registered testing as above |
| 4 | [x] Three reduced trial renders, face and object weighting, motion pairs, scene and hardware features, live budget | Results depend on media |
| 5–7 | [x] Shared engine, automatic and manual settings, history, loading transitions and single queued movie across rapid changes | |
| 8–10 | [x] Side-by-side render review, 25 UI captures, malformed inputs, low storage, noise, fallback and long movie tests | [ ] Cross-machine validation as above |
| 11–13 | [x] Separate versioned build, documentation, asset and dependency inventory, production runtime and release artifacts | [ ] External distribution clearance |

See TESTING.md for measurements and package checks. The open gates prevent a claim of full acceptance.

---

## Audit at 365e1a0 (0.9.0)

The running production application passed its 13-state smoke test. All 19 existing tests passed and pip reported consistent dependencies. Review included source, native kernels, tests, packaging and screenshots. No TODO markers or dummy processing were found. The principal outstanding items were functional gaps. Checkmarks below describe baseline coverage. These rows record the starting state. See the table above for current results.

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
