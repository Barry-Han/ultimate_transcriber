# Phase 1 Implementation — Task List

Build order. Each task ends with something testable. No detailed architecture required — the tech lead will figure out the implementation.

Full context/rationale for the changes below: `docs/superpowers/specs/2026-07-28-guitar-transcriber-design.md`.

---

## Task 1: Backend Foundation

Set up a Python FastAPI server with:
- Health check endpoint
- Pydantic models for the tab data format: notes (string, fret, technique, duration, bend_amount), beats, bars, and a top-level TabResponse with bpm and tuning
- A status response model for job progress tracking

Dependencies: FastAPI, Uvicorn, Pydantic, httpx, pytest-asyncio
Test: Start server, hit /health → 200

---

## Task 2: API Endpoints (Stubs)

Three endpoints all returning hardcoded mock data at first:

| Method | Path | Purpose |
|---|---|---|
| POST | /api/transcribe | Accept audio file upload, return job ID |
| GET | /api/status/{job_id} | Return processing status/progress |
| GET | /api/result/{job_id} | Return tab JSON |

Enforce at the endpoint level (not just frontend): max upload size (50MB), sniff the file is actually decodable audio before accepting it — don't trust the extension.

Test: Upload a dummy file → get job_id → poll → get mock tab response. Also test: oversized file and non-audio file are rejected with a clear error.

---

## Task 3: Frontend Foundation

React SPA with Vite + TypeScript + Tailwind CSS.

Components needed:
- **FileUpload** — drag-and-drop zone + click to browse, accept wav/mp3
- **ProgressBar** — animated bar showing transcription progress
- **TabRenderer** — SVG render of 6-string tablature with fret numbers and technique symbols (bends in amber, plain notes in blue)
- **TabASCII** — generates standard ASCII tab text, has a "Copy" button
- **AudioPlayer** — play/pause, time display

Hook:
- **useTranscription** — handles file upload, polls GET /api/status every 2s, fetches result when done

Test: App builds and shows the upload UI. Mock tab renders as SVG.

---

## Task 4: Audio Preprocessing

Function that takes an audio file path and returns a normalized 22kHz mono float32 array.

Use: librosa for loading/resampling
Reject audio longer than a max duration cap (e.g. 3 minutes) — Basic Pitch on CPU is slow, unbounded length stalls jobs.
Test: Sine wave in → output is mono, 22050Hz, amplitude in [-1, 1]. Also test: an over-length file is rejected before hitting the rest of the pipeline.

---

## Task 5: Note Detection

Use Spotify Basic Pitch to detect note events from preprocessed audio. Return a list of detected notes with MIDI pitch, onset time, offset time, and velocity.

Basic Pitch handles polyphonic detection out of the box. If per-note pitch bend contours are available from it, include those too — they'll be needed for bend/vibrato detection later.

Test: Feed a simple chord recording → get back multiple notes with sensible timestamps

---

## Task 6: Tempo Detection & Quantization *(new task — was missing from the original plan)*

Nothing in the original pipeline actually produced the `bpm` value the Tab JSON schema requires, and raw note onsets from Basic Pitch land at arbitrary timestamps — grouping them into bars/beats without quantizing first produces unreadable tabs.

- Beat-track the audio (`librosa.beat.beat_track`) to get a `bpm` estimate
- Snap each note's onset/offset to the nearest grid subdivision (16th note default) against the detected beat grid

Test: Audio with a clear steady beat → bpm within reasonable tolerance of ground truth. Notes with slight timing jitter → quantized onsets land exactly on grid subdivisions.

---

## Task 7: String Assignment

The core algorithmic challenge of Phase 1. Given detected MIDI pitches, choose which string and fret each note was played on.

Standard tuning open string MIDI:
- String 1 (high e): 64 | String 2 (B): 59 | String 3 (G): 55
- String 4 (D): 50 | String 5 (A): 45 | String 6 (low E): 40

Each pitch can map to multiple (string, fret) positions. The algorithm needs to pick good ones:

**What to optimize for:**
- Notes in a chord should be on different strings
- Chord notes should cluster within ~5 frets of each other
- Consecutive notes shouldn't jump wildly up and down the neck
- Lower frets preferred over very high ones
- Open strings get a small bonus

**Approach to use:** Notes sharing an onset (a chord) must be assigned to **distinct strings simultaneously** — this is a constrained combinatorial assignment problem per onset group, not something a per-note-independent DP will get right on its own (it can happily assign two simultaneous notes to the same string). Solve each onset group's assignment jointly (small search space per chord, cheap), then run a DP/Viterbi across onset groups using the cost function above for neck-position smoothness.

