"""ASS subtitle generation (the format ffmpeg's ``ass``/``subtitles`` filters burn).

Only the small subset a phone video needs is modelled: a default style, a set
of timed text events, resolution-independent placement.  Everything here is
pure Python so it can be unit-tested without ffmpeg.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, List, Sequence

__all__ = ["ass_time", "escape_text", "Subtitle", "build_ass"]

_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: {name},{font},{font_size},{primary},&H000000FF,{outline_colour},&H80000000,{bold},0,0,0,100,100,0,0,1,{outline},0,{alignment},60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ass_time(seconds: float) -> str:
    """Format *seconds* as ASS timestamp ``H:MM:SS.cc`` (centiseconds)."""

    if seconds is None:
        raise ValueError("timestamp cannot be None")
    if seconds < 0:
        raise ValueError("timestamp cannot be negative: %r" % (seconds,))
    centis = int(math.floor(float(seconds) * 100 + 0.5 + 1e-9))
    hours, centis = divmod(centis, 360000)
    minutes, centis = divmod(centis, 6000)
    secs, centis = divmod(centis, 100)
    return "%d:%02d:%02d.%02d" % (hours, minutes, secs, centis)


def escape_text(text: str) -> str:
    """Escape text for an ASS dialogue line."""

    if text is None:
        raise ValueError("subtitle text cannot be None")
    return (
        str(text)
        .replace("\\", "\\\\")
        .replace("\n", "\\N")
        .replace("{", "\\{")
        .replace("}", "\\}")
    )


@dataclass(frozen=True)
class Subtitle:
    """One dialogue line, timed in seconds from the start of the video."""

    start: float
    end: float
    text: str

    def __post_init__(self) -> None:
        if self.start < 0:
            raise ValueError("subtitle start must be >= 0")
        if self.end <= self.start:
            raise ValueError("subtitle end must be greater than start")


def build_ass(
    subtitles: Sequence[Subtitle],
    *,
    width: int = 1080,
    height: int = 1920,
    font: str = "Noto Sans CJK SC",
    font_size: int = 64,
    primary: str = "&H00FFFFFF",
    outline_colour: str = "&H00101010",
    outline: float = 3.0,
    alignment: int = 2,
    margin_v: int = 240,
    bold: int = 0,
) -> str:
    """Render a complete ``.ass`` document for *subtitles*."""

    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    lines = [
        _HEADER.format(
            width=width,
            height=height,
            name="Default",
            font=font,
            font_size=font_size,
            primary=primary,
            outline_colour=outline_colour,
            bold=bold,
            outline=outline,
            alignment=alignment,
            margin_v=margin_v,
        )
    ]
    for sub in subtitles:
        lines.append(
            "Dialogue: 0,%s,%s,Default,,0,0,0,,%s"
            % (ass_time(sub.start), ass_time(sub.end), escape_text(sub.text))
        )
    return "\n".join(lines) + "\n"
