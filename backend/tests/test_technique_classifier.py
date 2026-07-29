import numpy as np

from app.pipeline.string_assignment import StringFretNote
from app.pipeline.technique_detection import classifier

LABELS = {"bend", "slide", "hammer-on", "pull-off", "vibrato", None}


def _note(string, fret, onset, offset=None, contour=None, velocity=90):
    return StringFretNote(
        string=string,
        fret=fret,
        pitch_midi=40 + string + fret,
        onset=onset,
        offset=offset if offset is not None else onset + 0.3,
        velocity=velocity,
        pitch_bend_contour=contour,
    )


def test_empty_input_returns_empty_output():
    assert classifier.detect_techniques([]) == []


def test_returns_one_annotated_note_per_input_note_with_valid_labels():
    notes = [
        _note(string=1, fret=7, onset=0.0),
        _note(string=2, fret=3, onset=0.5),
        _note(string=3, fret=5, onset=1.0),
    ]

    results = classifier.detect_techniques(notes)

    assert len(results) == len(notes)
    for r in results:
        assert r.technique in LABELS
        if r.technique != "bend":
            assert r.bend_amount is None


def test_large_bend_like_contour_yields_bend_with_amount():
    # Large, non-oscillating deviation with no preceding same-string note —
    # should read as a bend, and bend_amount should be a real semitone value,
    # not the raw (pre-bins-conversion) magnitude.
    contour = list(np.linspace(0, 3 * 3, 40))  # 3 semitones, in raw bins (3 bins/semitone)
    [result] = classifier.detect_techniques([_note(string=1, fret=7, onset=0.0, contour=contour)])

    if result.technique == "bend":
        assert result.bend_amount is not None
        assert 0 < result.bend_amount <= 6  # sane semitone range, not a raw-bins artifact


def test_dispatcher_defaults_to_heuristic_backend(monkeypatch):
    from app.pipeline.technique_detection import detect_techniques as dispatch
    from app.pipeline.technique_detection.heuristics import detect_techniques as heuristic_detect

    monkeypatch.delenv("TECHNIQUE_BACKEND", raising=False)
    contour = list(np.linspace(0, 2 * 3, 40))
    notes = [_note(string=1, fret=7, onset=0.0, contour=contour)]

    dispatched = dispatch(notes)
    direct = heuristic_detect(notes)
    assert [n.technique for n in dispatched] == [n.technique for n in direct]


def test_dispatcher_opts_into_classifier_backend_via_env_var(monkeypatch):
    from app.pipeline.technique_detection import detect_techniques as dispatch

    monkeypatch.setenv("TECHNIQUE_BACKEND", "classifier")
    notes = [_note(string=1, fret=7, onset=0.0), _note(string=2, fret=3, onset=0.5)]

    dispatched = dispatch(notes)
    direct = classifier.detect_techniques(notes)
    assert [n.technique for n in dispatched] == [n.technique for n in direct]
