"""Discovery, capability detection and media probing around ffmpeg/ffprobe.

The pipeline targets very different ffmpeg builds: a lean NDK build on Android
(no libass, no zscale, hardware H.264 encoder only) and a full distro build on
Linux CI (libx264, libass, zimg).  Every capability is detected up front so
features can degrade instead of crashing with cryptic filter errors.
"""

from __future__ import annotations

import functools
import json
import os
import re
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from typing import List, Optional, Sequence

__all__ = [
    "FFmpegError",
    "Probe",
    "ffmpeg_bin",
    "ffprobe_bin",
    "run",
    "filters",
    "has_filter",
    "encoders",
    "has_encoder",
    "video_encoder_args",
    "video_encoder_candidates",
    "run_encoded",
    "audio_encoder_args",
    "probe",
]

HDR_TRANSFERS = frozenset({"arib-std-b67", "smpte2084"})

# ffmpeg builds differ here: district builds print a 3-char filter flag column
# (" TSC xfade"), while lean Android NDK builds print only 2 (" .S xfade").
_FILTER_RE = re.compile(r"^\s*[A-Z.]{2,3}\s+([A-Za-z0-9_]+)\s+\S*->\S+")
_ENCODER_RE = re.compile(r"^\s*[VAS][A-Z.]{5}\s+([A-Za-z0-9_]+)\s")


class FFmpegError(RuntimeError):
    """Raised when an ffmpeg/ffprobe invocation exits non-zero."""

    def __init__(self, cmd: Sequence[str], returncode: int, stderr: str = "") -> None:
        self.cmd = list(cmd)
        self.returncode = returncode
        self.stderr = stderr
        pretty = " ".join(shlex.quote(part) for part in cmd)
        tail = "\n".join(stderr.strip().splitlines()[-8:])
        message = "ffmpeg exited with %d: %s" % (returncode, pretty)
        if tail:
            message = message + "\n" + tail
        super().__init__(message)


