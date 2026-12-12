import contextlib
import io
import json
import tempfile
import unittest
import wave
from pathlib import Path

import dj


class DJTests(unittest.TestCase):
    def test_reference_profile_and_original_wav(self):
        with tempfile.TemporaryDirectory() as directory:
            references = Path(directory) / "references.json"
            output = Path(directory) / "loop.wav"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(dj.main(["--references", str(references), "add",
                                          "https://open.spotify.com/track/example",
                                          "--bpm", "120", "--energy", "0.5"]), 0)
                self.assertEqual(dj.main(["--references", str(references), "add",
                                          "https://youtube.com/watch?v=example",
                                          "--bpm", "130", "--energy", "0.9"]), 0)
                self.assertEqual(dj.main(["--references", str(references), "generate",
                                          str(output), "--bars", "1"]), 0)
            self.assertEqual(dj.profile(dj.load_references(references)), (125, 0.7))
            with wave.open(str(output), "rb") as audio:
                self.assertEqual(audio.getnchannels(), 1)
                self.assertEqual(audio.getframerate(), dj.SAMPLE_RATE)
                self.assertEqual(audio.getnframes(), round(4 * 60 / 125 * dj.SAMPLE_RATE))
                self.assertNotEqual(audio.readframes(1000), bytes(2000))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(dj.main(["--references", str(references), "generate", str(output)]), 1)
            self.assertEqual(len(json.loads(references.read_text())), 2)

    def test_reject_invalid_reference_and_bars(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stderr(io.StringIO()):
            references = Path(directory) / "references.json"
            self.assertEqual(dj.main(["--references", str(references), "add", "file:///track",
                                      "--bpm", "120", "--energy", "0.5"]), 1)
            self.assertEqual(dj.main(["--references", str(references), "add", "https://example.com",
                                      "--bpm", "nan", "--energy", "0.5"]), 1)
            self.assertFalse(references.exists())
            self.assertEqual(dj.main(["--references", str(references), "generate",
                                      str(Path(directory) / "out.wav"), "--bars", "0"]), 1)

    def test_deterministic_generation(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first.wav"
            second = Path(directory) / "second.wav"
            dj.render(first, 126, 0.7, 1, 42)
            dj.render(second, 126, 0.7, 1, 42)
            self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_recommendations_order_and_empty_profile(self):
        references = [
            {"url": "https://example.com/a", "bpm": 128, "energy": 0.1},
            {"url": "https://example.com/b", "bpm": 127, "energy": 0.9},
            {"url": "https://example.com/c", "bpm": 127, "energy": 0.6},
        ]
        self.assertEqual([ref["url"] for ref in dj.recommend(references, 126, 0.5)],
                         ["https://example.com/c", "https://example.com/b", "https://example.com/a"])
        self.assertEqual(references[0]["url"], "https://example.com/a")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "references.json"
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(dj.main(["--references", str(path), "recommend",
                                          "--bpm", "126", "--energy", "0.5"]), 0)
            self.assertIn("No references saved", output.getvalue())
            path.write_text(json.dumps(references))
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(dj.main(["--references", str(path), "recommend",
                                          "--bpm", "126", "--energy", "0.5"]), 0)
            self.assertEqual([line.split()[0] for line in output.getvalue().splitlines()],
                             ["https://example.com/c", "https://example.com/b", "https://example.com/a"])
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(dj.main(["--references", str(path), "recommend",
                                          "--bpm", "nan", "--energy", "0.5"]), 1)

    def test_reject_control_characters_in_urls(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stderr(io.StringIO()):
            path = Path(directory) / "references.json"
            self.assertEqual(dj.main(["--references", str(path), "add",
                                      "https://example.com/\x1b[2J", "--bpm", "126",
                                      "--energy", "0.5"]), 1)
            path.write_text(json.dumps([{"url": "https://example.com/\x1b[2J",
                                         "bpm": 126, "energy": 0.5}]))
            self.assertEqual(dj.main(["--references", str(path), "recommend",
                                      "--bpm", "126", "--energy", "0.5"]), 1)


if __name__ == "__main__":
    unittest.main()
