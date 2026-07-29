from app.pipeline.tab_formatter import format_tab
from app.pipeline.technique_detection.types import AnnotatedNote


def _note(string, fret, onset, offset):
    return AnnotatedNote(
        string=string,
        fret=fret,
        pitch_midi=40 + string + fret,
        onset=onset,
        offset=offset,
        velocity=90,
        technique=None,
        bend_amount=None,
    )


def test_sequential_notes_produce_correct_bar_beat_grouping():
    bpm = 120.0  # seconds_per_beat = 0.5
    notes = [
        _note(3, 2, onset=0.0, offset=0.4),
        _note(3, 4, onset=0.5, offset=0.9),
        _note(3, 5, onset=1.0, offset=1.4),
        _note(3, 7, onset=1.5, offset=1.9),
        _note(3, 9, onset=2.0, offset=2.4),  # beat 4 -> bar 1, position 0
    ]

    tab = format_tab(notes, bpm=bpm)

    assert len(tab.bars) == 2
    bar0, bar1 = tab.bars
    assert [b.position for b in bar0.beats] == [0.0, 1.0, 2.0, 3.0]
    assert [b.position for b in bar1.beats] == [0.0]
    assert bar0.beats[0].notes[0].fret == 2
    assert bar1.beats[0].notes[0].fret == 9


def test_chord_notes_sharing_onset_land_in_same_beat():
    bpm = 120.0
    notes = [
        _note(3, 2, onset=0.0, offset=0.4),
        _note(2, 3, onset=0.0, offset=0.4),
    ]

    tab = format_tab(notes, bpm=bpm)

    assert len(tab.bars) == 1
    assert len(tab.bars[0].beats) == 1
    assert len(tab.bars[0].beats[0].notes) == 2


def test_empty_notes_returns_empty_bars():
    tab = format_tab([], bpm=120.0)
    assert tab.bars == []
