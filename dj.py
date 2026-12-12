#!/usr/bin/env python3
"""Analyze local references and generate or remix DJ-style audio."""

import argparse
import json
import math
import random
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path
from urllib.parse import urlparse

import rights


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
        if "url" in reference:
            validate_reference(reference["url"], reference.get("bpm"), reference.get("energy"))
        elif "path" in reference:
            validate_path_text(reference["path"])
            validate_sound(reference.get("bpm"), reference.get("energy"))
        else:
            raise ValueError("Reference must contain a URL or path.")
    return references


def validate_path_text(path):
    if not isinstance(path, str) or not path or any(ord(char) < 32 or ord(char) == 127 for char in path):
        raise ValueError("Path must not be empty or contain control characters.")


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


def open_audio(path):
    validate_path_text(str(path))
    audio = wave.open(str(path), "rb")
    if (audio.getsampwidth() != 2 or audio.getnchannels() not in (1, 2)
            or audio.getframerate() < 8000 or audio.getframerate() > 96000
            or audio.getnframes() == 0
            or audio.getnframes() > audio.getframerate() * 600):
        audio.close()
        raise ValueError("Audio must be a nonempty 16-bit PCM mono/stereo WAV, 8–96 kHz, at most 10 minutes.")
    return audio


def analyze_audio(path):
    """Estimate tempo from RMS onset autocorrelation and compute normalized RMS."""
    with open_audio(path) as audio:
        rate = audio.getframerate()
        channels = audio.getnchannels()
        hop = max(1, round(rate / 100))
        if audio.getnframes() < rate * 8:
            raise ValueError("Audio must be at least 8 seconds for tempo estimation.")
        envelope = []
        squared_total = 0
        count = 0
        while True:
            data = audio.readframes(hop)
            if not data:
                break
            if len(data) % (2 * channels):
                raise ValueError("Incomplete audio frame.")
            samples = struct.iter_unpack("<h", data)
            values = [sample[0] / 32768 for sample in samples]
            squared = sum(value * value for value in values)
            squared_total += squared
            count += len(values)
            envelope.append(math.sqrt(squared / len(values)))
        energy = min(1.0, math.sqrt(squared_total / count) * 2)
        onsets = [max(0.0, envelope[i] - envelope[i - 1]) for i in range(1, len(envelope))]
        if max(onsets, default=0) < 0.001:
            raise ValueError("No clear rhythmic onsets found; enter BPM manually instead.")
        ticks = rate / hop
        low = math.ceil(ticks * 60 / 200)
        high = math.floor(ticks * 60 / 60)
        scores = []
        for lag in range(low, high + 1):
            scores.append((sum(onsets[i] * onsets[i - lag] for i in range(lag, len(onsets)))
                           / (len(onsets) - lag), lag))
        score, lag = max(scores)
        if score < 1e-8:
            raise ValueError("No clear repeating beat found; enter BPM manually instead.")
        return round(ticks * 60 / lag), round(energy, 4)


