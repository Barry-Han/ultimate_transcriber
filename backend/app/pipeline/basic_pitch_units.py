import numpy as np

# Basic Pitch's own constant (basic_pitch/constants.py) — its pitch_bend contour
# values are in raw CQT bin units, NOT semitones. 3 bins = 1 semitone.
CONTOURS_BINS_PER_SEMITONE = 3


def bins_to_semitones(contour: list) -> np.ndarray:
    return np.asarray(contour, dtype=float) / CONTOURS_BINS_PER_SEMITONE
