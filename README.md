# disc.jockey.ai

A local-first DJ **prototype** that analyzes local audio, creates synthesized
house-style loops and simple remixes, and loads WAVs into Mixxx. It uses Python's
standard library; Python 3.8 or newer is required.

The built-in loop generator is not a trained model or autonomous DJ; optional
ACE-Step integration below uses a separately installed pretrained model.
The `learn` command estimates BPM and loudness from local files and saves those
values; it does not train a model or learn a song's structure. The generator uses average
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
Before `learn`, `remix`, or `crossfade`, create a provenance record for each
input as described in [Source records and copyright-risk checks](#source-records-and-copyright-risk-checks).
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

## ACE-Step candidates and feedback

This is an optional integration with a **separately installed** local
[ACE-Step 1.5](https://github.com/ace-step/ACE-Step-1.5), not a bundled model.
Follow its [installation](https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/INSTALL.md)
and [API](https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/API.md)
instructions, select a pretrained model, and start its API server on
`127.0.0.1:8001`. The first run may download model weights. Check the model
card and terms separately for your use; model licenses and hardware
requirements differ from the code's license. See the upstream
[GPU guide](https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/GPU_COMPATIBILITY.md).

Keep the ACE-Step server bound to localhost: it has sensitive file and training
operations and may not require authentication by default. This client only
connects to `127.0.0.1`, never follows redirects, and does not support API keys;
use it only on a trusted local machine with an appropriately secured server.
It sends the prompt to that server; do not include private information.

```sh
python3 session.py generate --prompt "instrumental house, bright piano, energetic groove" --count 3 --duration 30 --seed 42
python3 session.py rank
```

The command saves WAV files and `session.json` locally under `dj_session/`,
with task IDs, prompt, seed and returned model name. Use `--session PATH`
before the subcommand for a different directory and `--port` after `generate`
for a different **local** port. Generation can take time and needs ACE-Step
running; `--timeout` sets the per-candidate wait in seconds. If a batch fails,
previously saved candidates remain. Server output, model version, and
hardware determine reproducibility; a seed alone does not guarantee it.

Listen to the files in Mixxx (or any player) and use the ID printed during
generation to rate each candidate:

```sh
python3 dj.py mixxx dj_session/CANDIDATE-ID.wav --rights-confirmed
python3 session.py rate CANDIDATE-ID --rating 5 --groove "driving" --energy "uplifting" --transitions "smooth" --sound "bright piano"
python3 session.py rank
```

Ratings are 1–5; notes are optional. `rank` orders **unrated** candidates by a
simple word-overlap similarity between their prompts and the prompts/notes of
rated candidates, weighted by rating (3 is neutral). It does not listen to
audio or understand negation; candidates with identical prompts tie even when
their seeds differ. Generate batches with different descriptive prompts to make
the ranking useful. This feedback stays local and **does not retrain** ACE-Step.
It is a listening aid, not a quality or copyright guarantee.

For a separate simple transition renderer, record provenance for both inputs
with the `remix` use, then use authorized 16-bit PCM WAVs with matching sample
rates and channel counts:

```sh
python3 dj.py crossfade first.wav second.wav transition.wav --seconds 8 --rights-confirmed
```

It renders a linear overlap, not beatmatching, key matching, or live control.
You can instead mix the candidates manually in Mixxx. ACE-Step output formats
vary; convert to compatible 16-bit PCM WAV if the Mixxx handoff or crossfade
rejects a file.

### Optional LoRA training and evaluation

This repository does not run training or automatically apply an adapter.
When you have sufficient material you own or are authorized to train on, keep
complete tracks in disjoint training and held-out sets, then follow ACE-Step's
[LoRA tutorial](https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/LoRA_Training_Tutorial.md):
prepare and review captions, scan and preprocess the training set in its
dataset builder, train and export an adapter, and load it using ACE-Step.
The upstream tutorial lists 16 GB VRAM as generally sufficient for training
and recommends 20 GB or more; actual requirements vary with settings and
duration. A cloud GPU is optional; protect data and check costs and terms.

For an honest comparison, generate base and adapter candidates with the same
held-out prompts and seeds, label the versions, listen blindly, and rate
groove, energy, transitions, sound and similarity to training recordings.
Keep the original model and adapter versions distinct. The `session.py`
metadata records the returned base model but **does not identify the active
adapter**; use separate `--session` directories and record adapter name,
version, and scale yourself. Avoid selecting an adapter merely because it
memorizes training audio. This comparison and training are manual; neither is
automated by the ratings. Spotify/YouTube links alone grant no training rights.

## Source records and copyright-risk checks

The local source policy for `learn`, `remix`, and `crossfade` accepts only
user-asserted original works, generated or derived outputs, and individually reviewed
CC0-1.0 or CC-BY-4.0 items from
[Meta Open Sound](https://github.com/facebookincubator/Meta-open-sound) or
[Freesound](https://freesound.org/). Check each item's actual terms and
uploader provenance; not every item on a site is suitable. CC-BY requires
attribution and other conditions. A source URL or declared license **does not
prove rights**. Do not label third-party material as your own. For AI outputs,
review the model, weights, adapter and applicable training data permissions
separately. This policy does not cover or control external tools or ACE-Step
training/generation, and it cannot verify their datasets or outputs.

Create a sidecar for each local input, explicitly listing each use you have
reviewed. For example, for an original work you own:

```sh
python3 rights.py record my-authorized-track.wav --source own --license original --creator "Your name" --evidence "Description of ownership and evidence" --use analysis --use remix --use distribution --rights-confirmed
python3 rights.py check my-authorized-track.wav --use remix
```

For a Freesound item, use `--source freesound`, its individual canonical
`--url https://freesound.org/people/USER/sounds/123/`, and its actual
`--license CC0-1.0` or `--license CC-BY-4.0`; for Meta use `--source meta` and
an item URL under `https://github.com/facebookincubator/Meta-open-sound/`.
For a generated file, use `--source generated --license model-terms`, and
identify the model, version, adapter, terms and review in `--evidence`.
Record the relevant creator and attribution details. `--use` may be repeated
for `analysis`, `remix`, `training`, or `distribution`; it is your assertion
about that particular use, not a rights grant. Outputs of remixing/crossfading
do not automatically inherit records: review the complete chain of inputs and
permissions, and record their provenance separately before further use.
For such outputs use `--source derived --license licensed-derivative`, and
document the input records, changes and permissions in `--evidence`. Derived
records do not recursively check the input records; review the chain yourself.

The sidecar stores SHA-256, source details and your evidence; changing the audio
invalidates it. The tool does not verify claims or retrieve license documents.
`rights.py check FILE --use distribution --compare REFERENCE.wav` flags
**identical file bytes only**, not recognizable melodies, copied excerpts,
re-encodings, samples, or compositions; no match is not clearance. Review
composition and recording rights, model terms and distributor requirements,
and consult a qualified professional before release.

WAVs, session data and sidecars are ignored by Git by default; no generated
music is bundled. Store larger files outside the repository. If you choose to
version a small, authorized output, review its rights and metadata first, then
explicitly add the audio and its sidecar using `git add -f` and check your
repository's file-size limits. Never commit private evidence or licensed audio
whose terms prohibit redistribution.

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
No third-party source code or remote control interface is bundled. The optional
ACE-Step client uses only the local API described above. Do not expose a DJ control interface or feed untrusted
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
python3 -m unittest -v test_dj test_session test_rights
```
