"""Tests for pvpipe.hdr (pure helpers; zscale detection is mocked)."""

import unittest
from unittest import mock

from pvpipe import ff, hdr


def make_probe(**kwargs):
    return ff.Probe(path="x.mp4", **kwargs)


class HdrDetectionTests(unittest.TestCase):
    def test_hlg_is_hdr(self):
        self.assertTrue(make_probe(color_transfer="arib-std-b67").is_hdr)

    def test_pq_is_hdr(self):
        self.assertTrue(make_probe(color_transfer="smpte2084").is_hdr)

    def test_bt2020_primaries_are_hdr(self):
        self.assertTrue(make_probe(color_primaries="bt2020").is_hdr)

    def test_sdr_is_not_hdr(self):
        probe = make_probe(color_transfer="bt709", color_primaries="bt709")
        self.assertFalse(probe.is_hdr)
        self.assertFalse(hdr.is_hdr(probe))


class FilterChainTests(unittest.TestCase):
    def test_chain_contains_tone_mapping_pieces(self):
        chain = hdr.tonemap_chain()
        for piece in ("zscale=t=linear", "npl=100", "tonemap=hable", "bt709", "yuv420p"):
            self.assertIn(piece, chain)

    def test_peak_is_configurable(self):
        self.assertIn("npl=203", hdr.tonemap_chain(peak=203.0))


class RequireZscaleTests(unittest.TestCase):
    def test_raises_when_zscale_missing(self):
        with mock.patch("pvpipe.hdr.ff.has_filter", return_value=False):
            with self.assertRaises(hdr.MissingFilterError):
                hdr.require_zscale()

    def test_passes_when_zscale_present(self):
        with mock.patch("pvpipe.hdr.ff.has_filter", return_value=True):
            hdr.require_zscale()  # must not raise

    def test_error_message_mentions_libzimg(self):
        with mock.patch("pvpipe.hdr.ff.has_filter", return_value=False):
            try:
                hdr.require_zscale()
            except hdr.MissingFilterError as exc:
                self.assertIn("libzimg", str(exc))


if __name__ == "__main__":
    unittest.main()
