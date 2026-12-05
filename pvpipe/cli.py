"""Command line interface: ``pvpipe <command>``.

Commands map one-to-one onto the pipeline stages so every step can be run (and
debugged) on its own:

    probe / caps / assemble / loudnorm / cover / subtitle / tonemap / demo
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, ass, assemble as asm, ff, hdr, loudness

__all__ = ["build_parser", "main"]


def _quote_filter_value(value) -> str:
    """Quote a path for use as an inline filter option value."""

    text = str(value).replace("\\", "\\\\").replace("'", "\\'")
    return "'" + text + "'"


def _fmt_bytes(size: int) -> str:
    size = float(size or 0)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            return "%.1f %s" % (size, unit)
        size /= 1024
    return "%.1f GiB" % size  # pragma: no cover


def _fmt_duration(seconds) -> str:
    if seconds is None:
        return "unknown"
    return "%.2f s" % seconds


def _fmt_fps(fps) -> str:
    if not fps:
        return "?"
    return ("%.3f" % fps).rstrip("0").rstrip(".")


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------


def cmd_probe(args) -> int:
    info = ff.probe(args.path)
    if args.json:
        print(json.dumps(info.as_dict(), ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    print("file     : %s" % info.path)
    print("duration : %s" % _fmt_duration(info.duration))
    if info.has_video:
        width, height = info.display_size
        print(
            "video    : %s %dx%d @ %s fps, %s"
            % (info.vcodec, width, height, _fmt_fps(info.fps), info.pix_fmt)
        )
        if info.is_hdr:
            print(
                "hdr      : yes (transfer=%s, primaries=%s)"
                % (info.color_transfer, info.color_primaries)
            )
        else:
            print("hdr      : no (transfer=%s)" % info.color_transfer)
    if info.has_audio:
        print("audio    : %s" % info.acodec)
    print("size     : %s" % _fmt_bytes(info.size_bytes))
    return 0


def cmd_caps(args) -> int:
    filters = ff.filters()
    encoders = ff.encoders()
    print("ffmpeg   : %s" % ff.ffmpeg_bin())
    print("ffprobe  : %s" % ff.ffprobe_bin())
    print(
        "filters  : %s"
        % "  ".join(
            "%s=%s" % (name, "yes" if name in filters else "no")
            for name in ("xfade", "loudnorm", "tonemap", "zscale", "ass", "subtitles")
        )
    )
    print(
        "encoders : %s"
        % "  ".join(
            "%s=%s" % (name, "yes" if name in encoders else "no")
            for name in ("libx264", "h264_mediacodec", "mpeg4", "aac")
        )
    )
    try:
        print("picked   : %s" % ff.video_encoder_args()[1])
    except ff.FFmpegError:
        print("picked   : (no usable video encoder)")
    print("totals   : %d filters, %d encoders" % (len(filters), len(encoders)))
    return 0


def cmd_assemble(args) -> int:
    source = ff.probe(args.input)
    segments = asm.parse_segments(args.segments)
    crossfade = args.xfade if len(segments) > 1 else 0.0
    print(
        "source   : %s%s"
        % (args.input, "" if source.has_audio else "  (no audio track: silence will be synthesised)")
    )
    print(
        "segments : %d, crossfade %.2fs -> %.2fs"
        % (len(segments), crossfade, asm._output_duration(segments, crossfade))
    )
    out = asm.assemble(
        args.input,
        args.output,
        segments=segments,
        size=args.size,
        fps=args.fps,
        crossfade=crossfade,
        with_audio=source.has_audio,
    )
    print(
        "output   : %s (%s, %s)"
        % (args.output, _fmt_bytes(out.size_bytes), _fmt_duration(out.duration))
    )
    return 0


def cmd_loudnorm(args) -> int:
    info = ff.probe(args.input)
    if not info.has_audio:
        raise ValueError("%s has no audio stream to normalise" % args.input)
    stats = loudness.measure(args.input)
    if args.measure_only:
        print(json.dumps(stats.raw, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    if args.two_pass:
        afilter = loudness.two_pass_filter(stats, args.target_i, args.tp, args.lra)
    else:
        afilter = loudness.single_pass_filter(args.target_i, args.tp, args.lra)

    ff.run(
        [
            ff.ffmpeg_bin(),
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-i",
            args.input,
            "-af",
            afilter,
            "-c:v",
            "copy",
            *ff.audio_encoder_args(),
            args.output,
        ]
    )
    after = loudness.measure(args.output)
    print(
        "input    : %.2f LUFS, true peak %.2f dBTP"
        % (stats.input_i, stats.input_tp)
    )
    print(
        "output   : %.2f LUFS, true peak %.2f dBTP -> %s"
        % (after.input_i, after.input_tp, args.output)
    )
    return 0


def cmd_cover(args) -> int:
    ff.run(
        [
            ff.ffmpeg_bin(),
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-ss",
            "%.3f" % args.time,
            "-i",
            args.input,
            "-frames:v",
            "1",
            "-q:v",
            "2",
            args.output,
        ]
    )
    print("cover    : %s" % args.output)
    return 0


def cmd_subtitle(args) -> int:
    if not (ff.has_filter("ass") or ff.has_filter("subtitles")):
        raise hdr.MissingFilterError(
            "this ffmpeg build has no libass (neither the 'ass' nor the "
            "'subtitles' filter is available)"
        )
    if not Path(args.ass_file).is_file():
        raise ValueError("subtitle file not found: %s" % args.ass_file)
    name = "ass" if ff.has_filter("ass") else "subtitles"
    vfilter = "%s=filename=%s" % (name, _quote_filter_value(args.ass_file))
    ff.run_encoded(
        lambda video_args: [
            ff.ffmpeg_bin(),
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-i",
            args.input,
            "-vf",
            vfilter,
            *video_args,
            *ff.audio_encoder_args(),
            args.output,
        ],
        label="subtitle",
    )
    print("subtitled: %s -> %s" % (args.ass_file, args.output))
    return 0


def cmd_tonemap(args) -> int:
    info = ff.probe(args.input)
    if not info.is_hdr:
        print(
            "pvpipe: note: input reports transfer=%s, primaries=%s (not HDR); "
            "tone-mapping anyway" % (info.color_transfer, info.color_primaries),
            file=sys.stderr,
        )
    hdr.tonemap(args.input, args.output, peak=args.peak)
    out = ff.probe(args.output)
    print(
        "tonemap  : %s -> %s (%s, %s)"
        % (args.input, args.output, _fmt_bytes(out.size_bytes), _fmt_duration(out.duration))
    )
    return 0


def cmd_demo(args) -> int:
    """End-to-end smoke test on synthetic footage: no personal media needed."""

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    width, height = asm.parse_size(args.size)
    duration = float(args.duration)
    if duration <= 0:
        raise ValueError("--duration must be > 0")
    crossfade = round(min(0.5, duration / 3.0), 2)
    source_seconds = duration * 3
    source_filter = (
        str(args.source).replace("{width}", str(width)).replace("{height}", str(height))
    )

    print(
        "[1/5] synthesising %.1fs of test footage at %dx%d @ 30fps"
        % (source_seconds, width, height)
    )
    print("      source  : %s" % source_filter)
    source = outdir / "source.mp4"
    encoder = ff.run_encoded(
        lambda video_args: [
            ff.ffmpeg_bin(),
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            source_filter,
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=220:sample_rate=48000",
            "-t",
            "%.3f" % source_seconds,
            *video_args,
            *ff.audio_encoder_args(),
            "-shortest",
            str(source),
        ],
        label="demo source",
    )
    print("      encoder: %s" % encoder)

    print("[2/5] cross-fading 3 segments (%.2fs fade)" % crossfade)
    segments = asm.parse_segments(
        "0:%.2f,%.2f:%.2f,%.2f:%.2f" % (duration, duration, duration, duration * 2, duration)
    )
    assembled = outdir / "assembled.mp4"
    ff.run(
        asm.build_assemble_command(
            source,
            assembled,
            segments=segments,
            size="%dx%d" % (width, height),
            fps=30,
            crossfade=crossfade,
            with_audio=True,
        )
    )

    stage = assembled
    if ff.has_filter("ass") or ff.has_filter("subtitles"):
        print("[3/5] burning ASS subtitles")
        ass_path = outdir / "demo.ass"
        font_size = max(14, height // 16)
        subtitles = [
            ass.Subtitle(0.3, min(1.8, duration), "PVPIPE DEMO"),
            ass.Subtitle(
                duration + 0.3, max(duration + 0.8, duration * 2 - 0.3), "phone-native video pipeline"
            ),
            ass.Subtitle(
                duration * 2 + 0.3,
                max(duration * 2 + 0.8, duration * 3 - 0.4),
                "HDR -> SDR . xfade . -16 LUFS",
            ),
        ]
        ass_path.write_text(
            ass.build_ass(
                subtitles,
                width=width,
                height=height,
                font_size=font_size,
                margin_v=max(20, height // 5),
            ),
            encoding="utf-8",
        )
        subtitled = outdir / "subtitled.mp4"
        ff.run_encoded(
            lambda video_args: [
                ff.ffmpeg_bin(),
                "-hide_banner",
                "-v",
                "error",
                "-y",
                "-i",
                str(stage),
                "-vf",
                "ass=filename=%s" % _quote_filter_value(str(ass_path)),
                *video_args,
                *ff.audio_encoder_args(),
                str(subtitled),
            ],
            label="subtitle",
        )
        stage = subtitled
    else:
        print("[3/5] skipped: this ffmpeg build has no libass (ass/subtitles filter)")

    print("[4/5] normalising loudness to -16 LUFS / TP -1.5 dB")
    final = outdir / "final.mp4"
    ff.run(
        [
            ff.ffmpeg_bin(),
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-i",
            str(stage),
            "-af",
            loudness.single_pass_filter(),
            "-c:v",
            "copy",
            *ff.audio_encoder_args(),
            str(final),
        ]
    )

    print("[5/5] extracting cover frame and contact sheet")
    info = ff.probe(str(final))
    cover_time = (info.duration or 1.0) / 2.0
    ff.run(
        [
            ff.ffmpeg_bin(),
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-ss",
            "%.3f" % cover_time,
            "-i",
            str(final),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(outdir / "cover.jpg"),
        ]
    )
    ff.run(
        [
            ff.ffmpeg_bin(),
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-i",
            str(final),
            "-vf",
            "fps=1/%.2f,scale=%d:-2,tile=3x1" % (max(0.5, duration), max(64, width // 2)),
            "-frames:v",
            "1",
            str(outdir / "contact-sheet.jpg"),
        ]
    )

    report = {
        "generator": "pvpipe demo %s" % __version__,
        "settings": {
            "size": [width, height],
            "segment_seconds": duration,
            "crossfade_seconds": crossfade,
            "fps": 30,
            "video_encoder": encoder,
        },
        "artifacts": {
            name: str(outdir / name)
            for name in (
                "source.mp4",
                "assembled.mp4",
                "final.mp4",
                "cover.jpg",
                "contact-sheet.jpg",
            )
        },
        "final": info.as_dict(),
    }
    (outdir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    print(
        "done     : %s (%s, %s)"
        % (final, _fmt_bytes(info.size_bytes), _fmt_duration(info.duration))
    )
    print("report   : %s" % (outdir / "report.json"))
    return 0


# --------------------------------------------------------------------------
# parser
# --------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pvpipe",
        description="Phone-native video pipeline built on ffmpeg.",
    )
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    sub = parser.add_subparsers(dest="command")

    sp = sub.add_parser("probe", help="inspect a media file")
    sp.add_argument("path")
    sp.add_argument("--json", action="store_true", help="print a JSON document")
    sp.set_defaults(func=cmd_probe)

    sp = sub.add_parser("caps", help="show what the installed ffmpeg can do")
    sp.set_defaults(func=cmd_caps)

    sp = sub.add_parser("assemble", help="trim N segments and cross-fade them")
    sp.add_argument("input")
    sp.add_argument("output")
    sp.add_argument("--segments", required=True, help="START:DURATION,... e.g. 0:7,12:7")
    sp.add_argument("--size", default="1080x1920")
    sp.add_argument("--fps", type=float, default=30.0)
    sp.add_argument("--xfade", type=float, default=0.6, help="cross-fade seconds")
    sp.set_defaults(func=cmd_assemble)

    sp = sub.add_parser("loudnorm", help="EBU R128 loudness normalisation")
    sp.add_argument("input")
    sp.add_argument("output")
    sp.add_argument("--i", dest="target_i", type=float, default=-16.0)
    sp.add_argument("--tp", type=float, default=-1.5)
    sp.add_argument("--lra", type=float, default=11.0)
    sp.add_argument("--measure-only", action="store_true", help="only print measurements")
    sp.add_argument("--two-pass", action="store_true", help="use measured values (better)")
    sp.set_defaults(func=cmd_loudnorm)

    sp = sub.add_parser("cover", help="extract a cover frame")
    sp.add_argument("input")
    sp.add_argument("output")
    sp.add_argument("--time", type=float, default=1.0)
    sp.set_defaults(func=cmd_cover)

    sp = sub.add_parser("subtitle", help="burn an .ass subtitle file")
    sp.add_argument("input")
    sp.add_argument("output")
    sp.add_argument("--ass", dest="ass_file", required=True)
    sp.set_defaults(func=cmd_subtitle)

    sp = sub.add_parser("tonemap", help="HDR (HLG/PQ) to SDR tone-mapping")
    sp.add_argument("input")
    sp.add_argument("output")
    sp.add_argument("--peak", type=float, default=100.0)
    sp.set_defaults(func=cmd_tonemap)

    sp = sub.add_parser("demo", help="run the full pipeline on synthetic footage")
    sp.add_argument("--outdir", default="build/demo")
    sp.add_argument("--size", default="320x568")
    sp.add_argument("--duration", type=float, default=2.0)
    sp.add_argument(
        "--source",
        default="testsrc2=size={width}x{height}:rate=30",
        help="lavfi source filter for the demo footage ({width}/{height} are substituted)",
    )
    sp.set_defaults(func=cmd_demo)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    try:
        return int(args.func(args) or 0)
    except (ff.FFmpegError, hdr.MissingFilterError, ValueError) as exc:
        print("pvpipe: error: %s" % exc, file=sys.stderr)
        return 1
    except KeyboardInterrupt:  # pragma: no cover
        return 130


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
