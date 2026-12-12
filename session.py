#!/usr/bin/env python3
"""Generate ACE-Step candidates and rank them using local listening feedback."""

import argparse
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


MANIFEST = "session.json"
MAX_JSON = 1024 * 1024
MAX_AUDIO = 128 * 1024 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def opener(port):
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535.")
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def request(port, path, payload=None, limit=MAX_JSON):
    if not path.startswith("/") or path.startswith("//"):
        raise ValueError("Invalid local API path.")
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=data,
                                 headers={"Content-Type": "application/json"} if data else {})
    with opener(port).open(req, timeout=30) as response:
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError("ACE-Step response exceeds size limit.")
    return content


def api(port, path, payload):
    response = json.loads(request(port, path, payload))
    if not isinstance(response, dict) or response.get("error") or response.get("code") != 200:
        raise ValueError("ACE-Step reported an API error.")
    return response.get("data")


def load_session(directory):
    path = directory / MANIFEST
    if not path.exists():
        return {"candidates": []}
    with path.open(encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, dict) or not isinstance(data.get("candidates"), list):
        raise ValueError("Invalid session file.")
    return data


def save_session(directory, data):
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=str(directory),
                                     prefix=".session-", delete=False) as file:
        name = file.name
        try:
            json.dump(data, file, indent=2, allow_nan=False)
            file.write("\n")
        except BaseException:
            os.unlink(name)
            raise
    try:
        os.replace(name, directory / MANIFEST)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def tokens(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def rank_candidates(candidates):
    rated = [c for c in candidates if "rating" in c]
    def score(candidate):
        words = tokens(candidate["prompt"])
        weighted = []
        for other in rated:
            if other["id"] == candidate["id"]:
                continue
            notes = " ".join(other.get("feedback", {}).values())
            features = tokens(other["prompt"] + " " + notes)
            similarity = len(words & features) / max(1, len(words | features))
            weighted.append((similarity, other["rating"] - 3))
        weight = sum(similarity for similarity, _ in weighted)
        return sum(similarity * rating for similarity, rating in weighted) / weight if weight else 0
    return sorted(((score(c), c) for c in candidates if "rating" not in c),
                  key=lambda item: (-item[0], item[1]["id"]))


def generate(directory, port, prompt, count, duration, seed, timeout):
    if not prompt.strip() or len(prompt) > 2000 or any(ord(c) < 32 for c in prompt):
        raise ValueError("Prompt must be nonempty, at most 2000 characters, and contain no control characters.")
    if not 1 <= count <= 8 or not 10 <= duration <= 600 or not 1 <= timeout <= 7200:
        raise ValueError("Count must be 1–8, duration 10–600, and timeout 1–7200.")
    session = load_session(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for index in range(count):
        current_seed = seed + index
        data = api(port, "/release_task", {"prompt": prompt, "lyrics": "[Instrumental]",
                                           "audio_format": "wav", "audio_duration": duration,
                                           "batch_size": 1, "seed": current_seed,
                                           "use_random_seed": False})
        if not isinstance(data, dict) or not isinstance(data.get("task_id"), str):
            raise ValueError("ACE-Step did not return a task ID.")
        task_id = data["task_id"]
        deadline = time.monotonic() + timeout
        while True:
            results = api(port, "/query_result", {"task_id_list": [task_id]})
            if not isinstance(results, list) or not results or not isinstance(results[0], dict):
                raise ValueError("Invalid task response from ACE-Step.")
            task = results[0]
            if task.get("task_id") != task_id:
                raise ValueError("ACE-Step returned a different task ID.")
            status = task.get("status")
            if status == 2:
                raise ValueError("ACE-Step generation failed for task " + task_id)
            if status == 1:
                break
            if status != 0:
                raise ValueError("Unexpected ACE-Step task status.")
            if time.monotonic() >= deadline:
                raise ValueError("ACE-Step task timed out: " + task_id)
            time.sleep(2)
        result = json.loads(task["result"])
        if not isinstance(result, list) or len(result) != 1 or not isinstance(result[0], dict):
            raise ValueError("Unexpected ACE-Step result.")
        url = result[0].get("file")
        parsed = urllib.parse.urlsplit(url) if isinstance(url, str) else None
        if (not parsed or parsed.scheme or parsed.netloc or parsed.path != "/v1/audio"
                or not parsed.query or parsed.fragment):
            raise ValueError("Unexpected ACE-Step audio URL.")
        audio = request(port, url, limit=MAX_AUDIO)
        if len(audio) < 12 or audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
            raise ValueError("ACE-Step returned invalid WAV data.")
        candidate_id = task_id
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", candidate_id):
            raise ValueError("Invalid ACE-Step task ID.")
        filename = candidate_id + ".wav"
        with (directory / filename).open("xb") as file:
            file.write(audio)
        candidate = {"id": candidate_id, "file": filename, "prompt": prompt,
                     "seed": current_seed, "duration": duration,
                     "model": result[0].get("dit_model", "unknown")}
        session["candidates"].append(candidate)
        save_session(directory, session)
        print("Saved %s (seed %s)" % (directory / filename, current_seed))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, default=Path("dj_session"))
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("generate", help="generate candidates using local ACE-Step")
    create.add_argument("--prompt", required=True)
    create.add_argument("--count", type=int, default=3)
    create.add_argument("--duration", type=int, default=30)
    create.add_argument("--seed", type=int, default=42)
    create.add_argument("--port", type=int, default=8001)
    create.add_argument("--timeout", type=int, default=1800)
    rate = commands.add_parser("rate", help="record listening feedback")
    rate.add_argument("id")
    rate.add_argument("--rating", type=int, required=True, choices=range(1, 6))
    for field in ("groove", "energy", "transitions", "sound"):
        rate.add_argument("--" + field, default="")
    commands.add_parser("rank", help="rank unrated candidates using prior ratings")
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            generate(args.session, args.port, args.prompt, args.count, args.duration, args.seed, args.timeout)
        else:
            session = load_session(args.session)
            if args.command == "rate":
                matches = [c for c in session["candidates"] if c.get("id") == args.id]
                if len(matches) != 1:
                    raise ValueError("Candidate ID not found or ambiguous.")
                notes = {name: getattr(args, name) for name in ("groove", "energy", "transitions", "sound")}
                if any(len(note) > 1000 or any(ord(c) < 32 for c in note) for note in notes.values()):
                    raise ValueError("Feedback must be at most 1000 characters per field with no control characters.")
                matches[0].update(rating=args.rating, feedback=notes)
                save_session(args.session, session)
                print("Feedback saved.")
            else:
                results = rank_candidates(session["candidates"])
                if not results:
                    print("No unrated candidates.")
                for score, candidate in results:
                    print("%s  score=%+.2f  %s" % (candidate["id"], score, candidate["file"]))
        return 0
    except (OSError, ValueError, KeyError, TypeError, urllib.error.URLError, json.JSONDecodeError) as error:
        print("Error: %s" % error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
