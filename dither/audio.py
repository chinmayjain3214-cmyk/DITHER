"""Preview only. Decode the first audio track into a small Windows PCM queue."""

import ctypes as c
import logging
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

import av

from .video import open_media

RATE = 48000
BLOCK = 4


def pcm(path, start, stop):
    """Yield interleaved S16 stereo, accounting for video offset, seeks and gaps."""
    with open_media(path) as source:
        if not source.streams.audio:
            return
        stream = source.streams.audio[0]
        video = source.streams.video[0]
        origin = float((video.start_time or 0) * video.time_base)
        pos = round((origin + start) * RATE)
        if start > 0.5:
            try:
                source.seek(int((start + origin - 0.4) * av.time_base))
            except av.FFmpegError:
                pass
        converter = av.AudioResampler(format="s16", layout="stereo", rate=RATE)

        def frames():
            for frame in source.decode(stream):
                if stop.is_set():
                    return
                yield from converter.resample(frame)
            yield from converter.resample(None)

        for frame in frames():
            at = (
                round(frame.pts * frame.time_base * RATE)
                if frame.pts is not None
                else pos
            )
            while at > pos and not stop.is_set():
                n = min(1024, at - pos)
                yield bytes(n * BLOCK)
                pos += n
            if stop.is_set():
                return
            skip = max(0, pos - at)
            if skip < frame.samples:
                data = bytes(frame.planes[0])[skip * BLOCK : frame.samples * BLOCK]
                for offset in range(0, len(data), 1024 * BLOCK):
                    yield data[offset : offset + 1024 * BLOCK]
                pos = at + frame.samples


class Format(c.Structure):
    _pack_ = 1
    _fields_ = [
        ("tag", c.c_ushort),
        ("channels", c.c_ushort),
        ("rate", c.c_uint32),
        ("byte_rate", c.c_uint32),
        ("align", c.c_ushort),
        ("bits", c.c_ushort),
        ("extra", c.c_ushort),
    ]


class Header(c.Structure):
    _fields_ = [
        ("data", c.c_void_p),
        ("size", c.c_uint32),
        ("recorded", c.c_uint32),
        ("user", c.c_size_t),
        ("flags", c.c_uint32),
        ("loops", c.c_uint32),
        ("next", c.c_void_p),
        ("reserved", c.c_size_t),
    ]


def output(blocks, stop, when):
    api = c.windll.winmm
    handle = c.c_void_p()
    pending = deque()

    def check(code):
        if code:
            raise OSError(f"Windows playback device error {code}")

    def drain():
        while pending and not stop.is_set():
            header, data = pending[0]
            if header.flags & 1:
                check(
                    api.waveOutUnprepareHeader(
                        handle, c.byref(header), c.sizeof(header)
                    )
                )
                pending.popleft()
                return
            stop.wait(0.003)

    sent = 0
    try:
        for samples in blocks:
            if stop.is_set():
                break
            if not handle:
                fmt = Format(1, 2, RATE, RATE * BLOCK, BLOCK, 16, 0)
                check(api.waveOutOpen(c.byref(handle), -1, c.byref(fmt), 0, 0, 0))
            if len(pending) >= 3:
                drain()
            if stop.is_set():
                break
            # Catch up after a slow device open or decoder stall.
            late = max(0, int((time.monotonic() - when) * RATE) - sent)
            sent += len(samples) // BLOCK
            samples = samples[late * BLOCK :]
            if not samples:
                continue
            storage = c.create_string_buffer(samples)
            head = Header(c.addressof(storage), len(samples))
            check(api.waveOutPrepareHeader(handle, c.byref(head), c.sizeof(head)))
            pending.append((head, storage))
            check(api.waveOutWrite(handle, c.byref(head), c.sizeof(head)))
        while pending and not stop.is_set():
            drain()
    finally:
        if handle:
            api.waveOutReset(handle)
            for head, _ in pending:
                api.waveOutUnprepareHeader(handle, c.byref(head), c.sizeof(head))
            api.waveOutClose(handle)


class AudioPreview:
    def __init__(self):
        self.pool = ThreadPoolExecutor(1, "sound")
        self.enabled = True
        self.cancel = None

    def play(self, path, start, when):
        self.stop()
        if self.enabled:
            self.cancel = threading.Event()
            self.pool.submit(self.run, path, start, when, self.cancel)

    @staticmethod
    def run(path, start, when, cancel):
        if cancel.is_set():
            return
        audio = pcm(path, start, cancel)
        try:
            output(audio, cancel, when)
        except Exception as exc:
            logging.warning("Sound unavailable for preview (%s)", type(exc).__name__)
        finally:
            audio.close()

    def stop(self):
        if self.cancel:
            self.cancel.set()
            self.cancel = None

    def close(self):
        self.stop()
        self.pool.shutdown(cancel_futures=True)
