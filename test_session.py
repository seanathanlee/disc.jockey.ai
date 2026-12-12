import contextlib
import io
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

import session


class SessionTests(unittest.TestCase):
    def test_local_http_protocol(self):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                length = int(self.headers["Content-Length"])
                request = json.loads(self.rfile.read(length))
                if self.path == "/release_task":
                    data = {"task_id": "test-job"}
                else:
                    self.assert_task(request)
                    data = [{"task_id": "test-job", "status": 1,
                             "result": json.dumps([{"file": "/v1/audio?path=file",
                                                     "dit_model": "local"}])}]
                body = json.dumps({"code": 200, "error": None, "data": data}).encode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)

            def assert_task(self, request):
                if request != {"task_id_list": ["test-job"]}:
                    raise ValueError("Wrong task query")

            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"RIFF1234WAVEdata")

        with HTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory() as temp:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(session.main(["--session", temp, "generate", "--port",
                                                   str(server.server_port), "--prompt", "house",
                                                   "--count", "1"]), 0)
                self.assertEqual(session.load_session(Path(temp))["candidates"][0]["id"], "test-job")
            finally:
                server.shutdown()
                thread.join()

    def test_generate_rate_and_rank(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            calls = []

            def fake_api(port, path, payload):
                calls.append((path, payload))
                if path == "/release_task":
                    return {"task_id": "job-%d" % len([c for c in calls if c[0] == path])}
                task = payload["task_id_list"][0]
                return [{"task_id": task, "status": 1,
                         "result": json.dumps([{"file": "/v1/audio?path=tmp", "dit_model": "base"}])}]

            with mock.patch("session.api", side_effect=fake_api), \
                    mock.patch("session.request", return_value=b"RIFF1234WAVEdata"), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(session.main(["--session", temp, "generate", "--prompt",
                                               "house groove", "--count", "2"]), 0)
                self.assertEqual(session.main(["--session", temp, "rate", "job-1",
                                               "--rating", "5", "--groove", "house groove"]), 0)
                self.assertEqual(session.main(["--session", temp, "rank"]), 0)
            candidates = session.load_session(directory)["candidates"]
            self.assertEqual([c["seed"] for c in candidates], [42, 43])
            self.assertEqual(candidates[0]["feedback"]["groove"], "house groove")
            self.assertGreater(session.rank_candidates(candidates)[0][0], 0)
            self.assertTrue((directory / "job-2.wav").exists())

    def test_ranking_notes_and_negative_rating(self):
        candidates = [
            {"id": "a", "prompt": "house", "rating": 5, "feedback": {"sound": "bright piano"}},
            {"id": "b", "prompt": "techno", "rating": 1, "feedback": {"sound": "distortion"}},
            {"id": "c", "prompt": "bright piano house"},
            {"id": "d", "prompt": "techno distortion"},
        ]
        ranked = session.rank_candidates(candidates)
        self.assertEqual([entry[1]["id"] for entry in ranked], ["c", "d"])
        self.assertLess(ranked[1][0], 0)

    def test_reject_remote_audio_and_missing_candidate(self):
        with tempfile.TemporaryDirectory() as temp:
            data = [{"task_id": "job-1", "status": 1,
                     "result": json.dumps([{"file": "http://example.com/v1/audio?path=x"}])}]
            with mock.patch("session.api", side_effect=[{"task_id": "job-1"}, data]), \
                    mock.patch("session.request") as request, contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(session.main(["--session", temp, "generate", "--prompt", "house",
                                               "--count", "1"]), 1)
                request.assert_not_called()
                self.assertEqual(session.main(["--session", temp, "rate", "missing",
                                               "--rating", "5"]), 1)
            self.assertFalse((Path(temp) / session.MANIFEST).exists())

    def test_failure_and_input_validation(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stderr(io.StringIO()):
            with mock.patch("session.api", side_effect=[{"task_id": "job"},
                            [{"task_id": "job", "status": 2}]]):
                self.assertEqual(session.main(["--session", temp, "generate",
                                               "--prompt", "house", "--count", "1"]), 1)
            self.assertEqual(session.main(["--session", temp, "generate",
                                           "--prompt", "house", "--count", "0"]), 1)
            self.assertEqual(session.main(["--session", temp, "generate",
                                           "--prompt", "house\nescape"]), 1)


if __name__ == "__main__":
    unittest.main()
