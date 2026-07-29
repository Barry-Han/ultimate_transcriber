# Guitar Transcriber — Design Spec

## Vision

A webapp where a guitarist uploads a recording of themselves playing and gets back accurate tablature — complete with notes, chords, bends, and slides. No more tabbing by ear.

The output should sound like a human wrote it: notes stay in reasonable fretboard positions, chords are fingered naturally, and techniques like bends and slides are captured, not lost.

## Core Features

1. **Upload audio** — drag-and-drop wav/mp3 files
2. **AI transcription** — converts audio to tab with:
   - Individual notes on correct strings and frets (no spreading across the whole fretboard)
   - Chord recognition
   - Bend/slide detection
3. **Tab display** — rendered tablature with standard notation, audio playback synced to cursor

## Roadmap

**Phase 1 (ship fast):** Working prototype using existing models (Spotify Basic Pitch) + algorithmic string assignment. Gets the full pipeline running end-to-end. Technique detection ships as heuristic rules first (fallback), superseded by a small trained classifier once ready (see Step 4 below) — heuristic code stays in the codebase as a fallback path, selected by config.

**Phase 2 (train custom):** Replace note detection + string assignment with models trained on our own data — scraped tabs + audio aligned via heuristics + synthetic data generated on RunPod.

## Constraints

- Solo developer, limited ML experience, MacBook Pro + RunPod for training
- Standard guitar tuning only for now (EADGBE)
- Tab output should prioritize playability over theoretical correctness
- Use proven building blocks throughout — no novel research

## Key Technical Decisions (Already Made)

