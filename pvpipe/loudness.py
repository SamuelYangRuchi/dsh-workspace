"""EBU R128 loudness measurement and normalisation through ffmpeg's loudnorm."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional

from . import ff

__all__ = [
    "LoudnessStats",
    "parse_loudnorm_json",
    "measure",
    "single_pass_filter",
    "two_pass_filter",
]

_JSON_BLOCK = re.compile(r"\{[^{}]*?\"input_i\"[^{}]*?\}", re.DOTALL)


@dataclass
class LoudnessStats:
    """The numbers ffmpeg's loudnorm filter prints for the measured input."""

    input_i: float
    input_tp: float
    input_lra: float
    input_thresh: float
    target_offset: float
    normalization_type: str = "dynamic"
    raw: dict = field(default_factory=dict)


def _as_float(data: dict, key: str) -> float:
    try:
        return float(data[key])
    except (KeyError, TypeError, ValueError):
        raise ValueError("loudnorm JSON is missing numeric field %r" % key) from None


def parse_loudnorm_json(text: str) -> LoudnessStats:
    """Extract and parse the JSON block loudnorm prints on stderr."""

    match = _JSON_BLOCK.search(text or "")
    if not match:
        raise ValueError("no loudnorm JSON block found in ffmpeg output")
    data = json.loads(match.group(0))
    return LoudnessStats(
        input_i=_as_float(data, "input_i"),
        input_tp=_as_float(data, "input_tp"),
        input_lra=_as_float(data, "input_lra"),
        input_thresh=_as_float(data, "input_thresh"),
        target_offset=_as_float(data, "target_offset"),
        normalization_type=str(data.get("normalization_type", "dynamic")),
        raw=data,
    )


def measure(path: str) -> LoudnessStats:
    """Measure the loudness of *path* (single ffmpeg pass, no encoding)."""

    proc = ff.run(
        [
            ff.ffmpeg_bin(),
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-af",
            "loudnorm=print_format=json",
            "-f",
            "null",
            "-",
        ],
        check=False,
    )
    return parse_loudnorm_json(proc.stderr)


def single_pass_filter(
    target_i: float = -16.0,
    target_tp: float = -1.5,
    lra: float = 11.0,
) -> str:
    """One-pass loudnorm filter: cheap, always works when loudnorm exists."""

    return "loudnorm=I=%.1f:TP=%.1f:LRA=%.1f" % (target_i, target_tp, lra)


def two_pass_filter(
    stats: LoudnessStats,
    target_i: float = -16.0,
    target_tp: float = -1.5,
    lra: float = 11.0,
    linear: bool = True,
) -> str:
    """Second-pass filter using the measurements from :func:`measure`."""

    return (
        "loudnorm=I=%.1f:TP=%.1f:LRA=%.1f"
        ":measured_I=%.2f:measured_TP=%.2f:measured_LRA=%.2f:measured_thresh=%.2f"
        ":offset=%.2f:linear=%s"
        % (
            target_i,
            target_tp,
            lra,
            stats.input_i,
            stats.input_tp,
            stats.input_lra,
            stats.input_thresh,
            stats.target_offset,
            "true" if linear else "false",
        )
    )
