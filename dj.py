#!/usr/bin/env python3
"""Generate original DJ-style loops from manually described references."""

import argparse
import json
import math
import random
import struct
import sys
import wave
from pathlib import Path
from urllib.parse import urlparse


SAMPLE_RATE = 22050
DEFAULT_REFERENCES = "dj_references.json"


def load_references(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as file:
        references = json.load(file)
    if not isinstance(references, list):
        raise ValueError("Reference file must contain a JSON list.")
    for reference in references:
        if not isinstance(reference, dict):
            raise ValueError("Each reference must be an object.")
        validate_reference(reference.get("url"), reference.get("bpm"), reference.get("energy"))
    return references


def validate_reference(url, bpm, energy):
    if not isinstance(url, str):
        raise ValueError("Reference URL must be an http or https URL.")
    if any(ord(char) < 32 or ord(char) == 127 for char in url):
        raise ValueError("Reference URL must not contain control characters.")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Reference URL must be an http or https URL.")
    validate_sound(bpm, energy)


def validate_sound(bpm, energy):
    if isinstance(bpm, bool) or not isinstance(bpm, (int, float)) or not math.isfinite(bpm) or not 60 <= bpm <= 200:
        raise ValueError("BPM must be between 60 and 200.")
    if isinstance(energy, bool) or not isinstance(energy, (int, float)) or not math.isfinite(energy) or not 0 <= energy <= 1:
        raise ValueError("Energy must be between 0 and 1.")


def recommend(references, bpm, energy):
    """Rank manually described references by tempo, then energy distance."""
    validate_sound(bpm, energy)
    return sorted(references, key=lambda ref: (abs(ref["bpm"] - bpm),
                                                abs(ref["energy"] - energy)))


def profile(references):
    if not references:
        return 126, 0.7
    return (
        round(sum(ref["bpm"] for ref in references) / len(references)),
        sum(ref["energy"] for ref in references) / len(references),
    )


def render(output, bpm, energy, bars, seed):
    """Render a four-on-the-floor loop using only synthesized sounds."""
    rng = random.Random(seed)
    beat_length = 60.0 / bpm
    samples = round(bars * 4 * beat_length * SAMPLE_RATE)
    # A small minor-key bass progression, with changes aligned to four-bar phrases.
    roots = (55.0, 65.41, 49.0, 61.74)
    previous_step = -1
    noise = 0.0
    with wave.open(str(output), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for i in range(samples):
            time = i / SAMPLE_RATE
            beat = time / beat_length
            beat_index = int(beat)
            beat_time = (beat - beat_index) * beat_length
            step = int(beat * 2)
            if step != previous_step:
                noise = rng.uniform(-1, 1)
                previous_step = step
            # Sweep a sine oscillator down for the kick.
            kick = math.sin(2 * math.pi * (48 * beat_time + 9 * (1 - math.exp(-beat_time * 30)))) * math.exp(-beat_time * 15)
            hat_time = (beat * 2 - step) * beat_length / 2
            hat = rng.uniform(-1, 1) * math.exp(-hat_time * 90)
            snare = rng.uniform(-1, 1) * math.exp(-beat_time * 22) if beat_index % 4 in (1, 3) else 0
            root = roots[(beat_index // 16) % len(roots)]
            bass = math.sin(2 * math.pi * root * time) * math.exp(-beat_time * 4)
            accent = noise * math.exp(-hat_time * 25)
            value = (0.50 * kick + 0.16 * bass + energy * (0.13 * hat + 0.13 * snare + 0.025 * accent))
            sample = max(-1.0, min(1.0, value))
            frames.extend(struct.pack("<h", round(sample * 32767)))
            if len(frames) >= 65536:
                file.writeframesraw(frames)
                frames.clear()
        file.writeframesraw(frames)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--references", type=Path, default=Path(DEFAULT_REFERENCES), help="reference profile JSON file")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="save a link and your description of its sound")
    add.add_argument("url")
    add.add_argument("--bpm", type=float, required=True)
    add.add_argument("--energy", type=float, required=True, help="energy from 0 to 1")
    commands.add_parser("list", help="show saved references and their combined profile")
    match = commands.add_parser("recommend", help="rank saved references near a tempo and energy")
    match.add_argument("--bpm", type=float, required=True)
    match.add_argument("--energy", type=float, required=True, help="energy from 0 to 1")
    generate = commands.add_parser("generate", help="synthesize an original WAV loop")
    generate.add_argument("output", type=Path)
    generate.add_argument("--bars", type=int, default=8, help="number of four-beat bars (1-64)")
    generate.add_argument("--seed", type=int, default=0)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        references = load_references(args.references)
        if args.command == "add":
            validate_reference(args.url, args.bpm, args.energy)
            references.append({"url": args.url, "bpm": args.bpm, "energy": args.energy})
            with args.references.open("w", encoding="utf-8") as file:
                json.dump(references, file, indent=2, allow_nan=False)
                file.write("\n")
            print(f"Saved reference to {args.references}")
        elif args.command == "list":
            for ref in references:
                print(f'{ref["url"]}  BPM: {ref["bpm"]:g}  energy: {ref["energy"]:g}')
            bpm, energy = profile(references)
            print(f"Profile: {bpm} BPM, energy {energy:.2f} ({len(references)} references)")
        elif args.command == "recommend":
            matches = recommend(references, args.bpm, args.energy)
            if not matches:
                print("No references saved.")
            for ref in matches:
                print(f'{ref["url"]}  BPM: {ref["bpm"]:g}  energy: {ref["energy"]:g}')
        else:
            if not 1 <= args.bars <= 64:
                raise ValueError("Bars must be between 1 and 64.")
            if args.output.exists():
                raise ValueError("Output already exists; choose a different file.")
            if args.output.resolve() == args.references.resolve():
                raise ValueError("Output cannot be the reference file.")
            bpm, energy = profile(references)
            render(args.output, bpm, energy, args.bars, args.seed)
            print(f"Generated {args.output}: {args.bars} bars at {bpm} BPM, energy {energy:.2f}")
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
