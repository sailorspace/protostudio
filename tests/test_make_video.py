import argparse
import unittest
from pathlib import Path

from make_audio import clean
from make_video import output_path, parse_resolution, render_frame


class MakeVideoTests(unittest.TestCase):
    def test_output_path_name_is_next_to_script(self):
        src = Path("/tmp/episode.txt")
        self.assertEqual(output_path(src, "episode36"), Path("/tmp/episode36.mp4"))

    def test_output_path_preserves_absolute_path(self):
        src = Path("/tmp/episode.txt")
        self.assertEqual(output_path(src, "/tmp/results/video.mp4"), Path("/tmp/results/video.mp4"))

    def test_parse_resolution(self):
        self.assertEqual(parse_resolution("1280x720"), (1280, 720))

    def test_parse_resolution_rejects_odd_dimensions(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            parse_resolution("1281x720")

    def test_clean_strips_markdown_and_expands_pauses(self):
        cleaned = clean("**Hello**\n[pause]\n[pause 2s]")
        self.assertNotIn("**", cleaned)
        self.assertIn("\n...\n", cleaned)

    def test_render_frame(self):
        frame = render_frame("Hello world", "Episode 1", 1280, 720, None)
        self.assertEqual(frame.size, (1280, 720))


if __name__ == "__main__":
    unittest.main()
