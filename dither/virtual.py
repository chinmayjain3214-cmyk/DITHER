"""Windows session-local, single-frame RGBA transport for the x64 filter.

Protocol reference: Unity Capture Source/shared.inl (revision in THIRD_PARTY_LICENSES).
The receiving DirectShow device creates the mapping, mutex and frame-ready event.
Only publish after opt-in. Never create a receiver or retain data after disconnect.
"""

import ctypes as c
import struct

import numpy as np

k = c.WinDLL("kernel32", use_last_error=True)
ptr = c.c_void_p
dword = c.c_uint32


def api(name, result, *args):
    fn = getattr(k, name)
    fn.argtypes = args
    fn.restype = result
    return fn


open_mutex = api("OpenMutexW", ptr, dword, c.c_int, c.c_wchar_p)
create_event = api("CreateEventW", ptr, ptr, c.c_int, c.c_int, c.c_wchar_p)
open_event = api("OpenEventW", ptr, dword, c.c_int, c.c_wchar_p)
open_map = api("OpenFileMappingW", ptr, dword, c.c_int, c.c_wchar_p)
map_view = api("MapViewOfFile", ptr, ptr, dword, dword, dword, c.c_size_t)
unmap = api("UnmapViewOfFile", c.c_int, ptr)
wait = api("WaitForSingleObject", dword, ptr, dword)
release = api("ReleaseMutex", c.c_int, ptr)
close = api("CloseHandle", c.c_int, ptr)
signal = api("SetEvent", c.c_int, ptr)


class Sender:
    # The filter's default channel has no suffix. QA uses an isolated instance.
    _suffix = ""

    def __enter__(self):
        self.want = create_event(None, False, False, "UnityCapture_Want" + self._suffix)
        if not self.want:
            raise c.WinError(c.get_last_error())
        self.size = 0
        return self

    def send(self, pixels):
        h, w, channels = pixels.shape
        if not pixels.flags.c_contiguous or channels != 4 or pixels.itemsize != 1:
            raise ValueError("DITHER Camera requires tightly packed RGBA8")
        self.size = pixels.nbytes
        self.wh = (w, h)
        return self.publish(pixels, w, h)

    def publish(self, pixels, w, h):
        mutex = open_mutex(0x100001, False, "UnityCapture_Mutx" + self._suffix)
        if not mutex:
            return False
        locked = False
        event = mapping = address = None
        try:
            locked = wait(mutex, 16) in (0, 128)
            if not locked:
                return False
            event = open_event(2, False, "UnityCapture_Sent" + self._suffix)
            mapping = open_map(2, False, "UnityCapture_Data" + self._suffix)
            if not event or not mapping:
                return False
            address = map_view(mapping, 2, 0, 0, self.size + 32)
            if not address:
                return False
            if dword.from_address(address).value < self.size:
                raise ValueError("Choose a smaller camera output size.")
            header = struct.pack("<7i", w, h, w, 0, 1, 0, 500)
            c.memmove(address + 4, header, len(header))
            if pixels is not None:
                # The filter preserves scanline order and advertises a positive
                # DIB height. Write bottom-up into shared memory, leaving the
                # top-down preview/recording and the user's mirror setting alone.
                payload = (c.c_ubyte * self.size).from_address(address + 32)
                dest = np.ndarray(pixels.shape, dtype=np.uint8, buffer=payload)
                dest[:] = pixels[::-1]
            else:
                c.memset(address + 32, 0, self.size)
            signal(event)
            wait(self.want, 0)
            return True
        finally:
            if address:
                unmap(address)
            if mapping:
                close(mapping)
            if event:
                close(event)
            if locked:
                release(mutex)
            close(mutex)

    def __exit__(self, *exc):
        try:
            if self.size:
                self.publish(None, *self.wh)
        finally:
            close(self.want)
