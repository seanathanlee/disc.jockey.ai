# disc.jockey.ai

A local-first DJ **prototype** that creates original, synthesized house-style
loops. It uses Python's standard library; Python 3.8 or newer is required.

This is not yet a generative AI model or an autonomous DJ: it does not listen
to tracks, learn from audio, create remixes, or control DJ software. References
are links plus BPM and energy values that **you enter**. The generator uses
their average BPM and energy to guide a simple four-on-the-floor drum and bass
pattern. It never fetches a link or downloads audio. John Summit, Two Friends,
and Zedd are the project's starting favorite-artist context, not models to
imitate; add your own favorite tracks as references.

## Get started

Run these commands from this directory:

```sh
python3 dj.py add "https://open.spotify.com/track/EXAMPLE" --bpm 126 --energy 0.8
python3 dj.py add "https://www.youtube.com/watch?v=EXAMPLE" --bpm 128 --energy 0.7
python3 dj.py list
python3 dj.py generate my-loop.wav --bars 8 --seed 42
```

Replace the example links and values with your own. BPM must be 60–200 and
energy must be 0–1. Use 1–64 four-beat bars; a seed makes the same profile
reproducible. With no references, the default is 126 BPM and energy 0.7.
Generation will not overwrite an existing output file.

References are stored locally in `dj_references.json`; they are not sent to
any service. Use `--references /path/to/profile.json` **before** the command
to select another profile. Avoid putting private links or credentials in it.
Import the resulting WAV into free tools such as [Mixxx](https://mixxx.org/)
for DJ mixing or [Audacity](https://www.audacityteam.org/) for editing. This
prototype does not operate either application for you.

## Learning and rights

The requested [DJ Master Course](https://www.scribd.com/doc/210216318/Dj-Master-Course-e-Book)
and [remixing copyright article](https://sports-entertainment.brooklaw.edu/music/remixing-copyright-law/)
are references for the user to consult; their contents are not bundled or
ingested by this prototype. The links could not be accessed during development,
so no claim is made that the agent has learned from them. The generator uses
basic four-beat bars and phrase-aligned changes, not a learned course model.

The generated audio uses synthesized sounds rather than samples from linked
tracks. A link or streaming subscription does **not** grant permission to
download, sample, remix, distribute, or publicly perform a track. Before using
someone else's recording or composition, obtain the applicable permissions
(which can involve both recording and composition rights), or use material
whose license permits your intended use. Rules vary by jurisdiction; consult
the linked article and a qualified professional for legal advice. Check the
rights and terms for any software, samples, or distribution platform you use.

## Local or cloud?

Start locally: this prototype needs no account, network access, GPU, or
ongoing hosting costs, and your reference list stays on your computer. Cloud
hosting may be useful later for collaboration, remote access, or compute-heavy
models, but adds cost, privacy considerations, and potentially different
licensing obligations. A future audio-learning system would need authorized
training data and a separate model and processing pipeline.

## Tests

```sh
python3 -m unittest -v test_dj
```
