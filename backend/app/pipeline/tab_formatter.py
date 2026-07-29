from app.pipeline.technique_detection.types import AnnotatedNote
from app.schemas.tab import TabBar, TabBeat, TabNote, TabResponse

STANDARD_TUNING = ["E4", "B3", "G3", "D3", "A2", "E2"]
BEATS_PER_BAR = 4
_ROUND_DECIMALS = 6


def format_tab(
    notes: list[AnnotatedNote],
    bpm: float,
    tuning: list[str] = STANDARD_TUNING,
    time_signature: str = "4/4",
    beats_per_bar: int = BEATS_PER_BAR,
) -> TabResponse:
    """Group annotated notes into bars/beats (by their already-quantized onsets) and
    convert into the Tab JSON response format."""
    if not notes:
        return TabResponse(bpm=bpm, tuning=tuning, bars=[])

    seconds_per_beat = 60.0 / bpm

    bars: dict[int, dict[float, list[TabNote]]] = {}
    for note in notes:
        beat_pos = round(note.onset / seconds_per_beat, _ROUND_DECIMALS)
        bar_index = int(beat_pos // beats_per_bar)
        position_in_bar = round(beat_pos - bar_index * beats_per_bar, _ROUND_DECIMALS)

        tab_note = TabNote(
            string=note.string,
            fret=note.fret,
            technique=note.technique,
            duration=max((note.offset - note.onset) / seconds_per_beat, 1e-3),
            bend_amount=note.bend_amount,
        )
        bars.setdefault(bar_index, {}).setdefault(position_in_bar, []).append(tab_note)

    tab_bars = [
        TabBar(
            time_signature=time_signature,
            beats=[TabBeat(position=pos, notes=bars[bar_index][pos]) for pos in sorted(bars[bar_index])],
        )
        for bar_index in sorted(bars)
    ]

    return TabResponse(bpm=bpm, tuning=tuning, bars=tab_bars)
