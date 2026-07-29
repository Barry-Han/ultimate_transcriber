import numpy as np

from app.pipeline.basic_pitch_units import CONTOURS_BINS_PER_SEMITONE
from app.pipeline.string_assignment import StringFretNote
from app.pipeline.technique_detection.heuristics import DEFAULT_CONTOUR_FRAME_RATE, detect_techniques

FRAME_RATE = DEFAULT_CONTOUR_FRAME_RATE


def _note(string, fret, onset, offset=None, contour=None):
    return StringFretNote(
        string=string,
        fret=fret,
        pitch_midi=40 + string + fret,  # arbitrary, not used by technique detection
        onset=onset,
        offset=offset if offset is not None else onset + 0.3,
        velocity=90,
        pitch_bend_contour=contour,
    )


def test_synthetic_bend_is_labelled_bend():
    # Basic Pitch's pitch_bend contour is in raw CQT bins, not semitones directly
    # (3 bins = 1 semitone) — construct the contour in bins to represent a real
    # 2-semitone bend, and verify the conversion resolves it correctly.
    contour = list(np.linspace(0, 2 * CONTOURS_BINS_PER_SEMITONE, 50))
    note = _note(string=1, fret=7, onset=0.0, contour=contour)

    [annotated] = detect_techniques([note])

    assert annotated.technique == "bend"
    assert annotated.bend_amount == 2.0


def test_synthetic_vibrato_is_labelled_vibrato_not_bend():
    # 6Hz oscillation over 1 second, sampled at Basic Pitch's contour frame rate, +-1.5 semitone depth.
    t = np.arange(0, 1.0, 1 / FRAME_RATE)
    contour = list(1.5 * np.sin(2 * np.pi * 6 * t))
    note = _note(string=1, fret=7, onset=0.0, contour=contour)

    [annotated] = detect_techniques([note])

    assert annotated.technique == "vibrato"


def test_small_fret_jump_same_string_is_hammer_on_or_pull_off():
    first = _note(string=3, fret=5, onset=0.0, offset=0.3)
    second_up = _note(string=3, fret=7, onset=0.31)  # +2 frets, ascending -> hammer-on
    second_down = _note(string=3, fret=3, onset=0.31)  # -2 frets, descending -> pull-off

    up_result = detect_techniques([first, second_up])
    assert up_result[1].technique == "hammer-on"

    down_result = detect_techniques([first, second_down])
    assert down_result[1].technique == "pull-off"


def test_large_fret_jump_with_ramp_is_slide():
    # Big monotonic ramp (in bins, per the note above) -> looks like a slide-in.
    ramp_contour = list(np.linspace(0, 3 * CONTOURS_BINS_PER_SEMITONE, 20))
    first = _note(string=2, fret=2, onset=0.0, offset=0.3)
    second = _note(string=2, fret=9, onset=0.31, contour=ramp_contour)  # +7 frets

    result = detect_techniques([first, second])

    assert result[1].technique == "slide"
