import io

import guitarpro as gp

from app.pipeline.gp5_export import export_gp5_bytes
from app.schemas.tab import TabBar, TabBeat, TabNote, TabResponse


def _tab_with(*notes_per_beat, bpm=120.0):
    beats = [TabBeat(position=i * 1.0, notes=[n]) for i, n in enumerate(notes_per_beat)]
    return TabResponse(bpm=bpm, tuning=["E4", "B3", "G3", "D3", "A2", "E2"], bars=[TabBar(time_signature="4/4", beats=beats)])


def test_round_trips_tempo_tuning_and_techniques():
    tab = _tab_with(
        TabNote(string=1, fret=7, technique="bend", bend_amount=2, duration=1.0),
        TabNote(string=2, fret=5, technique="vibrato", bend_amount=None, duration=1.0),
        TabNote(string=3, fret=3, technique="hammer-on", bend_amount=None, duration=1.0),
        bpm=103.36,
    )

    gp5_bytes = export_gp5_bytes(tab)
    # GP5 binary format: 1-byte length prefix + "FICHIER GUITAR PRO v5.10" version string
    assert b"FICHIER GUITAR PRO" in gp5_bytes[:30]

    parsed = gp.parse(io.BytesIO(gp5_bytes))
    assert parsed.tempo == 103
    assert [(s.number, s.value) for s in parsed.tracks[0].strings] == [
        (1, 64), (2, 59), (3, 55), (4, 50), (5, 45), (6, 40),
    ]

    all_notes = [n for m in parsed.tracks[0].measures for v in m.voices for b in v.beats for n in b.notes]
    assert len(all_notes) == 3

    bend_note = next(n for n in all_notes if n.string == 1)
    assert bend_note.value == 7
    assert bend_note.effect.bend is not None
    assert bend_note.effect.bend.points[-1].value == 2

    vibrato_note = next(n for n in all_notes if n.string == 2)
    assert vibrato_note.effect.vibrato is True

    hammer_note = next(n for n in all_notes if n.string == 3)
    assert hammer_note.effect.hammer is True


def test_empty_tab_produces_valid_file():
    tab = TabResponse(bpm=120, tuning=["E4", "B3", "G3", "D3", "A2", "E2"], bars=[])
    gp5_bytes = export_gp5_bytes(tab)
    parsed = gp.parse(io.BytesIO(gp5_bytes))
    assert parsed.tempo == 120
    assert parsed.tracks[0].measures == []
