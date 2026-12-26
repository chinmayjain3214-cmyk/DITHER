"""Timestamped streaming import, preview and export using FFmpeg via PyAV."""

import logging
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path

import av
import cv2 as cv
import numpy as np

from .engine import Renderer
from .stills import atomic


@dataclass
class Encode:
    quality: int = 90
    audio: bool = True
    fps: int = 0
    bitrate: int = 0
    encoder: str = "Auto"


def open_media(path, gpu=False):
    if not Path(path).is_file():
        raise FileNotFoundError(
            "Local video file missing. Reopen it from its new location."
        )
    # Do not let a playlist or nested media reference reach a network protocol.
    opts = {"protocol_whitelist": "file"}
    if gpu:
        try:
            return av.open(
                str(path),
                options=opts,
                hwaccel=av.codec.hwaccel.HWAccel(
                    "d3d11va", allow_software_fallback=True
                ),
            )
        except av.FFmpegError:
            logging.warning("D3D11 decode unavailable. Using CPU.")
    return av.open(str(path), options=opts)


def unpack(frame, stream):
    img = frame.to_ndarray(format="rgba")
    aspect = stream.sample_aspect_ratio
    if aspect and aspect != 1:
        img = cv.resize(img, (max(1, round(img.shape[1] * aspect)), img.shape[0]))
    if frame.rotation:
        img = np.ascontiguousarray(np.rot90(img, round(frame.rotation / 90)))
    return img


def timing(src):
    if not src.streams.video:
        raise ValueError("No decodable video track found.")
    v = src.streams.video[0]
    fps = v.average_rate or v.guessed_rate or Fraction(30)
    dur = (
        float(v.duration * v.time_base)
        if v.duration
        else (src.duration or 0) / av.time_base
    )
    return v, fps, dur


class Reader:
    """One decoder, consumed by one preview worker."""

    def __init__(self, path, gpu=False):
        self.src = open_media(path, gpu)
        try:
            self.v, self.fps, self.duration = timing(self.src)
        except Exception:
            self.src.close()
            raise
        self.start = (self.v.start_time or 0) * self.v.time_base
        self.frames = self.src.decode(self.v)
        self.time = -1
        self.interval = 1 / float(self.fps)

    def previous(self):
        # Seek to the preceding key frame and locate the true predecessor PTS,
        # including short VFR intervals. Leave read() ready to step forward.
        current = self.time
        if current <= 0:
            return self.read(0)
        self.src.seek(
            max(0, int((current + self.start) / self.v.time_base) - 1), stream=self.v
        )
        prior = None
        for frame in self.src.decode(self.v):
            if frame.pts is None:
                continue
            t = float(frame.pts * frame.time_base - self.start)
            if t >= current - 1e-6:
                break
            prior = t
        return self.read(prior or 0)

    def read(self, seek=None, catch_up=None, check=lambda: None):
        if seek == "previous":
            return self.previous()
        if seek is not None:
            seek = max(0, min(seek, max(0, self.duration - 0.5 / float(self.fps))))
            self.src.seek(int((seek + self.start) / self.v.time_base), stream=self.v)
            self.frames = self.src.decode(self.v)
        current = None
        for frame in self.frames:
            check()
            current = frame
            self.interval = (
                float(frame.duration * frame.time_base)
                if frame.duration and frame.duration > 0
                else 1 / float(self.fps)
            )
            self.time = (
                float(frame.pts * frame.time_base - self.start)
                if frame.pts is not None
                else max(0, self.time + 1 / float(self.fps))
            )
            if catch_up is not None and self.time + self.interval < catch_up:
                continue
            if seek is None or self.time >= seek - 0.0001:
                break
        if current is None:
            return None
        return unpack(current, self.v)

    def close(self):
        self.src.close()

    def samples(self, first, check):
        """Bounded thumbnails of adjacent pairs across the movie, preserving position."""
        from .optimize import thumb

        saved = self.time
        result = []
        try:
            for t in (0.0, 0.36 * self.duration, 0.76 * self.duration):
                check()
                a = first if t == 0 and saved == 0 else self.read(t)
                if a is None:
                    break
                b = self.read()
                result.extend((thumb(a), thumb(b if b is not None else a)))
                if self.duration <= 0:
                    break
        except (av.FFmpegError, ValueError):
            logging.warning("Could not sample all video positions.")
        finally:
            self.read(max(0, saved))
        return result or [thumb(first)]