| Decision | Choice |
|---|---|
| Architecture | React SPA + Python FastAPI backend |
| ML inference | Server-side on CPU (Phase 1), GPU on RunPod (Phase 2) |
| Job processing | Async background tasks with status polling, capped concurrency (CPU-bound) |
| Tab format | Custom JSON rendered client-side into SVG/ASCII |
| Phase 1 note detection | Spotify Basic Pitch (https://github.com/spotify/basic-pitch) |
| Phase 1 string assignment | Custom DP algorithm with handcrafted cost function, joint assignment within chord groups |
| Phase 1 tempo/quantization | librosa beat tracking + grid-snap onsets before bar/beat grouping |
| Phase 1 techniques | Heuristic rules first (fallback), then a small trained classifier (GuitarSet features) — config-selectable backend |
| Phase 2 model | Fine-tuned pretrained audio model (MERT, MusicFM, or Wav2Vec 2.0) with custom multi-task head predicting string activity, fret position, technique class, and bend amount |
| Phase 2 training | RunPod GPU, PyTorch, HuggingFace Transformers |
| Phase 2 data | GuitarSet + scraped Ultimate Guitar/Songsterr tabs aligned to audio + synthetic MIDI→VST rendering |

**Legal flag (unresolved):** scraping Ultimate Guitar/Songsterr tabs for Phase 2 training data has copyright/ToS risk. Decide before building scrapers — cheaper to change plan now than after building.

---

## Architecture

```
User Browser (React SPA)         Server (Python/FastAPI)         ML Pipeline
┌─────────────────────┐         ┌─────────────────────┐       ┌──────────────┐
│  FileUpload         │ POST    │  /api/transcribe    │       │ Basic Pitch  │
│  StatusPolling      │──────→  │  /api/status/{id}   │──────→│ + heuristics │
│  TabRenderer (SVG)  │←────────│  /api/result/{id}   │       │ or classifier│
│  TabASCIIExport     │  JSON   │                     │       │ → tab JSON   │
│  AudioPlayer        │         │  JobQueue (bounded)  │       └──────────────┘
└─────────────────────┘         └─────────────────────┘
```

### Frontend (React + Vite + TypeScript + Tailwind)

Single-page application with core components:

**FileUpload** — drag-and-drop zone for wav/mp3 files, max 50MB (enforced client AND server-side — see Backend section).
**StatusPolling** — polls `GET /api/status/{job_id}` every 2s while processing. Shows spinner/progress bar.
**TabRenderer** — renders tab JSON as an SVG guitar tab with colored technique markers. Interactive: click a note to hear the corresponding audio segment.
**TabASCIIExport** — converts tab JSON to standard ASCII tab format for copy-paste, plus a "download .txt" file export.
**AudioPlayer** — plays original audio with cursor that tracks the tab position.

**Guitar Pro export** — `GET /api/export/gp5/{job_id}` (backend) converts the tab JSON into a `.gp5` binary file via PyGuitarPro and streams it as a download. Deliberately targets `.gp5` (older binary format) rather than the modern `.gp` (GP7/8 zip+XML container) — no reliable open-source library exists for writing that newer format, and `.gp5` still opens fine in modern Guitar Pro / imports cleanly to Ultimate Guitar. Bend amounts map directly to PyGuitarPro's semitone-based `BendPoint` values (no unit conversion needed); hammer-on and pull-off both map to the same `hammer=True` note-effect flag, matching a similar ambiguity already present in GP's own format. Note durations snap to the nearest standard value (whole/half/quarter/eighth/sixteenth, dotted variants included) — a long sustain that doesn't line up with the 16th-note grid rounds to the closest single note value rather than being split into tied notes across beats.

### Backend (Python FastAPI)

| Endpoint | Method | Description |
|---|---|---|
| `/api/transcribe` | POST | Upload audio file → returns `{ job_id }` |
| `/api/status/{job_id}` | GET | Returns `{ status, progress }` |
| `/api/result/{job_id}` | GET | Returns `{ tab: TabJSON }` |

**Operational constraints (Phase 1, easy to skip and get bitten later):**
- Enforce max upload size (50MB) and max audio duration (e.g. 3 min) server-side, not just in the UI — Basic Pitch on CPU is slow, unbounded input length stalls jobs.
- Validate uploaded file is actually decodable audio (sniff format, don't trust the extension) before handing to librosa/ffmpeg.
- Cap concurrent transcription jobs (semaphore, e.g. 1-2 at a time) — CPU-bound Basic Pitch inference, unbounded concurrency on a burst of uploads will exhaust the box.
- In-memory job dict (Phase 1, no DB) needs a TTL/cleanup sweep — otherwise it leaks memory for the life of the process.

### Tab JSON Schema

```json
{
  "bpm": 120,
  "tuning": ["E4", "B3", "G3", "D3", "A2", "E2"],
  "bars": [
    {
      "time_signature": "4/4",
      "beats": [
        {
          "position": 0.0,
          "notes": [
            { "string": 3, "fret": 2, "technique": null, "duration": 0.5 },
            { "string": 2, "fret": 3, "technique": null, "duration": 0.5 }
          ]
        },
        {
          "position": 0.5,
          "notes": [
            { "string": 1, "fret": 7, "technique": "bend", "bend_amount": 2, "duration": 1.0 }
          ]
        }
      ]
    }
  ]
}
```

Techniques: `null`, `"bend"`, `"slide"`, `"hammer-on"`, `"pull-off"`, `"vibrato"`.

---

## Phase 1 Pipeline (Off-the-Shelf + Heuristics/Classifier)

### Step 1: Audio Preprocessing
- Resample to 22050 Hz (mono)
- Normalize peak amplitude to -1dB
- Handle formats via librosa/pydub
- Validate decoded audio duration against server-side cap before continuing

### Step 2: Note Detection
- Run Spotify Basic Pitch
- Output: note events with `{ pitch (MIDI), onset, offset, velocity, pitch_bend_contour }`

### Step 3: Tempo Detection & Quantization *(new — was missing)*
- Beat-track the audio (`librosa.beat.beat_track`) to get `bpm` — nothing upstream produces this value otherwise, and the Tab JSON schema requires it
- Snap note onsets/offsets to the nearest grid subdivision (16th note default) against the detected beat grid, before any bar/beat grouping happens
- Without this step, raw onset timestamps land at arbitrary offsets and bar/beat grouping in Step 6 produces unreadable tabs

### Step 4: String Assignment

Core novel logic. For each detected MIDI pitch, enumerate all (string, fret) combos:

Standard tuning open string MIDI notes: E2=40, A2=45, D3=50, G3=55, B3=59, E4=64

**Algorithm**: Dynamic programming (Viterbi-like) with cost function:
1. **Fret cost**: penalize frets > 12 (quadratic), small bonus for open strings
2. **Transition cost**: penalize large jumps between consecutive notes on same string
3. **Chord cost**: simultaneous notes should cluster within 5 frets
4. **Position cost**: prefer staying in same fret position

**Chord notes need joint assignment, not independent per-note assignment** — notes sharing an onset must be assigned distinct strings simultaneously (a constrained combinatorial/assignment problem within each onset group), then the DP runs across onset groups for neck-position smoothness. A naive per-note-independent DP can assign two simultaneous notes to the same string, which is invalid.

State: `dp[i][(string, fret)]` = min cost to assign onset-group i to a valid distinct-string combination

### Step 5: Technique Detection

**Backend A — Heuristics (ships first, kept as fallback):**
- **Unit bug found and fixed**: Basic Pitch's `pitch_bend` contour is in raw CQT **bins**, not semitones (`CONTOURS_BINS_PER_SEMITONE = 3`, confirmed in its source) — the first shipped version of this heuristic treated raw contour values as semitones directly, silently inflating every bend reading 3x (a live test showed bend amounts like 8/7/4 semitones that were actually ~2.7/2.3/1.3 once corrected). Fixed centrally in `app/pipeline/basic_pitch_units.py::bins_to_semitones`, used everywhere a contour's amplitude is compared against a semitone threshold. The vibrato zero-crossing frequency check is unaffected (rate, not amplitude, so scale-invariant).
- **Bends**: pitch_bend_contour max deviation > 1 semitone (after bins→semitones conversion) → bend
- **Vibrato**: cyclic pitch modulation 5-8 Hz in contour — **check this before the bend check**, since vibrato can also exceed 1 semitone deviation and would otherwise get misclassified as a bend
- **Slide vs hammer-on/pull-off**: distinguish primarily by **fret distance + contour shape**, not timing thresholds alone — a slide is a larger fret jump (>2 frets) with a continuous pitch ramp in the contour; a hammer-on/pull-off is a small jump (1-4 frets) with a discrete, near-instant pitch step. (Timing alone — e.g. "<30ms vs <50ms" — is a weak, overlapping signal; fret distance + contour shape is far more distinctive.)
- **Hammer-on**: same string, small fret jump, ascending, discrete step
- **Pull-off**: same string, small fret jump, descending, discrete step

**Backend B — Trained classifier (supersedes heuristics once ready):**
- Multiclass classifier over `{none, bend, slide, hammer-on, pull-off, vibrato}`
- Classical ML, not deep learning: gradient-boosted trees (XGBoost/LightGBM) or logistic regression — trains locally on a MacBook, no RunPod needed
- Features: fret-distance between consecutive same-string notes, inter-onset gap, pitch-contour shape (ramp vs step), contour deviation magnitude, cyclic-modulation frequency
- Training data: **GuitarSet does NOT have technique labels** (verified — its 16 JAMS annotations per excerpt are pitch_contour ×6, note ×6, beat, tempo, chord ×2, key; "playing style" in its metadata means comping-vs-soloing/genre, not articulation). GOAT (ISMIR 2025) was considered but ruled out — gated behind a Zenodo access request, not worth the friction. Candidates instead, in priority order:
  - **SynthTab** (ICASSP 2024) — top pick, **verified end-to-end against real exported data** (not just the pipeline source): downloaded the dev set (`SynthTab_Dev.zip`, 784MB, 169 songs) and parsed actual `.jams` files directly. Confirmed real per-note `note_tab` annotations with `hammer` (bool, covers both hammer-on and pull-off — direction inferred from pitch direction between consecutive notes, same trick our heuristic already uses), `slide`, `vibrato`, `bend` fields, plus a `grace` sub-object for ornament transitions. Full set: 13,113 hours, 20,715 tracks, synthesized via VST from DadaGP's 26,181 GuitarPro songs.
    - **Class balance in the dev set** (169 files, 147,555 notes): slide 1,070 (0.72%), hammer-on/pull-off 1,034 (0.70%), bend 946 (0.64%), **vibrato only 111 (0.075%)**. Heavy imbalance is expected (most notes are plain), but vibrato is thin enough in the dev set alone that it may need the full dataset (or class-weighted training / accepting weaker vibrato recall in v1).
    - **License: CC BY-NC 4.0** — non-commercial only. Flag if this app becomes a paid product; fine for now.
    - **Not a single download** — GitHub repo (openly cloneable, no gate) is the rendering *pipeline*, not the audio itself. Pre-rendered audio + JAMS are hosted externally: full set ~2TB on UR Box (or MEGA/Baidu for mainland China access), JAMS-only bundle (no audio) ~1GB. The 784MB **dev set** (downloaded and verified) lives at `training/data/synthtab_dev/` in this repo — not committed to git (large binary; add a .gitignore entry once this repo is initialized as a git repo).
    - Caveat (turned out to matter — see training results below): synthetic timbre, domain gap vs real recordings.
  - **Mitsou/Petrogianni et al. multimodal electric guitar dataset** (Data in Brief, 2023, DOI 10.1016/j.dib.2023.109842) — fallback/held-out validation set. 549 real-audio clips, **clip-level** labels (not per-note) across 9 techniques incl. hammer-on/pull-off/slide/bend/vibrato (~61 clips/technique avg) — coarser granularity than SynthTab, forces guessing which transition within a clip is the labeled technique. Download location and license still unconfirmed.
  - **IDMT-SMT-Guitar** subset 1 (~4700 note events, XML-annotated) — weakest fit. Has bending/slide/vibrato/harmonics/dead-notes but **no hammer-on/pull-off**, and is licensed **CC BY-NC-ND 4.0** (non-commercial, no-derivatives — legally risky for a commercial product).
  - Checked AG-PT-set (Zenodo, CC BY 4.0, open) — ruled out: its labeled techniques are all percussive/harmonic (kick/snare/tom taps, natural harmonics, palm mute, pick position); the four techniques we need (bend, hammer-on, vibrato, plus slide isn't even in its list) are its *unlabeled* portion.

**Training results** (`training/technique_classifier/train.py`, model at `training/technique_classifier/model.joblib`):
- Pooled every (song, timbre-variant) pair across all four timbre categories in the dev set (not just one variant) for full coverage: 85,279 "none" notes, 990 rare-technique notes (bend 345, slide 107, hammer-on 213, pull-off 249, vibrato 76) across 168 songs.
- `HistGradientBoostingClassifier(class_weight="balanced")` (scikit-learn, gradient-boosted trees — no new heavy dependency, already available via basic-pitch's own dependency chain), "none" subsampled to 8000 examples, held-out 20% stratified test split.
- **Held-out metrics**: 95% overall accuracy, macro F1 0.79 (precision/recall per class: bend 0.79/0.75, slide 0.82/0.67, hammer-on 0.86/0.72, pull-off 0.81/0.88, vibrato 0.73/0.53 — vibrato weakest, as the class-imbalance analysis predicted).
- **Real-recording spot check (important, changed the plan)**: ran the trained classifier on an actual user recording (12s clip) that the heuristic backend correctly flags 12 techniques on (post-bug-fix: 6 vibrato, 3 bend, 2 hammer-on, 1 pull-off) — **the classifier predicted zero techniques**, labeling every single note "none". Good held-out metrics on SynthTab's own synthetic-contour distribution did not transfer to real Basic-Pitch-derived contours from actual audio. This is a genuine domain gap (clean YIN-tracked synthetic pitch traces vs noisier real polyphonic pitch estimation), not a training bug — confirmed by feeding the same real-audio-derived feature values through the model and getting consistent "none" predictions.
- **Decision: default backend reverted to heuristic.** The classifier remains available (`TECHNIQUE_BACKEND=classifier` env var) for further evaluation, but shipping something that silently detects nothing is worse than the heuristic's more-liberal-but-nonzero detection. Next step before flipping the default: validate/calibrate against a small set of real recordings (not just held-out synthetic data) — possibly the Mitsou real-audio clips, or a handful of hand-recorded/labeled clips.
- Backend selection is config-driven; heuristic code stays in the codebase as the default, not deleted now that the classifier ships alongside it

### Step 6: Tab Formatter
- Convert note events + assignments + techniques → Tab JSON
- Group into bars by time signature and beat positions, using the quantized onsets from Step 3

---

## Phase 2: Custom ML Model (Training on RunPod)

### Data Pipeline

**Curated datasets**: GuitarSet (360 clips, multitrack, aligned MIDI, includes technique annotations), IDMT-SMT-Guitar

**Scraped data**: Crawl Ultimate Guitar / Songsterr for tabs, source audio via YouTube, align using Basic Pitch → Needleman-Wunsch sequence alignment. **Legal/ToS risk — resolve before building this.**

**Synthetic data** (on RunPod): Render MIDI/Guitar Pro tabs through guitar VSTs → perfect ground truth

### Model Architecture

Base: pretrained audio model (MERT, MusicFM, or finetuned Wav2Vec 2.0)

Custom multi-task head:
```
Audio → Encoder → Linear heads:
                  ├── String activity (6× sigmoid)
                  ├── Fret position (6× 25-class softmax)
                  ├── Technique class (6× 5-class softmax)
                  └── Bend amount (6× regression)
```

Loss: `L = BCE(strings) + CE(frets) + CE(techniques) + MSE(bend)`

Training: RunPod A5000/A6000, PyTorch + HuggingFace + Accelerate, cloud checkpointing

---

## Project Structure

```
ultimate_transcriber/
├── frontend/                      # React SPA
│   ├── src/
│   │   ├── components/
│   │   │   ├── FileUpload.tsx
│   │   │   ├── ProgressBar.tsx
│   │   │   ├── TabRenderer.tsx
│   │   │   ├── TabASCII.tsx
│   │   │   └── AudioPlayer.tsx
│   │   ├── hooks/
│   │   │   └── useTranscription.ts
│   │   ├── types/
│   │   │   └── tab.ts
│   │   └── App.tsx
│   ├── package.json
│   └── vite.config.ts
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── routers/
│   │   │   └── transcription.py
│   │   ├── schemas/
│   │   │   └── tab.py
│   │   ├── pipeline/
│   │   │   ├── __init__.py
│   │   │   ├── preprocessing.py
│   │   │   ├── note_detection.py
│   │   │   ├── tempo_quantize.py
│   │   │   ├── string_assignment.py
│   │   │   ├── technique_detection.py
│   │   │   │   ├── heuristics.py
│   │   │   │   └── classifier.py
│   │   │   └── tab_formatter.py
│   │   └── workers/
│   │       └── transcribe.py
│   ├── tests/
│   │   ├── test_note_detection.py
│   │   ├── test_tempo_quantize.py
│   │   ├── test_string_assignment.py
│   │   ├── test_technique_detection.py
│   │   └── test_tab_formatter.py
│   ├── requirements.txt
│   └── Dockerfile
├── training/                       # Phase 2 (+ Phase 1 technique classifier)
│   ├── data/
│   │   ├── scrapers/
│   │   │   ├── ultimate_guitar.py
│   │   │   └── songsterr.py
│   │   ├── alignment/
│   │   │   └── align_audio_tab.py
│   │   ├── synthetic/
│   │   │   └── render_tab_to_audio.py
│   │   └── dataset.py
│   ├── technique_classifier/       # Phase 1 — small classical ML model
│   │   ├── features.py
│   │   ├── train.py
│   │   └── dataset_loader.py       # source TBD — not GuitarSet, see Step 5 note
│   ├── models/
│   │   ├── architecture.py
│   │   └── heads.py
│   ├── train.py
│   └── configs/
│       └── runpod.yaml
├── docs/
│   └── spec.md
├── AGENTS.md
└── README.md
```

---

## Implementation Order

Build in this exact order — each step is self-contained and testable.

### Step 1: Backend scaffolding
- FastAPI app with health check, Dockerfile
- Verify it starts with `uvicorn app.main:app`

### Step 2: Tab JSON schema
- Pydantic models: TabNote, TabBeat, TabBar, TabResponse, StatusResponse

### Step 3: API endpoints (stubs)
- POST /api/transcribe, GET /api/status/{id}, GET /api/result/{id}
- Return mock data, verify with curl

### Step 4: Frontend scaffolding
- Vite + React + TS scaffold, add Tailwind
- Components: FileUpload, ProgressBar, TabRenderer (placeholder), AudioPlayer (placeholder)
- useTranscription hook
- Verify: upload file → see mock result

### Step 5: Audio preprocessing module
- Resample, normalize, format conversion, validate against duration/size caps

### Step 6: Note detection (Basic Pitch wrapper)
- Return parsed note events

### Step 7: Tempo detection & quantization
- Beat-track for `bpm`, snap onsets to grid

### Step 8: String assignment (DP algorithm, joint chord assignment)
- Test with known sequences (C major scale → verify reasonable strings; C major chord → distinct strings)

### Step 9: Technique detection (heuristics first, classifier later)
- Heuristics: test with synthetic contours
- Classifier: separate track, trained offline on GuitarSet, swapped in via config once validated

### Step 10: Tab formatter
- Convert pipeline output → TabResponse JSON, using quantized onsets

### Step 11: Wire pipeline into API
- Replace mocks with real pipeline, background task with status updates, bounded concurrency
- Full end-to-end test

### Step 12: Frontend TabRenderer
- SVG tab with 6 lines, fret numbers, technique symbols
- ASCII export

### Step 13: Audio player + tab cursor sync
- Seek audio on note click

---

## Key Decisions

- Tab display: SVG-rendered + ASCII export, client-side from JSON
- ML inference: Server-side Python, bounded concurrency (CPU-bound Phase 1)
- Job processing: Async background tasks with polling, in-memory dict with TTL cleanup
- String assignment: DP heuristics with joint chord-group assignment (Phase 1), learned (Phase 2)
- Techniques: Heuristic detection ships first, small trained classifier (GuitarSet) supersedes it, heuristic kept as fallback (Phase 1); learned multi-task head (Phase 2)
- Tempo/quantization: librosa beat tracking + grid-snap (Phase 1)
- Training hardware: RunPod GPU pods (Phase 2); technique classifier trains locally, no RunPod needed
- Data alignment: Basic Pitch → sequence alignment → timestamped tabs

---

## Future Considerations (Not Phase 1)

- Live recording / real-time transcription
- Spotify/YouTube direct link input
- User accounts and saved transcriptions
- Guitar Pro / MusicXML export
- Model fine-tuning from user corrections
