"""Tests for pvpipe.ass (pure Python, no ffmpeg required)."""

import unittest

from pvpipe import ass


class AssTimeTests(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(ass.ass_time(0), "0:00:00.00")

    def test_simple_seconds(self):
        self.assertEqual(ass.ass_time(1.5), "0:00:01.50")
        self.assertEqual(ass.ass_time(61.23), "0:01:01.23")

    def test_hours(self):
        self.assertEqual(ass.ass_time(3661.234), "1:01:01.23")

    def test_rounds_centiseconds(self):
        self.assertEqual(ass.ass_time(0.005), "0:00:00.01")

    def test_rejects_negative(self):
        with self.assertRaises(ValueError):
            ass.ass_time(-0.1)

    def test_rejects_none(self):
        with self.assertRaises(ValueError):
            ass.ass_time(None)


class EscapeTests(unittest.TestCase):
    def test_newlines(self):
        self.assertEqual(ass.escape_text("a\nb"), "a\\Nb")

    def test_braces(self):
        self.assertEqual(ass.escape_text("{x}"), "\\{x\\}")

    def test_backslash(self):
        self.assertEqual(ass.escape_text("a\\b"), "a\\\\b")


class SubtitleTests(unittest.TestCase):
    def test_rejects_reversed_range(self):
        with self.assertRaises(ValueError):
            ass.Subtitle(2.0, 1.0, "x")

    def test_rejects_zero_length(self):
        with self.assertRaises(ValueError):
            ass.Subtitle(1.0, 1.0, "x")

    def test_rejects_negative_start(self):
        with self.assertRaises(ValueError):
            ass.Subtitle(-1.0, 1.0, "x")


class BuildAssTests(unittest.TestCase):
    def test_document_structure(self):
        document = ass.build_ass(
            [ass.Subtitle(0.0, 2.0, "Hello"), ass.Subtitle(2.5, 4.0, "World")],
            width=1080,
            height=1920,
        )
        self.assertIn("[Script Info]", document)
        self.assertIn("PlayResX: 1080", document)
        self.assertIn("PlayResY: 1920", document)
        self.assertIn("[V4+ Styles]", document)
        self.assertIn("Style: Default,Noto Sans CJK SC,64,", document)
        self.assertIn(
            "Dialogue: 0,0:00:00.00,0:00:02.00,Default,,0,0,0,,Hello", document
        )
        self.assertIn(
            "Dialogue: 0,0:00:02.50,0:00:04.00,Default,,0,0,0,,World", document
        )

    def test_escapes_text(self):
        document = ass.build_ass([ass.Subtitle(0.0, 1.0, "a\n{b}")])
        self.assertIn("a\\N\\{b\\}", document)

    def test_rejects_invalid_resolution(self):
        with self.assertRaises(ValueError):
            ass.build_ass([], width=0, height=1920)

    def test_custom_style(self):
        document = ass.build_ass([], font="DejaVu Sans", font_size=40, outline=5)
        self.assertIn("Style: Default,DejaVu Sans,40,", document)
        self.assertIn(",0,0,1,5,0,2,60,60,240,1", document)


if __name__ == "__main__":
    unittest.main()