def codec_name(ext, opts, w, h):
    if ext == ".gif":
        return "gif"
    if ext == ".webm":
        return "libvpx-vp9"
    if opts.encoder in ("Auto", "NVENC") and w % 2 == h % 2 == 0:
        try:
            probe = av.CodecContext.create("h264_nvenc", "w")
            probe.width, probe.height = w, h
            probe.pix_fmt = "yuv420p"
            probe.time_base = Fraction(1, 30)
            probe.open()
            return "h264_nvenc"
        except (av.FFmpegError, ValueError):
            if opts.encoder == "NVENC":
                raise ValueError(
                    "NVENC initialization failed. Update the graphics driver or select CPU."
                )
    if opts.encoder in ("Auto", "Quick Sync") and w % 2 == h % 2 == 0:
        try:
            probe = av.CodecContext.create("h264_qsv", "w")
            probe.width, probe.height = w, h
            probe.pix_fmt = "nv12"
            probe.time_base = Fraction(1, 30)
            probe.framerate = Fraction(30)
            probe.open()
            return "h264_qsv"
        except (av.FFmpegError, ValueError):
            if opts.encoder == "Quick Sync":
                raise ValueError(
                    "Intel Quick Sync unavailable. Choose CPU or update the Intel graphics driver."
                )
    if opts.encoder in ("NVENC", "Quick Sync"):
        raise ValueError("Hardware encoding requires even dimensions.")
    return "libx264"


class Writer:
    def __init__(self, out, wh, fps, ext, opts):
        self.out = out
        w, h = wh
        self.codec = codec_name(ext, opts, w, h)
        self.v = out.add_stream(self.codec, rate=fps)
        self.v.cctx.width, self.v.cctx.height = w, h
        self.v.cctx.pix_fmt = (
            "nv12"
            if self.codec == "h264_qsv"
            else "rgb8"
            if ext == ".gif"
            else ("yuv444p" if w % 2 or h % 2 else "yuv420p")
        )
        self.tb = Fraction(1, 100 if ext == ".gif" else 90000)
        self.v.time_base = self.v.codec_context.time_base = self.tb
        self.last = -1
        self.durations = {}
        crf = round(38 - opts.quality * 0.24)
        if self.codec == "libx264":
            self.v.cctx.options = {"preset": "veryfast", "bf": "0"}
        if self.codec == "libvpx-vp9":
            self.v.cctx.options = {
                "deadline": "realtime",
                "cpu-used": "5",
                "lag-in-frames": "0",
                "row-mt": "1",
            }
        if ext != ".gif":
            if opts.bitrate:
                self.v.cctx.bit_rate = opts.bitrate * 1000
            elif self.codec == "h264_qsv":
                self.v.cctx.bit_rate = int(
                    w * h * float(fps) * (0.04 + opts.quality * 0.0018)
                )
                self.v.cctx.options = {"preset": "faster", "bf": "0", "look_ahead": "0"}
            elif self.codec == "h264_nvenc":
                self.v.cctx.options = {"cq": str(crf), "preset": "p4", "bf": "0"}
            else:
                self.v.cctx.options = {**self.v.cctx.options, "crf": str(crf)}
                if ext == ".webm":
                    self.v.cctx.bit_rate = 0

    def packets(self, frame):
        for packet in self.v.encode(frame):
            if packet.pts in self.durations:
                packet.duration = self.durations.pop(packet.pts)
            self.out.mux(packet)

    def push(self, pixels, time, duration):
        frame = av.VideoFrame.from_ndarray(pixels, format="rgba")
        frame.pts = self.last = max(self.last + 1, round(time / self.tb))
        frame.time_base = self.tb
        if len(self.durations) > 512:
            raise ValueError(
                "Encoder has stopped releasing timestamped frames. Retry with CPU encoding."
            )
        self.durations[self.last] = max(1, round(duration / self.tb))
        self.packets(frame)

    def finish(self):
        self.packets(None)


def verify_video(path):
    with open_media(path) as check:
        if not check.streams.video or next(check.decode(video=0), None) is None:
            raise ValueError("Could not verify the encoded stream.")


def export_movie(path, source, s, opts, progress=lambda n: None, check=lambda: None):
    try:
        return encode_stream(path, source, s, opts, progress, check)
    except av.FFmpegError:
        if not s.gpu and opts.encoder != "Auto":
            raise
        # No partial destination survives atomic(). A driver can fail after
        # negotiation, even if a short probe succeeded at the same dimensions.
        logging.warning("Codec error. Retrying without hardware acceleration.")
        check()
        progress(0)
        return encode_stream(
            path,
            source,
            replace(s, gpu=False),
            replace(opts, encoder="CPU") if opts.encoder == "Auto" else opts,
            progress,
            check,
        )


