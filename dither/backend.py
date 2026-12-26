"""Native CPU workers and a lazily initialized OpenCL 1.2 compute queue."""

import ctypes as C
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .config import ROOT

ptr = C.c_void_p
uint = C.c_uint
sz = C.c_size_t
lib = C.CDLL(str(ROOT / "native/render.dll"))
lib.match_cells.argtypes = [C.c_int] * 2 + [ptr] * 7
lib.paint.argtypes = [C.c_int] * 11 + [ptr] * 3
lib.match_cells.restype = lib.paint.restype = None
workers = min(8, max(1, (os.cpu_count() or 4) - 2))
pool = ThreadPoolExecutor(workers, thread_name_prefix="cells")


def parallel(func, start, stop, *args):
    step = max(32, (stop - start + workers - 1) // workers)
    jobs = [
        pool.submit(func, a, min(stop, a + step), *args)
        for a in range(start, stop, step)
    ]
    for task in jobs:
        task.result()


class OpenCL:
    def __init__(self):
        self.handles = []
        self.buffers = {}
        self.dll = C.WinDLL("OpenCL.dll", winmode=0x800)
        for s in ("Context", "CommandQueue", "ProgramWithSource", "Kernel", "Buffer"):
            getattr(self.dll, "clCreate" + s).restype = ptr
        n = uint()
        self.call("GetPlatformIDs", 0, None, C.byref(n))
        platforms = (ptr * n.value)()
        self.call("GetPlatformIDs", n, platforms, None)
        devices = []
        for platform in platforms:
            dev = ptr()
            if not self.dll.clGetDeviceIDs(ptr(platform), 4, 1, C.byref(dev), None):
                name = C.create_string_buffer(512)
                self.call("GetDeviceInfo", dev, 0x102B, 512, name, None)
                devices.append((name.value.decode(errors="replace"), dev))
        if not devices:
            raise RuntimeError("No OpenCL GPU")
        self.name, dev = max(devices, key=lambda pair: "NVIDIA" in pair[0])
        self.ctx = self.create("Context", None, 1, C.byref(dev), None, None)
        self.queue = self.create("CommandQueue", self.ctx, dev, C.c_ulonglong(0))
        src = C.c_char_p((ROOT / "native/match.cl").read_bytes())
        program = self.create("ProgramWithSource", self.ctx, 1, C.byref(src), None)
        try:
            self.call(
                "BuildProgram", program, 1, C.byref(dev), b"-cl-std=CL1.2", None, None
            )
        except RuntimeError:
            log = C.create_string_buffer(8192)
            self.dll.clGetProgramBuildInfo(program, dev, 0x1183, 8192, log, None)
            raise RuntimeError(log.value.decode(errors="replace"))
        self.kernel = self.create("Kernel", program, b"match")

    def create(self, name, *args):
        status = C.c_int()
        obj = ptr(getattr(self.dll, "clCreate" + name)(*args, C.byref(status)))
        if status.value or not obj:
            raise RuntimeError(f"OpenCL {name} failed ({status.value})")
        self.handles.append((name.replace("WithSource", ""), obj))
        return obj

    def call(self, name, *args):
        err = getattr(self.dll, "cl" + name)(*args)
        if err:
            raise RuntimeError(f"OpenCL {name} failed ({err})")

    def run(self, arrays, count):
        for i, array in enumerate(arrays):
            size = array.nbytes
            buf, capacity = self.buffers.get(i, (None, 0))
            if size > capacity:
                if buf:
                    self.call("ReleaseMemObject", buf)
                    del self.buffers[i]
                buf = self.create("Buffer", self.ctx, C.c_ulonglong(1), sz(size), None)
                self.handles.pop()
                self.buffers[i] = (buf, size)
                self.call(
                    "SetKernelArg", self.kernel, i, sz(C.sizeof(ptr)), C.byref(buf)
                )
            if i < 6:
                self.call(
                    "EnqueueWriteBuffer",
                    self.queue,
                    buf,
                    1,
                    sz(0),
                    sz(size),
                    ptr(array.ctypes.data),
                    0,
                    None,
                    None,
                )
        self.call(
            "EnqueueNDRangeKernel",
            self.queue,
            self.kernel,
            1,
            None,
            C.byref(sz(count)),
            None,
            0,
            None,
            None,
        )
        self.call(
            "EnqueueReadBuffer",
            self.queue,
            buf,
            1,
            sz(0),
            sz(size),
            ptr(arrays[-1].ctypes.data),
            0,
            None,
            None,
        )

    def __del__(self):
        for b, _ in self.buffers.values():
            self.dll.clReleaseMemObject(b)
        for name, handle in reversed(self.handles):
            getattr(self.dll, "clRelease" + name)(handle)


_device = None
_failed = False
_lock = threading.Lock()
_warmup = None


def warm_gpu():
    """Start the driver once on first media use, without delaying a preview."""
    global _warmup

    def initialize():
        global _device, _failed
        with _lock:
            if _failed or _device is not None:
                return
            try:
                _device = OpenCL()
            except Exception:
                logging.exception("GPU unavailable. Switched to CPU.")
                _failed = True

    if _warmup is None and _device is None and not _failed:
        _warmup = pool.submit(initialize)


def match(rgb, lum, mask, features, prev, params, gpu):
    global _device, _failed
    out = np.empty((*mask.shape, 12), np.uint8)
    arrays = [rgb, lum, mask, features, prev, params, out]
    assert all(a.flags.c_contiguous for a in arrays)
    if gpu and not _failed and (_warmup is None or _warmup.done()):
        with _lock:
            try:
                if _device is None:
                    _device = OpenCL()
                _device.run(arrays, mask.size)
                return out, _device.name
            except Exception:
                logging.exception("GPU unavailable. Switched to CPU.")
                _failed = True
                _device = None
    parallel(lib.match_cells, 0, mask.size, *(a.ctypes.data for a in arrays))
    return out, "CPU"


def paint(cells, atlas, w, h, box, transparent):
    dst = np.zeros((h, w, 4), np.uint8)
    if not transparent:
        dst[:, :, 3] = 255
    left, top, right, bottom = box
    parallel(
        lib.paint,
        top,
        bottom,
        w,
        cells.shape[1],
        atlas.shape[2],
        atlas.shape[1],
        left,
        top,
        right,
        bottom,
        int(transparent),
        cells.ctypes.data,
        atlas.ctypes.data,
        dst.ctypes.data,
    )
    return dst
