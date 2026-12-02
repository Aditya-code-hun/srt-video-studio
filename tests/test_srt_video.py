import tempfile
import unittest
from pathlib import Path

from srt_parser import parse_srt
from video_generator import duration
from srt_parser import Cue


class SRTParserTests(unittest.TestCase):
    def parse_text(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.srt"
            path.write_text(text, encoding="utf-8")
            return parse_srt(path)

    def test_valid_comma_timestamps(self):
        cues = self.parse_text(
            "1\n00:00:01,000 --> 00:00:02,500\nHello\n\n"
            "2\n00:00:02,500 --> 00:00:04,000\nWorld\n"
        )
        self.assertEqual(cues, [Cue(1000, 2500), Cue(2500, 4000)])

    def test_valid_dot_timestamps_and_utf8_bom(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.srt"
            path.write_text("\ufeff1\n00:00:00.000 --> 00:00:01.000\nHi\n", encoding="utf-8")
            self.assertEqual(parse_srt(path), [Cue(0, 1000)])

    def test_rejects_end_before_start(self):
        with self.assertRaisesRegex(ValueError, "end time"):
            self.parse_text("1\n00:00:02,000 --> 00:00:01,000\nBad\n")

    def test_rejects_non_increasing_cue_starts(self):
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            self.parse_text(
                "1\n00:00:02,000 --> 00:00:03,000\nA\n\n"
                "2\n00:00:01,000 --> 00:00:04,000\nB\n"
            )

    def test_rejects_file_without_timestamps(self):
        with self.assertRaisesRegex(ValueError, "No valid timestamp"):
            self.parse_text("This is not an SRT file.")


class VideoDurationTests(unittest.TestCase):
    def test_duration_uses_next_cue_start(self):
        cues = [Cue(0, 900), Cue(2000, 2500)]
        self.assertEqual(duration(cues, 0), 2.0)

    def test_last_cue_uses_its_end_time(self):
        cues = [Cue(0, 1750)]
        self.assertEqual(duration(cues, 0), 1.75)

    def test_last_cue_has_minimum_one_second(self):
        cues = [Cue(1000, 1100)]
        self.assertEqual(duration(cues, 0), 1.0)


if __name__ == "__main__":
    unittest.main()