def encode_stream(path, source, s, opts, progress, check):
    ext = Path(path).suffix.lower()
    if ext not in (".mp4", ".webm", ".gif"):
        raise ValueError("Choose MP4, WebM or GIF.")
    if Path(path).resolve() == Path(source).resolve():
        raise ValueError("Choose a different file from the source.")
    render = Renderer()
    s = replace(s, transparent=False)
    with open_media(source, s.gpu) as src:
        v, rate, total = timing(src)
        audio = (
            src.streams.audio[0]
            if src.streams.audio and opts.audio and ext != ".gif"
            else None
        )
        start = Fraction(src.start_time or 0, av.time_base)
        rate = Fraction(opts.fps) if opts.fps else rate
        if ext == ".gif":
            rate = min(rate, Fraction(100))
        estimate = round(total * opts.bitrate * 125) if opts.bitrate else 0
        # A low floor protects the destination without assuming a fixed
        # compression ratio. The muxer still handles real out-of-space errors.
        if not estimate and total > 0:
            estimate = round(total * (24000 if audio else 12000))
        with atomic(path, estimate) as tmp:
            with av.open(str(tmp), "w") as out:
                # Get display orientation before any packet can write the header.
                with open_media(source) as probe:
                    first = next(probe.decode(video=0), None)
                    if first is None:
                        raise ValueError("The video is empty or corrupted.")
                    h, w = unpack(first, probe.streams.video[0]).shape[:2]
                writer = Writer(out, s.target(w, h), rate, ext, opts)
                passthrough = bool(
                    audio
                    and ext == ".mp4"
                    and audio.codec_context.name == "aac"
                    and audio.codec_context.extradata
                )
                if passthrough:
                    dst = out.add_stream_from_template(audio)
                elif audio:
                    dst = out.add_stream(
                        "aac" if ext == ".mp4" else "libopus", rate=48000
                    )
                    dst.cctx.layout = "stereo"
                    dst.cctx.bit_rate = 160000
                    converter = av.AudioResampler(
                        format=dst.codec_context.format.name,
                        layout="stereo",
                        rate=48000,
                    )

                    def sound(frame):
                        for sample in converter.resample(frame):
                            for packet in dst.encode(sample):
                                out.mux(packet)

                pending = None
                tick = 0
                last_time = Fraction(0)

                def write(pixels, t, d):
                    nonlocal tick
                    if opts.fps or (ext == ".gif" and rate >= 100):
                        tick = max(tick, round(t * rate))
                        while tick < round((t + d) * rate):
                            check()
                            writer.push(pixels, Fraction(tick, rate), 1 / rate)
                            tick += 1
                    else:
                        writer.push(pixels, t, d)

                for packet in src.demux([v, audio] if audio else [v]):
                    check()
                    if passthrough and packet.stream == audio:
                        if packet.dts is not None:
                            offset = round(start / packet.time_base)
                            packet.dts -= offset
                            if packet.pts is not None:
                                packet.pts -= offset
                            packet.stream = dst
                            out.mux(packet)
                        continue
                    for frame in packet.decode():
                        if isinstance(frame, av.AudioFrame):
                            if frame.pts is not None:
                                frame.pts -= round(start / frame.time_base)
                            sound(frame)
                            continue
                        t = (
                            frame.pts * frame.time_base - start
                            if frame.pts is not None
                            else last_time
                        )
                        d = (
                            frame.duration * frame.time_base
                            if frame.duration
                            else 1 / rate
                        )
                        if pending:
                            old, pts, old_duration = pending
                            write(old, pts, t - pts if t > pts else old_duration)
                        elapsed = t + start - (v.start_time or 0) * v.time_base
                        pixels = render.render(
                            unpack(frame, v), s.at_time(float(elapsed)), True, check
                        ).pixels
                        pending = (pixels, t, d)
                        last_time = t + d
                        progress(min(0.995, float(t) / total) if total else 0)
                if not pending:
                    raise ValueError("No frames were decoded.")
                write(*pending)
                writer.finish()
                if audio and not passthrough:
                    sound(None)
                    for packet in dst.encode(None):
                        out.mux(packet)
            check()
            verify_video(tmp)
            check()
    progress(1.0)
    return writer.codec