def ffmpeg_bin() -> str:
    """Path to the ffmpeg binary (``PVPIPE_FFMPEG`` wins over ``PATH``)."""

    return os.environ.get("PVPIPE_FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"


def ffprobe_bin() -> str:
    """Path to the ffprobe binary (``PVPIPE_FFPROBE`` wins over ``PATH``)."""

    return os.environ.get("PVPIPE_FFPROBE") or shutil.which("ffprobe") or "ffprobe"


def run(cmd: Sequence[str], *, check: bool = True) -> subprocess.CompletedProcess:
    """Run *cmd*, capturing text output, raising :class:`FFmpegError` on failure."""

    proc = subprocess.run(
        list(cmd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and proc.returncode != 0:
        raise FFmpegError(cmd, proc.returncode, proc.stderr)
    return proc


def _parse_filter_names(output: str) -> frozenset:
    names = set()
    for line in output.splitlines():
        match = _FILTER_RE.match(line)
        if match:
            names.add(match.group(1))
    return frozenset(names)


def _parse_encoder_names(output: str) -> frozenset:
    names = set()
    for line in output.splitlines():
        match = _ENCODER_RE.match(line)
        if match:
            names.add(match.group(1))
    return frozenset(names)


@functools.lru_cache(maxsize=1)
def filters() -> frozenset:
    """Names of the filters compiled into the current ffmpeg build."""

    proc = run([ffmpeg_bin(), "-hide_banner", "-filters"], check=False)
    return _parse_filter_names(proc.stdout)


@functools.lru_cache(maxsize=1)
def encoders() -> frozenset:
    """Names of the encoders compiled into the current ffmpeg build."""

    proc = run([ffmpeg_bin(), "-hide_banner", "-encoders"], check=False)
    return _parse_encoder_names(proc.stdout)


def has_filter(name: str) -> bool:
    """True when *name* is available in the current ffmpeg build."""

    return name in filters()


def has_encoder(name: str) -> bool:
    """True when *name* is available in the current ffmpeg build."""

    return name in encoders()


#: Preference order for H.264-class video encoders: quality first, hardware
#: encoder next (all an Android phone usually has), last-resort mpeg4.
_ENCODER_PREFERENCE = (
    ("libx264", ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"]),
    ("h264_mediacodec", ["-c:v", "h264_mediacodec", "-b:v", "3M"]),
    ("mpeg4", ["-c:v", "mpeg4", "-q:v", "4"]),
)


def video_encoder_candidates() -> List[tuple]:
    """Available video encoders as ``(name, args)`` pairs, best quality first."""

    available = encoders()
    return [
        (name, list(args) + ["-pix_fmt", "yuv420p"])
        for name, args in _ENCODER_PREFERENCE
        if name in available
    ]


def video_encoder_args() -> List[str]:
    """Pick the best available video encoder and return its CLI arguments."""

    candidates = video_encoder_candidates()
    if not candidates:
        raise FFmpegError(
            [ffmpeg_bin()],
            1,
            "no supported video encoder (libx264 / h264_mediacodec / mpeg4)",
        )
    return candidates[0][1]


def run_encoded(build_cmd, *, label: str = "encode") -> str:
    """Run an ffmpeg command built around video-encoder args, with fallback.

    Android's MediaCodec encoder fails intermittently ("dequeue input buffer
    failed", "Error submitting video frame"); a failed attempt rolls over to
    the next available encoder instead of aborting the whole pipeline.

    *build_cmd* receives the encoder CLI arguments and must return the full
    ffmpeg argument list.  Returns the name of the encoder that succeeded.
    """

    candidates = video_encoder_candidates()
    if not candidates:
        raise FFmpegError(
            [ffmpeg_bin()],
            1,
            "no supported video encoder (libx264 / h264_mediacodec / mpeg4)",
        )
    failures = []
    for name, args in candidates:
        proc = run(build_cmd(list(args)), check=False)
        if proc.returncode == 0:
            return name
        tail = proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else ""
        failures.append("%s: %s" % (name, tail))
    raise FFmpegError(
        [ffmpeg_bin()],
        1,
        "all video encoders failed (%s):\n%s" % (label, "\n".join(failures)),
    )


def audio_encoder_args() -> List[str]:
    """Return AAC encoder arguments, raising when the build has no AAC."""

    if not has_encoder("aac"):
        raise FFmpegError([ffmpeg_bin()], 1, "no 'aac' encoder in this ffmpeg build")
    return ["-c:a", "aac", "-b:a", "160k", "-ac", "2"]


def _parse_rate(rate: Optional[str]) -> Optional[float]:
    if not rate or "/" not in rate:
        return None
    num, _, den = rate.partition("/")
    try:
        value = float(num) / float(den)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return value if value > 0 else None


def _rotation_of(video: dict) -> int:
    rotate = (video.get("tags") or {}).get("rotate")
    if rotate is not None:
        try:
            return int(float(rotate))
        except (TypeError, ValueError):
            pass
    for item in video.get("side_data_list") or []:
        if "rotation" in item:
            try:
                return int(float(item["rotation"]))
            except (TypeError, ValueError):
                continue
    return 0


@dataclass
class Probe:
    """Normalised ffprobe result (the subset the pipeline actually needs)."""

    path: str
    duration: Optional[float] = None
    width: int = 0
    height: int = 0
    fps: Optional[float] = None
    vcodec: Optional[str] = None
    acodec: Optional[str] = None
    pix_fmt: Optional[str] = None
    color_transfer: Optional[str] = None
    color_primaries: Optional[str] = None
    rotation: int = 0
    size_bytes: int = 0
    format_name: Optional[str] = None

    @property
    def has_video(self) -> bool:
        return self.vcodec is not None

    @property
    def has_audio(self) -> bool:
        return self.acodec is not None

    @property
    def is_hdr(self) -> bool:
        return self.color_transfer in HDR_TRANSFERS or self.color_primaries == "bt2020"

    @property
    def display_size(self):
        """Resolution as the eye sees it (rotation applied)."""

        if self.rotation % 180 == 90:
            return (self.height, self.width)
        return (self.width, self.height)

    def as_dict(self) -> dict:
        return {
            "path": self.path,
            "duration": self.duration,
            "display_size": list(self.display_size),
            "fps": self.fps,
            "video_codec": self.vcodec,
            "audio_codec": self.acodec,
            "pix_fmt": self.pix_fmt,
            "color_transfer": self.color_transfer,
            "color_primaries": self.color_primaries,
            "rotation": self.rotation,
            "size_bytes": self.size_bytes,
            "format": self.format_name,
            "hdr": self.is_hdr,
        }


def probe(path: str) -> Probe:
    """Inspect *path* with ffprobe and return a :class:`Probe`."""

    proc = run(
        [
            ffprobe_bin(),
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ]
    )
    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams") or []
    fmt = data.get("format") or {}
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)

    result = Probe(path=str(path), format_name=fmt.get("format_name"))
    try:
        result.duration = float(fmt.get("duration"))
    except (TypeError, ValueError):
        result.duration = None
    try:
        result.size_bytes = int(fmt.get("size") or 0)
    except (TypeError, ValueError):
        result.size_bytes = 0

    if video:
        result.vcodec = video.get("codec_name")
        result.width = int(video.get("width") or 0)
        result.height = int(video.get("height") or 0)
        result.pix_fmt = video.get("pix_fmt")
        result.color_transfer = video.get("color_transfer")
        result.color_primaries = video.get("color_primaries")
        result.rotation = _rotation_of(video)
        result.fps = _parse_rate(video.get("avg_frame_rate") or video.get("r_frame_rate"))
        if result.duration is None:
            try:
                result.duration = float(video.get("duration"))
            except (TypeError, ValueError):
                result.duration = None

    if audio:
        result.acodec = audio.get("codec_name")
    return result
