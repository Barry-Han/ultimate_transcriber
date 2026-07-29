"""Per-note feature extraction + ground-truth label derivation from SynthTab's
raw JAMS/pitch-contour data (see dataset_loader.py).

Mirrors the feature set from the design spec: fret-distance to the previous
same-string note, inter-onset gap, pitch-contour shape (ramp vs step),
contour deviation magnitude, cyclic-modulation frequency. The classifier
predicts only the technique *class* — bend amount is still computed
separately (heuristics.py's contour-deviation logic), same as the heuristic
backend.

The numeric formulas (ramp_score, vibrato_frequency_hz, contour deviation)
live in the backend (app/pipeline/technique_detection/contour_features.py)
and are imported here, so training and production inference can't drift out
of sync with each other. Only the Hz-based SynthTab-specific pitch
conversion is defined locally.
"""
import os
import sys
from typing import Optional

import numpy as np

_BACKEND_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from app.pipeline.technique_detection.contour_features import (  # noqa: E402
    contour_deviation_semitones,
    ramp_score,
    vibrato_frequency_hz,
)
from training.technique_classifier.dataset_loader import RawNote  # noqa: E402

LABELS = ["none", "bend", "slide", "hammer-on", "pull-off", "vibrato"]
NO_PREVIOUS_GAP_SECONDS = 10.0  # sentinel for "no previous note on this string"


def _note_midi_pitch(note: RawNote) -> int:
    return note.open_tuning_midi + note.fret


def _contour_semitones(note: RawNote) -> np.ndarray:
    """SynthTab's ground-truth pitch traces are in Hz — convert to semitone
    deviation from the note's nominal pitch, same target unit contour_features.py
    expects (production converts from bins instead, see basic_pitch_units.py)."""
    if note.pitch_contour_hz is None or len(note.pitch_contour_hz) == 0:
        return np.array([])
    freqs = np.clip(np.asarray(note.pitch_contour_hz, dtype=float), 1e-6, None)
    ref_hz = 440.0 * 2 ** ((_note_midi_pitch(note) - 69) / 12)
    return 12 * np.log2(freqs / ref_hz)


def extract_features(note: RawNote, previous: Optional[RawNote]) -> dict:
    contour = _contour_semitones(note)
    duration = note.offset_seconds - note.onset_seconds

    fret_distance = note.fret - previous.fret if previous is not None else 0
    inter_onset_gap = note.onset_seconds - previous.offset_seconds if previous is not None else NO_PREVIOUS_GAP_SECONDS

    return {
        "fret_distance": fret_distance,
        "inter_onset_gap": inter_onset_gap,
        "contour_deviation_semitones": contour_deviation_semitones(contour),
        "ramp_score": ramp_score(contour),
        "vibrato_frequency_hz": vibrato_frequency_hz(contour, duration),
        "duration_seconds": duration,
        "velocity": note.velocity,
        "has_previous_note": previous is not None,
    }


def derive_label(note: RawNote, previous: Optional[RawNote]) -> str:
    value = note.value
    if value.get("hammer"):
        fret_distance = note.fret - previous.fret if previous is not None else 0
        return "pull-off" if fret_distance < 0 else "hammer-on"
    if value.get("slide"):
        return "slide"
    if value.get("bend"):
        return "bend"
    if value.get("vibrato"):
        return "vibrato"
    return "none"
