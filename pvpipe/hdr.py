"""HDR (HLG / PQ) to SDR tone-mapping helpers.

Tone-mapping needs ``zscale`` (libzimg) and ``tonemap``.  Lean Android ffmpeg
builds often ship ``tonemap`` without ``zscale``; in that case raising a clear
:class:`MissingFilterError` beats a cryptic filtergraph error.
"""

from __future__ import annotations

from . import ff

__all__ = [
    "HDR_TRANSFERS",
    "MissingFilterError",
    "require_zscale",
    "tonemap_chain",
    "is_hdr",
    "tonemap_command",
    "tonemap",
]

HDR_TRANSFERS = frozenset({"arib-std-b67", "smpte2084"})


class MissingFilterError(RuntimeError):
    """Raised when the current ffmpeg build lacks a required filter."""


def require_zscale() -> None:
    """Fail early and clearly when HDR tone-mapping is not possible."""

    if not ff.has_filter("zscale"):
        raise MissingFilterError(
            "'zscale' (libzimg) is missing from this ffmpeg build; "
            "HDR tone-mapping needs a full build (e.g. a distro package or a "
            "BtbN/gyan static build)"
        )


def tonemap_chain(peak: float = 100.0) -> str:
    """Filter chain: HLG/PQ -> linear -> Hable tone-map -> BT.709 SDR."""

    return (
        "zscale=t=linear:npl={peak},"
        "format=gbrpf32le,"
        "zscale=p=bt709,"
        "tonemap=hable:desat=0,"
        "zscale=t=bt709:m=bt709:r=tv,"
        "format=yuv420p"
    ).format(peak=peak)


def is_hdr(probe: ff.Probe) -> bool:
    """True when the probed video carries an HDR transfer or BT.2020 primaries."""

    return probe.is_hdr


def tonemap_command(
    src: str, out: str, *, peak: float = 100.0, video_args=None
) -> list:
    """Build the ffmpeg argument list performing the tone-map."""

    encoder_args = list(video_args) if video_args is not None else ff.video_encoder_args()
    return [
        ff.ffmpeg_bin(),
        "-hide_banner",
        "-v",
        "error",
        "-y",
        "-i",
        str(src),
        "-vf",
        tonemap_chain(peak),
        *encoder_args,
        "-c:a",
        "copy",
        str(out),
    ]


def tonemap(src: str, out: str, *, peak: float = 100.0) -> None:
    """Tone-map *src* to SDR, keeping the audio track untouched."""

    require_zscale()
    ff.run_encoded(
        lambda video_args: tonemap_command(src, out, peak=peak, video_args=video_args),
        label="tonemap",
    )