Test: A C major chord (MIDI 60, 64, 67) → all on different strings, reasonable position. A C major scale → smooth fret transitions. A chord with 4+ simultaneous notes → verify no two notes land on the same string.

---

## Task 8: Technique Detection — Heuristics (fallback backend)

Add technique labels to detected notes using simple rules. This backend ships first and stays in the codebase permanently as a fallback — Task 8b (below) supersedes it as the default once trained, but doesn't replace it. **Update: Task 8b's real-recording spot check found the classifier doesn't generalize yet (see below) — this heuristic backend remains the production default.**

**Bug found and fixed after shipping**: Basic Pitch's `pitch_bend` contour is in raw CQT bins, not semitones (3 bins = 1 semitone, confirmed in `basic_pitch/constants.py`). The original implementation compared raw bin values directly against the 1-semitone threshold, inflating every bend reading ~3x (e.g. reported "8 semitones" was actually ~2.7). Fixed via `app/pipeline/basic_pitch_units.py::bins_to_semitones`, applied wherever contour amplitude gets compared against a threshold. Vibrato's zero-crossing frequency check was unaffected (scale-invariant).

Order matters — check vibrato before bend, since vibrato can also exceed the bend deviation threshold:

- **Vibrato**: cyclic pitch modulation 5-8 Hz in contour → check this first
- **Bend**: pitch bend contour exceeds 1 semitone (and isn't vibrato) → mark as bend with amount
- **Slide vs hammer-on/pull-off**: distinguish primarily by fret distance + contour shape, not timing alone:
  - **Slide**: same string, larger fret jump (>2 frets), continuous pitch ramp in the contour
  - **Hammer-on**: same string, small fret jump (1-4 frets), discrete/near-instant step, ascending
  - **Pull-off**: same string, small fret jump (1-4 frets), discrete/near-instant step, descending

Test: Synthetic pitch bend → labelled as bend. Synthetic vibrato → labelled as vibrato, not bend. Fast consecutive same-string notes with small fret jump → hammer/pull; larger fret jump with ramping contour → slide.

---

## Task 8b: Technique Detection — Trained Classifier (supersedes heuristics)

Small classical ML classifier — not deep learning — trained locally (MacBook, no RunPod needed), swapped in via config to replace the heuristic backend as the default once validated. Heuristic code from Task 8 stays as a fallback path.

- Model: gradient-boosted trees (XGBoost/LightGBM) or logistic regression, multiclass over `{none, bend, slide, hammer-on, pull-off, vibrato}`
- Features: fret-distance between consecutive same-string notes, inter-onset gap, pitch-contour shape (ramp vs step), contour deviation magnitude, cyclic-modulation frequency
- Training data: **not GuitarSet — verified it has no technique labels** (its JAMS annotations are pitch/note/beat/tempo/chord/key only; "playing style" metadata means comping-vs-soloing/genre, not articulation). GOAT (ISMIR 2025) considered and dropped — gated behind a Zenodo access request, not worth the friction. Candidates, in priority order:
  1. **SynthTab** (ICASSP 2024) — top pick. **Downloaded and verified**: dev set (`SynthTab_Dev.zip`, 784MB, 169 songs) pulled from Box and parsed directly — real per-note `note_tab` JAMS annotations confirmed with `hammer`/`slide`/`vibrato`/`bend` fields (plus a `grace` sub-object for ornament transitions), not just claimed by the pipeline source. Lives at `training/data/synthtab_dev/` in this repo (not committed to git — large binary).
     - Class balance across the dev set (147,555 notes): slide 0.72%, hammer-on/pull-off 0.70%, bend 0.64%, **vibrato only 0.075%** (111 examples) — thin enough that vibrato may need the full ~2TB dataset or accept weaker recall in v1.
     - License **CC BY-NC 4.0** (non-commercial only). Full set hosted on UR Box/MEGA/Baidu if the dev set proves insufficient. Synthetic timbre — domain gap vs real audio, but this classifier trains on abstracted features (contour/timing/fret-distance) not raw audio, so gap matters less.
  2. **Mitsou/Petrogianni et al.** (Data in Brief 2023, DOI 10.1016/j.dib.2023.109842) — fallback/held-out validation. 549 real clips, **clip-level** only (not per-note) across 9 techniques. Download location/license still unconfirmed.
  3. **IDMT-SMT-Guitar** subset 1 — weakest fit, no hammer-on/pull-off, CC BY-NC-ND (non-commercial/no-derivatives, risky for a commercial product).
  4. Checked AG-PT-set (Zenodo, CC BY 4.0, open, 16hrs real acoustic guitar) — ruled out: its labeled techniques are all percussive/harmonic (kick/snare/tom taps, harmonics, palm mute, pick position); bend/hammer-on/vibrato are its *unlabeled* portion, and slide isn't in its technique list at all.
- Config flag: `TECHNIQUE_BACKEND` env var, `heuristic` (default) or `classifier` — `app/pipeline/technique_detection/__init__.py`

**Trained** (`training/technique_classifier/train.py`): `HistGradientBoostingClassifier` (scikit-learn, class-weighted), pooled all timbre-variant renders across the dev set for full song coverage (85,279 "none" + 990 rare-technique notes across 168 songs), "none" subsampled to 8000. Held-out test set: 95% accuracy, macro F1 0.79 (vibrato weakest at 0.62, matching the predicted data-scarcity issue).

**Real-recording spot check — classifier not defaulted yet.** Ran it on an actual 12s user recording where the (bug-fixed) heuristic correctly flags 12 techniques (6 vibrato, 3 bend, 2 hammer-on, 1 pull-off) — the classifier predicted **zero techniques**, all "none". Good held-out metrics on SynthTab's synthetic contours didn't transfer to real Basic-Pitch-derived contours from actual audio (domain gap, not a training bug). Decision: default stays heuristic; classifier opt-in via `TECHNIQUE_BACKEND=classifier` for further evaluation. Next step before flipping the default: validate against real recordings, not just held-out synthetic data.

Test: Held-out clips from SynthTab → 95% accuracy, macro F1 0.79 (done). Config flag correctly switches backend without touching calling code (done, tested). Classifier accuracy vs heuristic on real recordings → **not yet meeting the bar**, stays fallback-only for now.

---

## Task 9: Tab Formatter

Convert the annotated note list into the tab JSON format. Group notes into bars (4/4 time signature by default) and beats based on their **quantized** onset timestamps (from Task 6) — not raw onsets.

Test: Sequential notes → correct bar/beat grouping

---

## Task 10: Wire Everything Together

Replace the mock endpoints with real pipeline calls:
- POST /transcribe → runs the full pipeline asynchronously (preprocess → detect notes → tempo/quantize → assign strings → detect techniques → format tab)
- Store progress updates during processing
- GET /status returns current progress
- GET /result returns the formatted tab

Run each pipeline stage with `asyncio.to_thread` so the server stays responsive. Store jobs in an in-memory dict (Phase 1 — no database needed), with a TTL sweep to evict old jobs — otherwise the dict leaks memory for the life of the process.

Cap concurrent transcription jobs with a semaphore (e.g. 1-2 at a time) — Basic Pitch inference is CPU-bound, unbounded concurrency on a burst of uploads will exhaust the box.

Test: Upload a real guitar recording → poll → get back a non-empty tab. Also test: uploading several files at once doesn't degrade or crash the server (concurrency cap holds).

---

## Task 11: Frontend Tab Renderer

Flesh out TabRenderer to actually draw 6 string lines with fret numbers positioned on them. Each string labelled (e/B/G/D/A/E). Technique symbols:

| Technique | Display |
|---|---|
| Bend | `7b2` (fret + "b" + semitones) |
| Slide | `5/` (fret + "/") |
| Hammer-on | `7h` (fret + "h") |
| Pull-off | `5p` (fret + "p") |
| Vibrato | `7~` (fret + "~") |
| Plain | Just the fret number |

ASCII export: standard tab format with 6 dashes-per-beat lines, copy-to-clipboard button.

Test: Mock tab data renders with correct fret numbers and technique symbols visible.

---

## Task 12: Audio-Tab Sync

Wire the audio player to the tab display:
- Playhead position highlights the current note in the tab
- Clicking a note seeks the audio to that point in time

---

## What to Use

| Purpose | Tool |
|---|---|
| Backend framework | Python FastAPI |
| Note detection | Spotify Basic Pitch (pip install basic-pitch) |
| Audio loading | librosa |
| Tempo/beat tracking | librosa.beat |
| Technique classifier (Task 8b) | scikit-learn / XGBoost / LightGBM |
| Frontend | Vite + React + TypeScript + Tailwind CSS |
| Testing (backend) | pytest + httpx + pytest-asyncio |
| Testing (frontend) | Vitest + testing-library |
| Container | Docker |
