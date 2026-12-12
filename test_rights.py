import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import dj
import rights


class RightsTests(unittest.TestCase):
    def record(self, path, *extra):
        return rights.main(["record", str(path), "--creator", "Creator",
                            "--evidence", "Reviewed evidence", "--use", "remix",
                            "--rights-confirmed", *extra])

    def test_records_sources_and_detects_changes(self):
        with tempfile.TemporaryDirectory() as directory, \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            path = Path(directory) / "sample.wav"
            path.write_bytes(b"sample")
            self.assertEqual(self.record(path, "--source", "freesound", "--license", "CC0-1.0",
                                         "--url", "https://freesound.org/people/a/sounds/123/"), 0)
            self.assertEqual(rights.main(["check", str(path), "--use", "remix"]), 0)
            self.assertEqual(rights.main(["check", str(path), "--use", "training"]), 1)
            self.assertEqual(self.record(path, "--source", "own", "--license", "original"), 1)
            path.write_bytes(b"changed")
            self.assertEqual(rights.main(["check", str(path), "--use", "remix"]), 1)

    def test_source_policy_rejects_spoofing_and_unsupported_sources(self):
        with tempfile.TemporaryDirectory() as directory, \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            path = Path(directory) / "sample.wav"
            path.write_bytes(b"sample")
            for url in ("https://freesound.org.evil.example/people/a/sounds/123/",
                        "https://freesound.org@evil.example/people/a/sounds/123/",
                        "https://youtube.com/watch?v=123",
                        "https://freesound.org/people/a/sounds/123/?x=1"):
                self.assertEqual(self.record(path, "--source", "freesound",
                                             "--license", "CC0-1.0", "--url", url), 1)
            self.assertFalse(rights.sidecar(path).exists())
            self.assertEqual(self.record(path, "--source", "meta", "--license", "CC-BY-4.0",
                                         "--url", "https://github.com/facebookincubator/Meta-open-sound/tree/main/samples"), 0)

    def test_exact_match_and_missing_record_gate(self):
        with tempfile.TemporaryDirectory() as directory, \
                contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()):
            first = Path(directory) / "first.wav"
            second = Path(directory) / "second.wav"
            first.write_bytes(b"same")
            second.write_bytes(b"same")
            refs = Path(directory) / "refs.json"
            self.assertEqual(dj.main(["--references", str(refs), "learn", str(first),
                                      "--rights-confirmed"]), 1)
            output_path = Path(directory) / "output.wav"
            self.assertEqual(dj.main(["--references", str(refs), "remix", str(first),
                                      str(output_path), "--bpm", "120", "--rights-confirmed"]), 1)
            self.assertEqual(dj.main(["--references", str(refs), "crossfade", str(first),
                                      str(second), str(output_path), "--rights-confirmed"]), 1)
            self.assertFalse(output_path.exists())
            self.assertEqual(self.record(first, "--source", "generated", "--license", "model-terms"), 0)
            self.assertEqual(rights.main(["check", str(first), "--use", "remix",
                                          "--compare", str(second)]), 1)
            self.assertIn("exact file match", output.getvalue())


if __name__ == "__main__":
    unittest.main()
