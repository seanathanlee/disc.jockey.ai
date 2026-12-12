#!/usr/bin/env python3
"""Record user-asserted provenance and flag exact audio matches, not legal clearance."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit


USES = ("analysis", "remix", "training", "distribution")
DISCLAIMER = ("Manual review required: assertions are not verified; exact hashes do not detect "
              "similar melodies, samples, or other infringement.")


def digest(path):
    with path.open("rb") as file:
        hasher = hashlib.sha256()
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def sidecar(path):
    return path.with_name(path.name + ".rights.json")


def validate_record(record):
    if not isinstance(record, dict):
        raise ValueError("Invalid provenance record.")
    source = record.get("source")
    url = record.get("url")
    license_name = record.get("license")
    if not isinstance(url, str) or any(ord(char) < 32 or ord(char) == 127 for char in url):
        raise ValueError("Invalid source URL.")
    if source == "own":
        if url or license_name != "original":
            raise ValueError("Original works require license 'original' and no URL.")
    elif source == "generated":
        if url or license_name != "model-terms":
            raise ValueError("Generated works require license 'model-terms' and no URL.")
    elif source == "derived":
        if url or license_name != "licensed-derivative":
            raise ValueError("Derived works require license 'licensed-derivative' and no URL.")
    elif source in ("meta", "freesound"):
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or parsed.username or parsed.password or parsed.port is not None
                or parsed.query or parsed.fragment):
            raise ValueError("Provide a canonical HTTPS source URL without query or fragment.")
        if source == "meta":
            valid = (parsed.hostname == "github.com" and
                     parsed.path.startswith("/facebookincubator/Meta-open-sound/"))
        else:
            valid = parsed.hostname == "freesound.org" and bool(re.fullmatch(r"/people/[^/]+/sounds/[0-9]+/?", parsed.path))
        if not valid or license_name not in ("CC0-1.0", "CC-BY-4.0"):
            raise ValueError("Source URL or license is not in the supported source policy.")
    else:
        raise ValueError("Source must be own, generated, derived, meta, or freesound.")
    for key in ("creator", "evidence"):
        value = record.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > 2000 or any(ord(c) < 32 for c in value):
            raise ValueError("Creator and rights evidence must be nonempty single-line text.")
    uses = record.get("uses")
    if not isinstance(uses, list) or not uses or any(use not in USES for use in uses):
        raise ValueError("Invalid permitted uses.")
    if not isinstance(record.get("sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", record["sha256"]):
        raise ValueError("Invalid audio digest.")


def check(path, use):
    with sidecar(path).open(encoding="utf-8") as file:
        record = json.load(file)
    validate_record(record)
    if use not in record["uses"]:
        raise ValueError("Provenance record does not assert permission for " + use + ".")
    if digest(path) != record["sha256"]:
        raise ValueError("Audio does not match the recorded SHA-256.")
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    record = commands.add_parser("record", help="record source and user-asserted rights")
    record.add_argument("audio", type=Path)
    record.add_argument("--source", required=True, choices=("own", "generated", "derived", "meta", "freesound"))
    record.add_argument("--url", default="")
    record.add_argument("--license", required=True, choices=("original", "model-terms", "licensed-derivative", "CC0-1.0", "CC-BY-4.0"))
    record.add_argument("--creator", required=True)
    record.add_argument("--evidence", required=True, help="description of rights evidence and review")
    record.add_argument("--use", required=True, action="append", choices=USES)
    record.add_argument("--rights-confirmed", action="store_true", required=True)
    audit = commands.add_parser("check", help="check provenance and compare exact file hashes")
    audit.add_argument("audio", type=Path)
    audit.add_argument("--use", required=True, choices=USES)
    audit.add_argument("--compare", type=Path, action="append", default=[])
    args = parser.parse_args(argv)
    try:
        if args.command == "record":
            data = {"source": args.source, "url": args.url, "license": args.license,
                    "creator": args.creator, "evidence": args.evidence, "uses": args.use,
                    "sha256": digest(args.audio)}
            validate_record(data)
            with sidecar(args.audio).open("x", encoding="utf-8") as file:
                json.dump(data, file, indent=2)
                file.write("\n")
            print("Recorded user assertions in " + str(sidecar(args.audio)))
        else:
            record = check(args.audio, args.use)
            print("Record and hash consistent; source and permissions are user assertions.")
            if record["license"] == "CC-BY-4.0":
                print("Review attribution, license terms, and changes for the intended use.")
            matched = False
            for other in args.compare:
                if digest(other) == record["sha256"]:
                    print("WARNING: exact file match: " + str(other))
                    matched = True
            print(DISCLAIMER)
            if matched:
                return 1
        return 0
    except (OSError, ValueError, TypeError) as error:
        print("Error: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
