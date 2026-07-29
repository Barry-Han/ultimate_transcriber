"""Trained technique classifier — supersedes heuristics.py as the default
backend once validated (config-selected, see technique_detection/__init__.py).
Heuristic code stays in the codebase as a fallback, not deleted.

Trained on SynthTab (training/technique_classifier/train.py). Only predicts
the technique *class* — bend amount is still computed via heuristics.py's
contour-deviation logic, same as the heuristic backend.
"""
import os
from typing import Optional

import joblib
import numpy as np

from app.pipeline.basic_pitch_units import bins_to_semitones
from app.pipeline.string_assignment import StringFretNote
from app.pipeline.technique_detection.contour_features import (
    contour_deviation_semitones,
    ramp_score,
    vibrato_frequency_hz,
)
from app.pipeline.technique_detection.heuristics import _max_bend_deviation
from app.pipeline.technique_detection.types import AnnotatedNote

MODEL_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "..", "training", "technique_classifier", "model.joblib"
)
NO_PREVIOUS_GAP_SECONDS = 10.0  # must match training/technique_classifier/features.py

_model_bundle: Optional[dict] = None


class ModelNotAvailableError(Exception):
    pass


def _load_model() -> dict:
    global _model_bundle
    if _model_bundle is None:
        if not os.path.exists(MODEL_PATH):
            raise ModelNotAvailableError(
                f"No trained model at {MODEL_PATH} — run training/technique_classifier/train.py first, "
                "or use the heuristic backend."
            )
        _model_bundle = joblib.load(MODEL_PATH)
    return _model_bundle


def _feature_row(note: StringFretNote, previous: Optional[StringFretNote], feature_names: list[str]) -> list[float]:
    contour = bins_to_semitones(note.pitch_bend_contour) if note.pitch_bend_contour else np.array([])
    duration = note.offset - note.onset

    fret_distance = note.fret - previous.fret if previous is not None else 0
    inter_onset_gap = note.onset - previous.offset if previous is not None else NO_PREVIOUS_GAP_SECONDS

    values = {
        "fret_distance": fret_distance,
        "inter_onset_gap": inter_onset_gap,
        "contour_deviation_semitones": contour_deviation_semitones(contour),
        "ramp_score": ramp_score(contour),
        "vibrato_frequency_hz": vibrato_frequency_hz(contour, duration),
        "duration_seconds": duration,
        "velocity": note.velocity,
        "has_previous_note": previous is not None,
    }
    return [values[name] for name in feature_names]


def detect_techniques(notes: list[StringFretNote]) -> list[AnnotatedNote]:
    bundle = _load_model()
    model = bundle["model"]
    feature_names = bundle["feature_names"]

    notes_sorted = sorted(notes, key=lambda n: n.onset)
    last_note_per_string: dict[int, StringFretNote] = {}

    rows = []
    for note in notes_sorted:
        previous = last_note_per_string.get(note.string)
        rows.append(_feature_row(note, previous, feature_names))
        last_note_per_string[note.string] = note

    predictions = model.predict(np.array(rows, dtype=float)) if rows else []

    results = []
    for note, predicted in zip(notes_sorted, predictions):
        technique = None if predicted == "none" else str(predicted)
        bend_amount = _max_bend_deviation(note.pitch_bend_contour) if technique == "bend" else None
        results.append(
            AnnotatedNote(
                string=note.string,
                fret=note.fret,
                pitch_midi=note.pitch_midi,
                onset=note.onset,
                offset=note.offset,
                velocity=note.velocity,
                technique=technique,
                bend_amount=bend_amount,
            )
        )
    return results
