"""Tests for pvpipe.ff: output parsers plus probing a real generated clip."""

import os
import shutil
import tempfile
import unittest

from pvpipe import ff

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe")) or bool(
    os.environ.get("PVPIPE_FFMPEG")
)

FILTERS_SAMPLE = """Filters:
  T.. = Timeline support
  .S. = Slice threading
  ..C = Command support
  A = Audio input/output
  V = Video input/output
  N = Dynamic number and/or type of input/output
  | = Source or sink filter
 ... abench            A->A       Benchmark part of a filtergraph.
 TSC xfade             V->V       Cross fade one video with another video.
 ... loudnorm          A->A       EBU R128 loudness normalization
"""

ENCODERS_SAMPLE = """Encoders:
 V..... = Video
 A..... = Audio
 S..... = Subtitle
 .F.... = Frame-level multithreading
 ..S... = Slice-level multithreading
 ...X.. = Codec is experimental
 ....B. = Supports draw_horiz_band
 .....D = Supports direct rendering method 1
 ------
 V....D libx264              libx264 H.264 / AVC / MPEG-4 AVC (codec h264)
 V....D h264_mediacodec      h264_mediacodec (codec h264)
 A....D aac                  AAC (Advanced Audio Coding)
"""


LEAN_NDK_FILTERS = """Filters:
  T.. = Timeline support
  .S. = Slice threading
  A = Audio input/output
  V = Video input/output
  | = Source or sink filter
  ------
 TS aap               AA->A      (null)
 .. loudnorm          A->A       (null)
 .S xfade             VV->V      (null)
"""


class ParserTests(unittest.TestCase):
    def test_filter_names(self):
        names = ff._parse_filter_names(FILTERS_SAMPLE)
        self.assertEqual(names, frozenset({"abench", "xfade", "loudnorm"}))

    def test_two_char_filter_flags(self):
        # Android NDK builds print a 2-char flag column instead of 3
        names = ff._parse_filter_names(LEAN_NDK_FILTERS)
        self.assertEqual(names, frozenset({"aap", "loudnorm", "xfade"}))

    def test_encoder_names_skip_legend(self):
        names = ff._parse_encoder_names(ENCODERS_SAMPLE)
        self.assertEqual(names, frozenset({"libx264", "h264_mediacodec", "aac"}))
        self.assertNotIn("=", names)

    def test_rate_parsing(self):
        self.assertAlmostEqual(ff._parse_rate("30000/1001"), 29.97, places=2)
        self.assertEqual(ff._parse_rate("30/1"), 30.0)
        self.assertIsNone(ff._parse_rate("0/0"))
        self.assertIsNone(ff._parse_rate("bad"))
        self.assertIsNone(ff._parse_rate(None))


class ProbeObjectTests(unittest.TestCase):
    def test_display_size_applies_rotation(self):
        self.assertEqual(ff.Probe("x", width=1920, height=1080).display_size, (1920, 1080))
        self.assertEqual(
            ff.Probe("x", width=1920, height=1080, rotation=90).display_size, (1080, 1920)
        )
        self.assertEqual(
            ff.Probe("x", width=1920, height=1080, rotation=-90).display_size, (1080, 1920)
        )

    def test_has_video_and_audio(self):
        empty = ff.Probe("x")
        self.assertFalse(empty.has_video)
        self.assertFalse(empty.has_audio)
        full = ff.Probe("x", vcodec="h264", acodec="aac")
        self.assertTrue(full.has_video)
        self.assertTrue(full.has_audio)

    def test_as_dict_is_json_ready(self):
        import json

        payload = ff.Probe("x", vcodec="h264").as_dict()
        self.assertEqual(payload["video_codec"], "h264")
        json.dumps(payload)  # must not raise


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg/ffprobe not installed")
class LiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="pvpipe-ff-")
        cls.clip = os.path.join(cls.tmp, "clip.mp4")
        ff.run(
            [
                ff.ffmpeg_bin(),
                "-hide_banner",
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=320x240:rate=30",
                "-t",
                "1",
                "-an",
                *ff.video_encoder_args(),
                cls.clip,
            ]
        )

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_detects_filters(self):
        self.assertIn("null", ff.filters())
        self.assertGreater(len(ff.filters()), 20)
        self.assertFalse(ff.has_filter("definitely_not_a_filter"))
        self.assertTrue(ff.has_filter("scale"))

    def test_detects_encoders(self):
        self.assertIn("aac", ff.encoders())
        args = ff.video_encoder_args()
        self.assertIn("-pix_fmt", args)

    def test_probe_real_clip(self):
        info = ff.probe(self.clip)
        self.assertTrue(info.has_video)
        self.assertFalse(info.has_audio)
        self.assertEqual(info.display_size, (320, 240))
        self.assertAlmostEqual(info.duration, 1.0, delta=0.2)
        self.assertGreater(info.size_bytes, 0)
        self.assertIsNotNone(info.vcodec)

    def test_probe_missing_file(self):
        with self.assertRaises(ff.FFmpegError):
            ff.probe(os.path.join(self.tmp, "definitely-missing.mp4"))

    def test_encoder_candidates_are_usable(self):
        candidates = ff.video_encoder_candidates()
        self.assertTrue(candidates)
        for _name, args in candidates:
            self.assertIn("-pix_fmt", args)

    def test_run_encoded_succeeds(self):
        out = os.path.join(self.tmp, "encoded.mp4")
        chosen = ff.run_encoded(
            lambda video_args: [
                ff.ffmpeg_bin(),
                "-hide_banner",
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=160x120:rate=30",
                "-t",
                "0.5",
                "-an",
                *video_args,
                out,
            ],
            label="test",
        )
        self.assertIn(chosen, [name for name, _ in ff.video_encoder_candidates()])
        self.assertTrue(os.path.isfile(out))

    def test_run_encoded_reports_failure(self):
        with self.assertRaises(ff.FFmpegError) as ctx:
            ff.run_encoded(
                lambda video_args: [
                    ff.ffmpeg_bin(),
                    "-hide_banner",
                    "-v",
                    "error",
                    "-definitely-not-an-option",
                ],
                label="broken",
            )
        self.assertIn("all video encoders failed", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
