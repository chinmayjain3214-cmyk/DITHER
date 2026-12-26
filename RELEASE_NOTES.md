# DITHER 1.0.0 • Windows x64

This local release candidate adds an animated Simple and Advanced choice on the landing screen. The last selection is saved locally.

- Simple prepares source-size PNG artwork and a temporary H.264 movie. Save Video copies the finished file. Camera starts on explicit selection. Recording and virtual output each require their own command.
- Advanced keeps manual settings and history across experience changes. Both workspaces share Auto Optimize and the native renderer.
- Automatic analysis measures motion, scene detail, colour, noise, subjects and facial detail. Three trial renders guide still and movie settings. Live input uses a cheaper initial estimate and an adaptive preview.
- People detection preserves proportions. Manual tracking can recover a distinctive patch after a brief obstruction. Short seeks reconstruct mask movement. Source-derived backgrounds respect grayscale and custom ink.
- Playback includes audio and variable frame timing. Compatible AAC is copied to MP4. Progress, cancellation, low-space checks, locked scratch storage and save validation protect existing files.
- OpenCL initialization runs alongside the first interactive render. The narrow camera layout reflows, the selector supports keyboard control and the two export experiences have separate controls.

The previous local 0.9.0 packages remain available separately. The new build is unsigned. Physical webcam operation, machine-wide virtual camera registration and compatibility with third-party clients are still unverified. Read KNOWN_ISSUES.md before installation and THIRD_PARTY_LICENSES.md before public distribution.
