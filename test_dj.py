import contextlib
import io
import json
import math
import struct
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

import dj
import rights


class DJTests(unittest.TestCase):
    def record_audio(self, path):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rights.main(["record", str(path), "--source", "own",
                                         "--license", "original", "--creator", "Test",
                                         "--evidence", "Created for test",
                                         "--use", "analysis", "--use", "remix",
                                         "--rights-confirmed"]), 0)

    def make_audio(self, path, seconds=10, rate=8000):
        with wave.open(str(path), "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(rate)
            samples = [round(16000 * math.exp(-(i % (rate // 2)) / 250)
                             * math.sin(2 * math.pi * 100 * i / rate))
                       for i in range(rate * seconds)]
            audio.writeframes(struct.pack("<" + "h" * len(samples), *samples))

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

    def test_learn_and_remix(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.wav"
            output = Path(directory) / "remix.wav"
            references = Path(directory) / "references.json"
            self.make_audio(source)
            self.record_audio(source)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(dj.main(["--references", str(references), "learn",
                                          str(source), "--rights-confirmed"]), 0)
                self.assertEqual(dj.main(["--references", str(references), "list"]), 0)
                self.assertEqual(dj.main(["--references", str(references), "recommend",
                                          "--bpm", "120", "--energy", "0.5"]), 0)
                self.assertEqual(dj.main(["--references", str(references), "remix",
                                          str(source), str(output), "--bpm", "120",
                                          "--rights-confirmed"]), 0)
            ref = dj.load_references(references)[0]
            self.assertAlmostEqual(ref["bpm"], 120, delta=2)
            self.assertGreater(ref["energy"], 0)
            with wave.open(str(source), "rb") as original, wave.open(str(output), "rb") as remixed:
                self.assertEqual(original.getparams(), remixed.getparams())
                self.assertNotEqual(original.readframes(8000), remixed.readframes(8000))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(dj.main(["--references", str(references), "remix",
                                          str(source), str(source), "--bpm", "120",
                                          "--rights-confirmed"]), 1)
                self.assertEqual(dj.main(["--references", str(references), "remix",
                                          str(source), str(output), "--bpm", "120",
                                          "--rights-confirmed"]), 1)
                with self.assertRaises(SystemExit):
                    dj.main(["--references", str(references), "learn", str(source)])

    def test_audio_rejects_silence_short_and_invalid_offset(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audio.wav"
            output = Path(directory) / "out.wav"
            self.make_audio(path, seconds=1)
            with self.assertRaises(ValueError):
                dj.analyze_audio(path)
            self.make_audio(path, seconds=10)
            with self.assertRaises(ValueError):
                dj.remix_audio(path, output, 120, float("nan"), 0)
            with wave.open(str(path), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(bytes(8000 * 10 * 2))
            with self.assertRaises(ValueError):
                dj.analyze_audio(path)

    def test_mixxx_launch_uses_absolute_paths_and_no_shell(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "track;not-a-command.wav"
            self.make_audio(path, seconds=1)
            references = Path(directory) / "references.json"
            with mock.patch("dj.shutil.which", return_value="/usr/bin/mixxx"), \
                    mock.patch("dj.subprocess.Popen") as launch, \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(dj.main(["--references", str(references), "mixxx",
                                          str(path), "--rights-confirmed"]), 0)
            launch.assert_called_once_with(["/usr/bin/mixxx", str(path.resolve())],
                                           stdin=dj.subprocess.DEVNULL, close_fds=True)
            with mock.patch("dj.shutil.which", return_value=None), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(dj.main(["--references", str(references), "mixxx",
                                          str(path), "--rights-confirmed"]), 1)

    def test_crossfade_duration_and_rejections(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first.wav"
            second = Path(directory) / "second.wav"
            output = Path(directory) / "mix.wav"
            refs = Path(directory) / "refs.json"
            self.make_audio(first, seconds=2)
            self.make_audio(second, seconds=3)
            self.record_audio(first)
            self.record_audio(second)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(dj.main(["--references", str(refs), "crossfade", str(first),
                                          str(second), str(output), "--seconds", "1",
                                          "--rights-confirmed"]), 0)
            with wave.open(str(output), "rb") as audio:
                self.assertEqual(audio.getnframes(), 4 * 8000)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(dj.main(["--references", str(refs), "crossfade", str(first),
                                          str(second), str(first), "--rights-confirmed"]), 1)
                self.assertEqual(dj.main(["--references", str(refs), "crossfade", str(first),
                                          str(second), str(output), "--seconds", "1",
                                          "--rights-confirmed"]), 1)
                self.assertEqual(dj.main(["--references", str(refs), "crossfade", str(first),
                                          str(second), str(Path(directory) / "bad.wav"),
                                          "--seconds", "4", "--rights-confirmed"]), 1)


if __name__ == "__main__":
    unittest.main()
