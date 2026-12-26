# Architecture

Python 3.13 coordinates Qt 6 Widgets, Pillow/FreeType, OpenCV and FFmpeg via PyAV. The numerical path uses contiguous native buffers. C compiled by a project-local Zig toolchain handles dense loops. A shared OpenCL kernel targets both integrated and discrete graphics. The CPU path remains available with no graphics driver dependency. This avoids a web bridge and a system Visual Studio or Rust installation. Use separate workers for preview and export. Avoid mutable render history across requests and across video cuts.

Treat a character cell as a rectangle in output pixels. Infer its geometry from measured font advance and baseline metrics. Apply one uniform transform to media. Never rasterize the preview as the source of a full export. Pure uses only glyphs and per-cell fills. Hybrid may blend real pixels explicitly.

[MFCreateVirtualCamera](https://learn.microsoft.com/en-us/windows/win32/api/mfvirtualcamera/nf-mfvirtualcamera-mfcreatevirtualcamera) requires Windows build 22000 and appends Windows Virtual Camera to the display name. The optional x64 DirectShow filter uses Unity Capture shared frames and an explicit DITHER Camera friendly name. This favors the requested name and Windows 10 compatibility at the cost of Media Foundation-only clients. No kernel driver.
