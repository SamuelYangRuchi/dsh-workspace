"""Tests for pvpipe.assemble argument/filtergraph construction (no ffmpeg)."""

import unittest

from pvpipe import assemble

VIDEO_ARGS = ["-c:v", "libx264"]
AUDIO_ARGS = ["-c:a", "aac"]


def build(segments, **kwargs):
    return assemble.build_assemble_command(
        "in.mp4",
        "out.mp4",
        segments=segments,
        video_args=VIDEO_ARGS,
        audio_args=AUDIO_ARGS,
        **kwargs,
    )


class ParseSegmentsTests(unittest.TestCase):
    def test_parses_multiple_segments(self):
        segments = assemble.parse_segments("0:7,12:7")
        self.assertEqual(len(segments), 2)
        self.assertEqual(segments[0].start, 0.0)
        self.assertEqual(segments[0].duration, 7.0)
        self.assertEqual(segments[1].start, 12.0)

    def test_tolerates_whitespace(self):
        segments = assemble.parse_segments(" 1.5 : 2 , 5:3 ")
        self.assertEqual(len(segments), 2)
        self.assertAlmostEqual(segments[0].start, 1.5)

    def test_rejects_empty(self):
        for spec in ("", "   ", None):
            with self.assertRaises(ValueError):
                assemble.parse_segments(spec)

    def test_rejects_malformed(self):
        for spec in ("abc", "0", "1:2:3", "0:-2", "-1:2"):
            with self.assertRaises(ValueError):
                assemble.parse_segments(spec)


class ParseSizeTests(unittest.TestCase):
    def test_parses(self):
        self.assertEqual(assemble.parse_size("1080x1920"), (1080, 1920))
        self.assertEqual(assemble.parse_size("320X568"), (320, 568))

    def test_rejects(self):
        for value in ("", "1080", "1080x", "axb", "0x0"):
            with self.assertRaises(ValueError):
                assemble.parse_size(value)


class BuildCommandTests(unittest.TestCase):
    def test_two_segments_crossfade_offsets(self):
        args = build(assemble.parse_segments("0:3,10:3"), crossfade=0.5)
        graph = args[args.index("-filter_complex") + 1]
        self.assertIn("xfade=transition=fade:duration=0.500:offset=2.500", graph)
        self.assertIn("acrossfade=d=0.500:c1=tri:c2=tri", graph)
        self.assertIn("[vx1]", args)
        self.assertIn("-map", args)
        self.assertIn("out.mp4", args)

    def test_three_segment_offsets(self):
        args = build(assemble.parse_segments("0:3,4:3,8:3"), crossfade=0.5)
        graph = args[args.index("-filter_complex") + 1]
        self.assertIn("offset=2.500", graph)
        self.assertIn("offset=5.000", graph)

    def test_single_segment_has_no_transitions(self):
        args = build(assemble.parse_segments("0:3"), crossfade=0.5)
        graph = args[args.index("-filter_complex") + 1]
        self.assertNotIn("xfade", graph)
        self.assertNotIn("acrossfade", graph)
        self.assertIn("trim=start=0.000:duration=3.000", graph)

    def test_missing_audio_synthesises_silence(self):
        args = build(assemble.parse_segments("0:3,5:3"), crossfade=0.5, with_audio=False)
        self.assertIn("anullsrc=r=48000:cl=stereo", args)
        graph = args[args.index("-filter_complex") + 1]
        self.assertIn("[1:a]atrim=start=0:duration=5.500", graph)

    def test_fps_and_size_are_applied(self):
        args = build(assemble.parse_segments("0:3"), size="1920x1080", fps=29.97)
        graph = args[args.index("-filter_complex") + 1]
        self.assertIn("scale=1920:1080", graph)
        self.assertIn("pad=1920:1080", graph)
        self.assertIn("fps=29.97", graph)

    def test_integer_fps_is_rendered_without_decimals(self):
        args = build(assemble.parse_segments("0:3"), fps=30.0)
        graph = args[args.index("-filter_complex") + 1]
        self.assertIn("fps=30,", graph)

    def test_segment_shorter_than_crossfade_rejected(self):
        with self.assertRaises(ValueError):
            build(assemble.parse_segments("0:0.2,1:3"), crossfade=0.5)

    def test_zero_crossfade_rejected_for_multiple_segments(self):
        with self.assertRaises(ValueError):
            build(assemble.parse_segments("0:3,1:3"), crossfade=0)

    def test_empty_segments_rejected(self):
        with self.assertRaises(ValueError):
            build([])


if __name__ == "__main__":
    unittest.main()
