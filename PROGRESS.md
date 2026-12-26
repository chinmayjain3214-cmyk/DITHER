# Progress

## Environment
Empty workspace initialized in Git. Windows 11 build 26200 x64, i5-13420H (8 cores/12 threads), Intel UHD and RTX 2050 4 GB, about 16 GB system RAM, D had 30 GB free. One camera reported by Windows, not activated. System Python 3.13, no system Rust, FFmpeg, Visual Studio compiler or Node package manager on PATH. Selected native Qt + compiled kernels and a D-local toolchain. Downloaded two OFL fonts. Next build and test the rendering engine. No feature verified yet.

## Renderer and still export
Built isolated toolchain, C kernel and GPU implementation. Four alphabets, metrics, descriptors, sample geometry, subject segmentation, tracking, selection, local enhancement, hybrid and pure compositing and atomic still exports implemented. OpenCL 1.2 required an explicit float comparison. Corrected a test that sampled the feathered edge of a selection instead of its centre. Seven render tests now pass on CPU and RTX 2050, including both ONNX models. Inspected qa/inspect.png at half resolution. GPU cold initialization was around one second. Next implement timing, streaming codecs, camera and shell. Full-size previews need a lower-cost interactive path.

## Streaming and live pipeline
Variable-timestamp synthesis and decode, MP4/WebM/GIF encode, resampled stereo audio, explicit frame-rate conversion, seek and cancellation verified with three integration tests. Camera frames use a latest-only queue. Simulated live recording test passed. Physical device list obtained without activation. NVENC API requires driver 570 or later here, Intel Quick Sync produced a valid 1280 x 720 VFR sample on this host. Using optional Unity Capture x64 with a custom registered name because the Windows 11-only MFCreateVirtualCamera appends a suffix. Registration and client delivery pending. Next implement desktop shell, refine performance and exercise packaging.
