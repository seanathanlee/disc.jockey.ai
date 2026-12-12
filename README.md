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
python3 dj.py recommend --bpm 127 --energy 0.8
python3 dj.py generate my-loop.wav --bars 8 --seed 42
```

Replace the example links and values with your own. BPM must be 60–200 and
energy must be 0–1. Use 1–64 four-beat bars; a seed makes the same profile
reproducible. With no references, the default is 126 BPM and energy 0.7.
Generation will not overwrite an existing output file.

`recommend` ranks saved references by absolute BPM difference from the supplied
tempo, then by energy difference when BPM distances tie. It does not analyze
audio, check musical key, verify licensing, or operate a player. A ranking is
only a starting point for a human DJ; all values are manually supplied.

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

### Remix and DJ rights: starting points

These are general US-oriented research pointers, not legal advice. Requirements
depend on the work, use, platform, and jurisdiction; even a private use is not
automatically cleared.

- A musical composition and a sound recording are distinct works, potentially
  with different owners. Sampling a recording in a remix can require permission
  for both; recreating a sound does not necessarily clear the composition.
  See the US Copyright Office's [Circular 56A](https://www.copyright.gov/circs/circ56a.pdf)
  and [Circular 14 on derivative works](https://www.copyright.gov/circs/circ14.pdf).
- For a live set, verify what the venue's performance licenses actually cover.
  Recording, releasing, livestreaming, or pairing music with video can involve
  additional rights; a venue's performance license is not blanket remix or
  distribution permission.
- Streaming platforms may have their own rules and enforcement. For example,
  [YouTube's copyright-claim guidance](https://support.google.com/youtube/answer/6013276)
  describes claims that can block, track, or monetize a video. A lack of a
  claim does not establish permission.
- Fair use is case-specific, not a fixed number of seconds or a guarantee.
  Consider the Copyright Office's [fair use guidance](https://www.copyright.gov/fair-use/)
  and seek qualified advice for a particular project.

These sources were located through web search; the Copyright Office pages could
not be fetched directly in this environment. Verify current source material and
the permissions for your specific use before relying on this summary.

## Related projects

- [dj-skills](https://github.com/tsirysndr/dj-skills) describes track
  selection, preparation, and transitions for a continuous mix. It requires a
  separate MCP-enabled Mixxx fork; it does not work with stock Mixxx. Its
  preference for nearby tempos inspired this project's offline recommendation
  command, independently implemented without copying code or instructions.
- [SUB/WAVE](https://github.com/perminder-klair/subwave) describes an AI DJ
  for internet radio, with local or hosted model options. It is a much larger
  streaming system and is not included or security-reviewed here.

No third-party tools, model endpoints, playback controls, or network access were
added. Do not expose a DJ control interface or feed untrusted track metadata to
an agent with tool access without a separate security review.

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