def remix_audio(source, output, bpm, offset, seed):
    """Overlay a synthesized rhythm onto a local WAV without fetching audio."""
    validate_sound(bpm, 0)
    if not math.isfinite(offset) or not 0 <= offset <= 60:
        raise ValueError("Offset must be between 0 and 60 seconds.")
    rng = random.Random(seed)
    with open_audio(source) as audio:
        rate, channels = audio.getframerate(), audio.getnchannels()
        beat_length = 60.0 / bpm
        with output.open("xb") as target, wave.open(target, "wb") as result:
            result.setnchannels(channels)
            result.setsampwidth(2)
            result.setframerate(rate)
            frame_index = 0
            while True:
                data = audio.readframes(4096)
                if not data:
                    break
                if len(data) % (channels * 2):
                    raise ValueError("Incomplete audio frame.")
                values = struct.unpack("<" + "h" * (len(data) // 2), data)
                frames = bytearray()
                for pos in range(0, len(values), channels):
                    time = frame_index / rate - offset
                    if time >= 0:
                        beat_time = time % beat_length
                        half_time = time % (beat_length / 2)
                        kick = math.sin(2 * math.pi * (48 * beat_time + 9 * (1 - math.exp(-beat_time * 30)))) * math.exp(-beat_time * 15)
                        hat = rng.uniform(-1, 1) * math.exp(-half_time * 90)
                        rhythm = 0.25 * kick + 0.05 * hat
                    else:
                        rhythm = 0
                    for channel in range(channels):
                        sample = 0.65 * values[pos + channel] / 32768 + rhythm
                        frames.extend(struct.pack("<h", round(max(-1, min(1, sample)) * 32767)))
                    frame_index += 1
                result.writeframesraw(frames)


def crossfade_audio(first, second, output, seconds):
    if not math.isfinite(seconds) or not 0 < seconds <= 30:
        raise ValueError("Crossfade duration must be greater than 0 and at most 30 seconds.")
    with open_audio(first) as a, open_audio(second) as b:
        channels, rate = a.getnchannels(), a.getframerate()
        if (b.getnchannels(), b.getframerate()) != (channels, rate):
            raise ValueError("Tracks must have the same sample rate and channel count.")
        overlap = round(seconds * rate)
        if overlap < 2 or overlap > min(a.getnframes(), b.getnframes()):
            raise ValueError("Crossfade must be at least two frames and no longer than either track.")
        with output.open("xb") as target, wave.open(target, "wb") as result:
            result.setnchannels(channels)
            result.setsampwidth(2)
            result.setframerate(rate)
            remaining = a.getnframes() - overlap
            while remaining:
                data = a.readframes(min(4096, remaining))
                if not data or len(data) % (2 * channels):
                    raise ValueError("Incomplete audio file.")
                result.writeframesraw(data)
                remaining -= len(data) // (2 * channels)
            position = 0
            while position < overlap:
                count = min(4096, overlap - position)
                a_data, b_data = a.readframes(count), b.readframes(count)
                if len(a_data) != count * channels * 2 or len(b_data) != count * channels * 2:
                    raise ValueError("Incomplete audio file.")
                a_samples = struct.unpack("<" + "h" * (count * channels), a_data)
                b_samples = struct.unpack("<" + "h" * (count * channels), b_data)
                mixed = []
                for i in range(count):
                    ratio = (position + i) / (overlap - 1)
                    for ch in range(channels):
                        idx = i * channels + ch
                        mixed.append(round(a_samples[idx] * (1 - ratio) + b_samples[idx] * ratio))
                result.writeframesraw(struct.pack("<" + "h" * len(mixed), *mixed))
                position += count
            while True:
                data = b.readframes(4096)
                if not data:
                    break
                if len(data) % (2 * channels):
                    raise ValueError("Incomplete audio file.")
                result.writeframesraw(data)


def render(output, bpm, energy, bars, seed):
    """Render a four-on-the-floor loop using only synthesized sounds."""
    rng = random.Random(seed)
    beat_length = 60.0 / bpm
    samples = round(bars * 4 * beat_length * SAMPLE_RATE)
    # A small minor-key bass progression, with changes aligned to four-bar phrases.
    roots = (55.0, 65.41, 49.0, 61.74)
    previous_step = -1
    noise = 0.0
    with output.open("xb") as target, wave.open(target, "wb") as file:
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
    learn = commands.add_parser("learn", help="analyze a local WAV and save its estimated profile")
    learn.add_argument("audio", type=Path)
    learn.add_argument("--rights-confirmed", action="store_true", required=True,
                       help="confirm authorization to analyze this audio")
    remix = commands.add_parser("remix", help="overlay synthesized drums on an authorized local WAV")
    remix.add_argument("audio", type=Path)
    remix.add_argument("output", type=Path)
    remix.add_argument("--bpm", type=float, required=True)
    remix.add_argument("--offset", type=float, default=0, help="seconds before the first beat")
    remix.add_argument("--seed", type=int, default=0)
    remix.add_argument("--rights-confirmed", action="store_true", required=True,
                       help="confirm authorization to remix this audio")
    blend = commands.add_parser("crossfade", help="render a linear transition between two WAVs")
    blend.add_argument("first", type=Path)
    blend.add_argument("second", type=Path)
    blend.add_argument("output", type=Path)
    blend.add_argument("--seconds", type=float, default=8)
    blend.add_argument("--rights-confirmed", action="store_true", required=True)
    mixxx = commands.add_parser("mixxx", help="launch Mixxx with up to two local WAVs loaded")
    mixxx.add_argument("audio", nargs="+", type=Path)
    mixxx.add_argument("--rights-confirmed", action="store_true", required=True,
                       help="confirm authorization to use this audio")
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
                print(f'{ref.get("url", ref.get("path"))}  BPM: {ref["bpm"]:g}  energy: {ref["energy"]:g}')
            bpm, energy = profile(references)
            print(f"Profile: {bpm} BPM, energy {energy:.2f} ({len(references)} references)")
        elif args.command == "recommend":
            matches = recommend(references, args.bpm, args.energy)
            if not matches:
                print("No references saved.")
            for ref in matches:
                print(f'{ref.get("url", ref.get("path"))}  BPM: {ref["bpm"]:g}  energy: {ref["energy"]:g}')
        elif args.command == "learn":
            if args.audio.resolve() == args.references.resolve():
                raise ValueError("Audio cannot be the reference file.")
            rights.check(args.audio, "analysis")
            resolved_path = str(args.audio.resolve())
            validate_path_text(resolved_path)
            bpm, energy = analyze_audio(args.audio)
            references.append({"path": resolved_path, "bpm": bpm, "energy": energy})
            with args.references.open("w", encoding="utf-8") as file:
                json.dump(references, file, indent=2, allow_nan=False)
                file.write("\n")
            print(f"Estimated {bpm} BPM, energy {energy:.2f}; saved to {args.references}. Verify BPM by ear.")
        elif args.command == "remix":
            if args.output.resolve() in (args.audio.resolve(), args.references.resolve()):
                raise ValueError("Output cannot be the audio or reference file.")
            rights.check(args.audio, "remix")
            remix_audio(args.audio, args.output, args.bpm, args.offset, args.seed)
            print(f"Remixed {args.audio} into {args.output}")
        elif args.command == "crossfade":
            if args.output.resolve() in (args.first.resolve(), args.second.resolve(), args.references.resolve()):
                raise ValueError("Output cannot be an input or reference file.")
            rights.check(args.first, "remix")
            rights.check(args.second, "remix")
            crossfade_audio(args.first, args.second, args.output, args.seconds)
            print(f"Crossfaded tracks into {args.output}")
        elif args.command == "mixxx":
            if len(args.audio) > 2:
                raise ValueError("Provide one or two tracks for Mixxx.")
            for path in args.audio:
                with open_audio(path):
                    pass
            executable = shutil.which("mixxx")
            if executable is None:
                raise ValueError("Mixxx executable not found on PATH; install Mixxx first.")
            subprocess.Popen([executable] + [str(path.resolve()) for path in args.audio],
                             stdin=subprocess.DEVNULL, close_fds=True)
            print("Started Mixxx with tracks loaded; start playback in Mixxx.")
        elif args.command == "generate":
            if not 1 <= args.bars <= 64:
                raise ValueError("Bars must be between 1 and 64.")
            if args.output.exists():
                raise ValueError("Output already exists; choose a different file.")
            if args.output.resolve() == args.references.resolve():
                raise ValueError("Output cannot be the reference file.")
            bpm, energy = profile(references)
            render(args.output, bpm, energy, args.bars, args.seed)
            print(f"Generated {args.output}: {args.bars} bars at {bpm} BPM, energy {energy:.2f}")
    except (OSError, ValueError, EOFError, wave.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
