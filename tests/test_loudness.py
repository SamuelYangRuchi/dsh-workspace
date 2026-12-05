"""Tests for pvpipe.loudness (parsing only, no ffmpeg required)."""

import unittest

from pvpipe import loudness

SAMPLE = """
[Parsed_loudnorm_0 @ 0x1] 
{
	"input_i" : "-16.02",
	"input_tp" : "-10.88",
	"input_lra" : "0.00",
	"input_thresh" : "-26.02",
	"output_i" : "-24.01",
	"output_tp" : "-18.88",
	"output_lra" : "0.00",
	"output_thresh" : "-34.01",
	"normalization_type" : "dynamic",
	"target_offset" : "0.01"
} 
[out#0/null @ 0x2] video:68KiB audio:2062KiB subtitle:0KiB
"""


class ParseTests(unittest.TestCase):
    def test_parses_sample(self):
        stats = loudness.parse_loudnorm_json(SAMPLE)
        self.assertAlmostEqual(stats.input_i, -16.02)
        self.assertAlmostEqual(stats.input_tp, -10.88)
        self.assertAlmostEqual(stats.input_lra, 0.0)
        self.assertAlmostEqual(stats.input_thresh, -26.02)
        self.assertAlmostEqual(stats.target_offset, 0.01)
        self.assertEqual(stats.normalization_type, "dynamic")

    def test_keeps_raw_payload(self):
        stats = loudness.parse_loudnorm_json(SAMPLE)
        self.assertIn("output_i", stats.raw)

    def test_missing_json_raises(self):
        with self.assertRaises(ValueError):
            loudness.parse_loudnorm_json("no json here")

    def test_missing_field_raises(self):
        with self.assertRaises(ValueError):
            loudness.parse_loudnorm_json('{"input_i": "-1.0"}')


class FilterTests(unittest.TestCase):
    def test_single_pass(self):
        value = loudness.single_pass_filter(-16.0, -1.5, 11.0)
        self.assertEqual(value, "loudnorm=I=-16.0:TP=-1.5:LRA=11.0")

    def test_single_pass_custom_target(self):
        value = loudness.single_pass_filter(-14.0, -2.0, 9.0)
        self.assertIn("I=-14.0", value)
        self.assertIn("TP=-2.0", value)
        self.assertIn("LRA=9.0", value)

    def test_two_pass_uses_measurements(self):
        stats = loudness.parse_loudnorm_json(SAMPLE)
        value = loudness.two_pass_filter(stats)
        self.assertIn("measured_I=-16.02", value)
        self.assertIn("measured_TP=-10.88", value)
        self.assertIn("measured_LRA=0.00", value)
        self.assertIn("measured_thresh=-26.02", value)
        self.assertIn("offset=0.01", value)
        self.assertIn("linear=true", value)

    def test_two_pass_can_disable_linear(self):
        stats = loudness.parse_loudnorm_json(SAMPLE)
        self.assertIn("linear=false", loudness.two_pass_filter(stats, linear=False))


if __name__ == "__main__":
    unittest.main()
