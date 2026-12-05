"""Multi-segment assembly: trim N ranges out of one source, then cross-fade.

The filtergraph is built explicitly (rather than via ``-ss`` inputs) so the
xfade offsets stay predictable and unit-testable:

    offset(k) = sum(duration of the first k segments) - k * crossfade

Audio is cross-faded with ``acrossfade``; when the source has no audio track a
silent ``anullsrc`` track is generated, so the output is always muxable.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Sequence

from . import ff

__all__ = ["Segment", "parse_segments", "parse_size", "build_assemble_command", "assemble"]

_SIZE_RE = re.compile(r"^(\d+)[xX](\d+)$")


@dataclass(frozen=True)
class Segment:
    """One ``[start, start + duration)`` window of the source."""

    start: float
    duration: float


def parse_segments(spec: str) -> List[Segment]:
    """Parse ``"0:7,12:7"`` into a list of :class:`Segment`."""

    if spec is None or not str(spec).strip():
        raise ValueError("segments spec is empty, expected e.g. '0:7,12:7'")
    segments: List[Segment] = []
    for chunk in str(spec).split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = chunk.split(":")
        if len(parts) != 2:
            raise ValueError("bad segment %r, expected START:DURATION" % chunk)
        try:
            start = float(parts[0])
            duration = float(parts[1])
        except ValueError:
            raise ValueError("bad segment %r, expected numbers" % chunk) from None
        if start < 0:
            raise ValueError("segment start must be >= 0: %r" % chunk)
        if duration <= 0:
            raise ValueError("segment duration must be > 0: %r" % chunk)
        segments.append(Segment(start=start, duration=duration))
    if not segments:
        raise ValueError("segments spec is empty, expected e.g. '0:7,12:7'")
    return segments


def parse_size(size: str):
    """Parse ``"1080x1920"`` into ``(1080, 1920)``."""

    match = _SIZE_RE.match(str(size).strip()) if size else None
    if not match:
        raise ValueError("bad size %r, expected WIDTHxHEIGHT" % (size,))
    width, height = int(match.group(1)), int(match.group(2))
    if width <= 0 or height <= 0:
        raise ValueError("size must be positive: %r" % (size,))
    return width, height


def _output_duration(segments: Sequence[Segment], crossfade: float) -> float:
    return sum(seg.duration for seg in segments) - crossfade * (len(segments) - 1)


def build_assemble_command(
    src: str,
    out: str,
    *,
    segments: Sequence[Segment],
    size: str = "1080x1920",
    fps: float = 30.0,
    crossfade: float = 0.6,
    with_audio: bool = True,
    video_args: Optional[Sequence[str]] = None,
    audio_args: Optional[Sequence[str]] = None,
) -> List[str]:
    """Build the ffmpeg argument list for the assembly."""

    if not segments:
        raise ValueError("at least one segment is required")
    width, height = parse_size(size)
    if fps <= 0:
        raise ValueError("fps must be > 0")
    if len(segments) > 1:
        if crossfade <= 0:
            raise ValueError("crossfade must be > 0 when assembling several segments")
        for seg in segments:
            if seg.duration <= crossfade:
                raise ValueError(
                    "segment duration (%.2fs) must be greater than the crossfade (%.2fs)"
                    % (seg.duration, crossfade)
                )

    chain: List[str] = []
    for index, seg in enumerate(segments):
        chain.append(
            "[0:v]trim=start=%.3f:duration=%.3f,setpts=PTS-STARTPTS,"
            "scale=%d:%d:force_original_aspect_ratio=decrease,"
            "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black,"
            "setsar=1,fps=%s,format=yuv420p[v%d]"
            % (seg.start, seg.duration, width, height, width, height, _num(fps), index)
        )

    video_label = "[v0]"
    if len(segments) > 1:
        for index in range(1, len(segments)):
            # xfade offset: leading duration minus the cross-fades already spent
            offset = sum(seg.duration for seg in segments[:index]) - index * crossfade
            chain.append(
                "%s[v%d]xfade=transition=fade:duration=%.3f:offset=%.3f[vx%d]"
                % (video_label, index, crossfade, offset, index)
            )
            video_label = "[vx%d]" % index

    inputs = ["-i", str(src)]
    if with_audio:
        for index, seg in enumerate(segments):
            chain.append(
                "[0:a]atrim=start=%.3f:duration=%.3f,asetpts=PTS-STARTPTS,"
                "aresample=48000:async=1,"
                "aformat=sample_fmts=fltp:channel_layouts=stereo[a%d]"
                % (seg.start, seg.duration, index)
            )
        audio_label = "[a0]"
        if len(segments) > 1:
            for index in range(1, len(segments)):
                chain.append(
                    "%s[a%d]acrossfade=d=%.3f:c1=tri:c2=tri[ax%d]"
                    % (audio_label, index, crossfade, index)
                )
                audio_label = "[ax%d]" % index
    else:
        total = _output_duration(segments, crossfade)
        inputs += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        chain.append(
            "[1:a]atrim=start=0:duration=%.3f,asetpts=PTS-STARTPTS,"
            "aformat=sample_fmts=fltp:channel_layouts=stereo[aout]" % total
        )
        audio_label = "[aout]"

    return [
        ff.ffmpeg_bin(),
        "-hide_banner",
        "-v",
        "error",
        "-y",
        *inputs,
        "-filter_complex",
        ";".join(chain),
        "-map",
        video_label,
        "-map",
        audio_label,
        *(video_args if video_args is not None else ff.video_encoder_args()),
        *(audio_args if audio_args is not None else ff.audio_encoder_args()),
        "-movflags",
        "+faststart",
        str(out),
    ]


def assemble(
    src: str,
    out: str,
    *,
    segments: Sequence[Segment],
    size: str = "1080x1920",
    fps: float = 30.0,
    crossfade: float = 0.6,
    with_audio: bool = True,
) -> ff.Probe:
    """Run the assembly and return the probe of the produced file."""

    def build(video_args):
        return build_assemble_command(
            src,
            out,
            segments=segments,
            size=size,
            fps=fps,
            crossfade=crossfade,
            with_audio=with_audio,
            video_args=video_args,
        )

    ff.run_encoded(build, label="assemble")
    return ff.probe(str(out))


def _num(value: float) -> str:
    """Render 30.0 as ``30`` but 29.97 as ``29.97``."""

    return ("%f" % value).rstrip("0").rstrip(".") or "0"
