from typing import Optional

import numpy as np

from app.pipeline.basic_pitch_units import bins_to_semitones
from app.pipeline.string_assignment import StringFretNote
from app.pipeline.technique_detection.types import AnnotatedNote

# Basic Pitch's internal frame rate (22050 Hz audio / 256-sample hop).
DEFAULT_CONTOUR_FRAME_RATE = 22050 / 256

VIBRATO_MIN_HZ = 5.0
VIBRATO_MAX_HZ = 8.0
BEND_SEMITONE_THRESHOLD = 1.0
MAX_TRANSITION_GAP_SECONDS = 0.3
SMALL_FRET_JUMP_MAX = 2  # unambiguously hammer-on/pull-off
LARGE_FRET_JUMP_MIN = 5  # unambiguously slide
RAMP_WINDOW_FRACTION = 3  # look at the first third of the contour for a ramp-in


def _max_bend_deviation(contour: list) -> float:
    if not contour:
        return 0.0
    return float(np.max(np.abs(bins_to_semitones(contour))))


def _is_vibrato(contour: list, frame_rate: float = DEFAULT_CONTOUR_FRAME_RATE) -> bool:
    # Bins-vs-semitones scaling doesn't matter here — this only measures the
    # oscillation *rate* (zero-crossing frequency), not amplitude.
    if not contour or len(contour) < 4:
        return False
    arr = np.asarray(contour, dtype=float)
    centered = arr - arr.mean()
    if np.allclose(centered, 0):
        return False
    signs = np.sign(centered)
    signs[signs == 0] = 1
    crossings = int(np.sum(signs[:-1] != signs[1:]))
    duration = len(contour) / frame_rate
    if duration <= 0:
        return False
    freq = (crossings / 2) / duration
    return VIBRATO_MIN_HZ <= freq <= VIBRATO_MAX_HZ


def _is_ramping_contour(contour: Optional[list]) -> bool:
    if not contour or len(contour) < 3:
        return False
    arr = bins_to_semitones(contour)
    window = arr[: max(3, len(arr) // RAMP_WINDOW_FRACTION)]
    diffs = np.diff(window)
    monotonic = np.all(diffs >= -1e-9) or np.all(diffs <= 1e-9)
    return monotonic and (window.max() - window.min()) > 0.5


def _classify_transition(prev: StringFretNote, current: StringFretNote) -> Optional[str]:
    """Slide/hammer-on/pull-off describe how `current` was reached from `prev`."""
    if current.string != prev.string:
        return None
    gap = current.onset - prev.offset
    if gap > MAX_TRANSITION_GAP_SECONDS:
        return None
    fret_diff = current.fret - prev.fret
    if fret_diff == 0:
        return None

    abs_diff = abs(fret_diff)
    if abs_diff <= SMALL_FRET_JUMP_MAX:
        is_slide = False
    elif abs_diff >= LARGE_FRET_JUMP_MIN:
        is_slide = True
    else:
        # Ambiguous 3-4 fret zone: fall back to contour shape.
        is_slide = _is_ramping_contour(current.pitch_bend_contour)

    if is_slide:
        return "slide"
    return "hammer-on" if fret_diff > 0 else "pull-off"


def detect_techniques(notes: list[StringFretNote]) -> list[AnnotatedNote]:
    """Heuristic technique backend (fallback — see technique_detection/classifier.py
    for the trained backend that supersedes this once ready)."""
    notes_sorted = sorted(notes, key=lambda n: n.onset)
    last_note_per_string: dict[int, StringFretNote] = {}
    results = []

    for note in notes_sorted:
        contour = note.pitch_bend_contour
        technique: Optional[str] = None
        bend_amount: Optional[float] = None

        # Vibrato always takes priority: a genuinely oscillating contour isn't a bend.
        if contour and _is_vibrato(contour):
            technique = "vibrato"

        # A same-string transition (slide/hammer-on/pull-off) explains movement between
        # two note events; check it before falling back to a single-note bend call, since
        # a slide's glide-in can otherwise look like a large bend on the arriving note.
        if technique is None:
            prev = last_note_per_string.get(note.string)
            if prev is not None:
                technique = _classify_transition(prev, note)

        if technique is None and contour:
            deviation = _max_bend_deviation(contour)
            if deviation > BEND_SEMITONE_THRESHOLD:
                technique = "bend"
                bend_amount = deviation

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
        last_note_per_string[note.string] = note

    return results
