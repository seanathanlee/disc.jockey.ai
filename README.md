# disc.jockey.ai

A local-first DJ **prototype** that analyzes local audio, creates synthesized
house-style loops and simple remixes, and loads WAVs into Mixxx. It uses Python's
standard library; Python 3.8 or newer is required.

This is not yet a trained generative AI model or autonomous DJ. Audio learning
here means estimating BPM and loudness from local files and saving those values,
not training a model or learning a song's structure. The generator uses average
reference BPM and energy to guide a synthesized drum and bass pattern. It never
fetches links or downloads audio. John Summit, Two Friends, and Zedd are
favorite-artist context, not models to imitate.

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

### Learn from and remix local audio

Use only files you are authorized to analyze and remix for your intended use.
The confirmation flag records your assertion, **not** a license verification.
Input must be uncompressed 16-bit PCM WAV, mono or stereo, 8–96 kHz, at most
10 minutes. Tempo analysis needs at least eight seconds and a clear beat.
Compressed audio, streaming URLs and downloads are not supported.

```sh
python3 dj.py learn my-authorized-track.wav --rights-confirmed
python3 dj.py list
python3 dj.py generate learned-loop.wav --bars 8
python3 dj.py remix my-authorized-track.wav my-remix.wav --bpm 126 --offset 0 --seed 42 --rights-confirmed
```

`learn` estimates tempo using rhythmic onsets and stores BPM and normalized RMS
energy (not the audio) in the reference profile. Estimates can be wrong or
double/half the actual tempo; check them by ear. Edit the JSON profile to
correct estimates, or use `add` with manually entered values. `generate` uses
the mean of all saved BPM/energy values; `recommend` also includes local files.
The remix overlays synthesized kick and hi-hat on the whole input at the
specified BPM; `--offset` sets the first beat in seconds (0–60). It is not
beat-grid detection, stem separation, time stretching, or a full arrangement.
The WAV preserves the input sample rate, channel count and duration. Existing
output files are not overwritten.

### Play with Mixxx

Install [Mixxx](https://mixxx.org/download/) separately and make sure its
`mixxx` executable is on your PATH. Then, with Mixxx closed:

```sh
python3 dj.py mixxx my-remix.wav learned-loop.wav --rights-confirmed
```

This starts Mixxx with one or two local WAVs passed as deck inputs. Start
playback and mix using Mixxx's interface; this command does not control a
running Mixxx instance or start playback, synchronize, or make transitions.
The track-argument behavior is documented in Mixxx's
[command-line source](https://github.com/mixxxdj/mixxx/blob/main/src/util/cmdlineargs.cpp).
If Mixxx is not on PATH, open it normally and load the WAVs in its interface.
Mixxx was not installed in the development sandbox, so the launch is tested
with a mock, not a real GUI.

References are stored locally in `dj_references.json`; they are not sent to
any service. Use `--references /path/to/profile.json` **before** the command
to select another profile. Avoid putting private links or credentials in it.
WAVs can also be opened in [Audacity](https://www.audacityteam.org/) for editing.

## Learning and rights

The requested [DJ Master Course](https://www.scribd.com/doc/210216318/Dj-Master-Course-e-Book)
and [remixing copyright article](https://sports-entertainment.brooklaw.edu/music/remixing-copyright-law/)
are references for the user to consult; their contents are not bundled or
ingested by this prototype. The links could not be accessed during development,
so no claim is made that the agent has learned from them. The generator uses
basic four-beat bars and phrase-aligned changes, not a learned course model.

The `generate` command uses synthesized sounds rather than samples from linked
tracks. `remix`, in contrast, includes the input recording. A link or streaming
subscription does **not** grant permission to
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
- The Copyright Office's [sampling and remix guide](https://www.copyright.gov/music-modernization/educational-materials/Sampling-Interpolations-Beat-Stores-and-More-An-Introduction-for-Musicians-Using-Preexisting.pdf)
  discusses samples, interpolations, remixes and beat licenses; its
  [musicians guide](https://www.copyright.gov/engage/musicians/) explains the
  separate rights in compositions and recordings.
- Check the actual [Creative Commons license](https://creativecommons.org/share-your-work/cclicenses/)
  for attribution, noncommercial and no-derivatives terms. Spotify's
  [DJ integration guidance](https://support.spotify.com/dk-en/article/dj-integration/)
  says its service is for personal, noncommercial use and prohibits public
  performance. [Twitch's DJ Program](https://help.twitch.tv/s/article/dj-program-faq?language=en)
  has specific catalog and livestream conditions; neither grants general
  permission to download or distribute remixes.
- The Copyright Office's [AI copyrightability report](https://www.copyright.gov/ai/Copyright-and-Artificial-Intelligence-Part-2-Copyrightability-Report.pdf)
  discusses human authorship and AI-generated material. Model terms and
  training-data rights also require separate review.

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
- [AutoDJ AI](https://github.com/caffettino87/auto-dj-ai) describes local
  analysis, beatmatching and two-deck mixing; [MixingBear](https://github.com/dodiku/MixingBear)
  mixes local WAVs; [djMixer](https://github.com/adriacantarero/djMixer) is a
  research prototype for sequencing tracks and rendering transitions.
- [dj-engine](https://github.com/iknight18/dj-engine) describes automated
  mixing and streaming; [dermixen](https://github.com/mmacy/dermixen) focuses
  on editable studio mixes rather than live performance; [WRIT-FM](https://github.com/keltokhy/writ-fm)
  describes an AI-hosted radio station.
- [ACE-Step](https://github.com/ace-step/ACE-Step) describes music generation
  and editing. [AudioCraft / MusicGen-Style](https://github.com/facebookresearch/audiocraft/blob/main/docs/MUSICGEN_STYLE.md)
  conditions generation on short audio excerpts, but its model weights are
  noncommercial and its documentation recommends a GPU with 16 GB memory.
  [Demucs](https://github.com/facebookresearch/demucs) separates stems; its
  original repository is no longer maintained.

These are research references, not integrated dependencies or security reviews.
Check each project's current code, model, and dependency licenses separately.
No third-party source code, model endpoints, network access, or remote control
interface was added. Do not expose a DJ control interface or feed untrusted
track metadata to an agent with tool access without a separate security review.
This README is context for a human or future agent; there is no LLM agent
automatically reading it or applying these sources.

## Local or cloud?

Start locally: this prototype needs no account, network access, GPU, or
ongoing hosting costs, and your reference list stays on your computer. Cloud
hosting may be useful later for collaboration, remote access, or compute-heavy
models, but adds cost, privacy considerations, and potentially different
licensing obligations. Actual model training would need authorized training
data and a separate model and processing pipeline.

## Tests

```sh
python3 -m unittest -v test_dj
```
