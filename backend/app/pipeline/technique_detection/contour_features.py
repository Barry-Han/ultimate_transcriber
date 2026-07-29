"""Pure numeric feature helpers shared by the production classifier
(technique_detection/classifier.py) and the offline trainer
(training/technique_classifier/features.py), so the two don't drift out of
sync with each other.

All functions here expect the contour already converted to semitone
deviation from the note's nominal pitch — callers are responsible for that
conversion, since the two data sources start in different units (Basic
Pitch's contour is in CQT bins, see basic_pitch_units.py; SynthTab's ground
truth pitch traces are in Hz).
"""
import numpy as np


def ramp_score(contour_semitones: np.ndarray) -> float:
    """~1.0 for a smooth monotonic ramp, ~0.0 for a flat or noisy/discontinuous contour."""
    if len(contour_semitones) < 3 or np.std(contour_semitones) == 0:
        return 0.0
    idx = np.arange(len(contour_semitones))
    corr = np.corrcoef(idx, contour_semitones)[0, 1]
    return abs(corr) if np.isfinite(corr) else 0.0


def vibrato_frequency_hz(contour_semitones: np.ndarray, duration_seconds: float) -> float:
    if len(contour_semitones) < 4 or duration_seconds <= 0:
        return 0.0
    centered = contour_semitones - contour_semitones.mean()
    if np.allclose(centered, 0):
        return 0.0
    signs = np.sign(centered)
    signs[signs == 0] = 1
    crossings = int(np.sum(signs[:-1] != signs[1:]))
    return (crossings / 2) / duration_seconds


def contour_deviation_semitones(contour_semitones: np.ndarray) -> float:
    if len(contour_semitones) == 0:
        return 0.0
    return float(np.max(np.abs(contour_semitones)))
