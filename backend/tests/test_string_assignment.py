from app.pipeline.note_detection import DetectedNote
from app.pipeline.string_assignment import assign_strings


def _note(pitch, onset, offset=None, velocity=90):
    return DetectedNote(
        pitch_midi=pitch,
        onset=onset,
        offset=offset if offset is not None else onset + 0.4,
        velocity=velocity,
        pitch_bend_contour=None,
    )


def test_c_major_chord_uses_distinct_strings_at_reasonable_position():
    notes = [_note(60, 0.0), _note(64, 0.0), _note(67, 0.0)]

    assigned = assign_strings(notes)

    assert len(assigned) == 3
    strings_used = [n.string for n in assigned]
    assert len(set(strings_used)) == 3
    for n in assigned:
        assert 0 <= n.fret <= 12


def test_c_major_scale_has_smooth_fret_transitions():
    scale_pitches = [60, 62, 64, 65, 67, 69, 71, 72]
    notes = [_note(p, onset=i * 0.5) for i, p in enumerate(scale_pitches)]

    assigned = assign_strings(notes)

    assert len(assigned) == len(scale_pitches)
    assigned.sort(key=lambda n: n.onset)
    frets = [n.fret for n in assigned]
    assert max(frets) <= 12
    max_jump = max(abs(frets[i + 1] - frets[i]) for i in range(len(frets) - 1))
    assert max_jump <= 7


def test_four_note_chord_uses_four_distinct_strings():
    notes = [_note(p, 0.0) for p in (55, 59, 62, 65)]

    assigned = assign_strings(notes)

    assert len(assigned) == 4
    strings_used = [n.string for n in assigned]
    assert len(set(strings_used)) == 4
