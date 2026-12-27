# Dependency and redistribution inventory

No project-wide license has been selected for DITHER. The following inventory records the origin and licenses of third-party components.

## Windows release contents

- **Web Setup 1.0.1** includes the DITHER application, native renderer, fonts, detection models and their notices. It downloads the Python embeddable package from python.org and the seven pinned wheels from PyPI at installation time. SHA-256 digests are recorded in `tools/web_setup.py` and `tools/windows-wheels.json`. The original packages retain their license files under `studio/runtime` and `studio/runtime/packages`.
- **DITHER Camera 1.0.0** contains the Unity Capture filter and its MIT notice. It is a separate optional download.
- **Local frozen builds** use PyInstaller to bundle Python and media libraries. The standalone installer and portable archive remain local pending review of the exact codec binaries, corresponding sources, license terms and attribution. The inventory below covers both configurations.

## Desktop and native libraries

- CPython 3.13.13, PSF license. PyInstaller 6.22.3 is the freeze tool with its bootloader exception. The application ships as a folder of independently replaceable modules and DLLs.
- PySide6 Essentials and Shiboken 6.12.1, dynamically loaded Qt 6 libraries. The wheel declares LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only. The open-source Qt license texts accompany the assets. See [Qt source](https://code.qt.io/cgit/) and [Qt obligations](https://www.qt.io/development/open-source-lgpl-obligations). Preserve the ability to replace libraries and debug modifications.
- NumPy 2.5.5, BSD-3-Clause with bundled math libraries. Pillow 13.0.0, HPND and bundled codecs. OpenCV headless 5.1.0.95, wrapper and native project licenses and FFmpeg notices in the wheel. cv2-enumerate-cameras 1.4.0, MIT. Only the local frozen build omits OpenCV’s duplicate FFmpeg video plug-in. Camera capture uses built-in DirectShow. Preview audio uses Windows WinMM.
- PyAV 19.1.0, BSD-3-Clause. Uses FFmpeg libraries from its Windows wheel. See [PyAV source](https://github.com/PyAV-Org/PyAV), [build dependencies](https://github.com/PyAV-Org/pyav-ffmpeg) and [FFmpeg licensing](https://ffmpeg.org/legal.html). The runtime metadata reports LGPL version 3 or later but also lists libx264 and libx265. Do not rely on that label alone. Inspect the exact x264/x265 builds and obtain the matching source and redistribution terms before public release. The local frozen build's Notices directory includes the reported configuration and the license files available from each wheel. Other linked codecs include libvpx, Opus, dav1d, SVT-AV1, WebP and VPL.
- Zig 0.14.1 is the project-local C compiler. OpenCL uses the installed Windows GPU runtime. Microsoft VC runtime libraries are collected by PyInstaller. NSIS is obtained from electron-builder-binaries for setup generation.

## Assets and optional components

- IBM Plex Mono Regular and JetBrains Mono variable, unmodified from the [Google Fonts repository](https://github.com/google/fonts/tree/main/ofl), SIL Open Font License 1.1. See Plex-OFL.txt and JetBrains-OFL.txt in assets.
- [OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models) March 2023 YuNet face detector (232,589 bytes, MIT) and PP-HumanSeg person mask (6,163,938 bytes, Apache 2.0). Original licenses in assets. Inference via OpenCV DNN, enabled locally by default. Turning off the models uses visual saliency.
- [Unity Capture](https://github.com/schellingb/UnityCapture/tree/3ed54c325e0ad71afcf4f246c07e5e17b3d7f2d2) x64 DirectShow filter only. MIT notice in UnityCapture-MIT.txt. The Python sender implements the documented buffer layout and events. No Unity runtime, OBS or pyvirtualcam wrapper is shipped.
- Test fixtures [astronaut and Chelsea](https://scikit-image.org/docs/stable/api/skimage.data.html) from scikit-image 0.24. NASA portrait of Eileen Collins, public domain. Stefan van der Walt cat photo, CC0. Used for verification and example artwork. The geometric motion clip is generated locally with test impulses only. The silent orbit clip uses a procedural scene from tools/orbit.py.

For web installations, see studio/assets. For local frozen builds, see Notices and _internal/assets. Exact dependency pins are in the source requirements.txt.
