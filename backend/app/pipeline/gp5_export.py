import io

import guitarpro as gp

from app.pipeline.string_assignment import OPEN_STRING_MIDI
from app.schemas.tab import TabNote, TabResponse

TICKS_PER_QUARTER_NOTE = 960
BEATS_PER_BAR = 4
FIRST_MEASURE_START = 960  # GP's binary format quirk: measure 1 starts at tick 960, not 0

# (beats, Duration) — durations round to the nearest of these. Our notes are
# already quantized to a 16th-note grid, so this covers the common cases;
# anything spanning multiple slots without a re-onset (a long sustain) just
# rounds to the closest single note value rather than being split into ties.
_DURATION_TABLE = [
    (4.0, gp.Duration(value=1)),
    (3.0, gp.Duration(value=2, isDotted=True)),
    (2.0, gp.Duration(value=2)),
    (1.5, gp.Duration(value=4, isDotted=True)),
    (1.0, gp.Duration(value=4)),
    (0.75, gp.Duration(value=8, isDotted=True)),
    (0.5, gp.Duration(value=8)),
    (0.25, gp.Duration(value=16)),
]


def _duration_for_beats(beats: float) -> gp.Duration:
    closest = min(_DURATION_TABLE, key=lambda entry: abs(entry[0] - beats))
    return closest[1]


def _apply_technique(effect: gp.NoteEffect, note: TabNote) -> None:
    if note.technique == "bend":
        amount = note.bend_amount if note.bend_amount is not None else 1.0
        effect.bend = gp.BendEffect(
            type=gp.BendType.bend,
            points=[
                gp.BendPoint(position=0, value=0),
                gp.BendPoint(position=6, value=round(amount)),
                gp.BendPoint(position=12, value=round(amount)),
            ],
        )
    elif note.technique == "slide":
        effect.slides = [gp.SlideType.shiftSlideTo]
    elif note.technique in ("hammer-on", "pull-off"):
        # GP's binary format doesn't distinguish hammer-on from pull-off at
        # the note-effect level either — both are just `hammer = True`.
        effect.hammer = True
    elif note.technique == "vibrato":
        effect.vibrato = True


def build_song(tab: TabResponse) -> gp.Song:
    song = gp.Song(tempo=round(tab.bpm))
    track = gp.Track(song, name="Guitar")
    track.strings = [gp.GuitarString(number=i, value=OPEN_STRING_MIDI[i]) for i in range(1, 7)]

    measures = []
    for bar_index, bar in enumerate(tab.bars):
        header = gp.MeasureHeader(
            number=bar_index + 1,
            start=FIRST_MEASURE_START + bar_index * BEATS_PER_BAR * TICKS_PER_QUARTER_NOTE,
            timeSignature=gp.TimeSignature(numerator=BEATS_PER_BAR, denominator=gp.Duration(value=4)),
        )
        song.measureHeaders.append(header)

        measure = gp.Measure(track, header)
        voice = measure.voices[0]

        for beat_data in bar.beats:
            tick = header.start + round(beat_data.position * TICKS_PER_QUARTER_NOTE)
            duration = _duration_for_beats(max((n.duration for n in beat_data.notes), default=0.25))
            beat = gp.Beat(voice, duration=duration, start=tick, status=gp.BeatStatus.normal)

            for note_data in beat_data.notes:
                effect = gp.NoteEffect()
                _apply_technique(effect, note_data)
                note = gp.Note(
                    beat,
                    value=note_data.fret,
                    string=note_data.string,
                    type=gp.NoteType.normal,
                    effect=effect,
                )
                beat.notes.append(note)

            voice.beats.append(beat)

        measures.append(measure)

    track.measures = measures
    song.tracks = [track]
    return song


def export_gp5_bytes(tab: TabResponse) -> bytes:
    song = build_song(tab)
    buf = io.BytesIO()
    gp.write(song, buf, version=(5, 1, 0))
    return buf.getvalue()
