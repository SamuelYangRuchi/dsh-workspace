"""CLI-level tests: run the real commands, including an end-to-end demo."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe")) or bool(
    os.environ.get("PVPIPE_FFMPEG")
)
ROOT = Path(__file__).resolve().parents[1]

DEMO_FILES = (
    "source.mp4",
    "assembled.mp4",
    "final.mp4",
    "cover.jpg",
    "contact-sheet.jpg",
    "report.json",
)


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "pvpipe", *args],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


class ParserTests(unittest.TestCase):
    def test_help_lists_commands(self):
        proc = run_cli("--help")
        self.assertEqual(proc.returncode, 0)
        for command in ("probe", "assemble", "loudnorm", "tonemap", "demo"):
            self.assertIn(command, proc.stdout)

    def test_version(self):
        proc = run_cli("--version")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("pvpipe", proc.stdout)

    def test_unknown_command_fails(self):
        proc = run_cli("definitely-not-a-command")
        self.assertNotEqual(proc.returncode, 0)


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg/ffprobe not installed")
class LiveCliTests(unittest.TestCase):
    def test_caps(self):
        proc = run_cli("caps")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("filters", proc.stdout)
        self.assertIn("encoders", proc.stdout)

    def test_probe_missing_file_exits_nonzero(self):
        proc = run_cli("probe", "/nonexistent/pvpipe-input.mp4")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("error", proc.stderr)

    def test_demo_end_to_end(self):
        outdir = tempfile.mkdtemp(prefix="pvpipe-demo-")
        try:
            proc = run_cli(
                "demo",
                "--outdir",
                outdir,
                "--size",
                "320x568",
                "--duration",
                "1.5",
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            for name in DEMO_FILES:
                self.assertTrue(
                    (Path(outdir) / name).is_file(), "missing artefact: %s" % name
                )
            report = json.loads(
                (Path(outdir) / "report.json").read_text(encoding="utf-8")
            )
            self.assertTrue(report["generator"].startswith("pvpipe"))
            self.assertGreater(report["final"]["duration"], 2.0)
            self.assertEqual(report["settings"]["size"], [320, 568])

            probe = run_cli("probe", str(Path(outdir) / "final.mp4"), "--json")
            self.assertEqual(probe.returncode, 0, probe.stderr)
            payload = json.loads(probe.stdout)
            self.assertTrue(payload["duration"] > 2.0)
            self.assertEqual(payload["display_size"], [320, 568])
        finally:
            shutil.rmtree(outdir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
