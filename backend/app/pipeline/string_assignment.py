from dataclasses import dataclass
from typing import Optional

from app.pipeline.note_detection import DetectedNote

# String 1 = high e, string 6 = low E (standard tuning)
OPEN_STRING_MIDI = {1: 64, 2: 59, 3: 55, 4: 50, 5: 45, 6: 40}
MAX_FRET = 24
BEAM_WIDTH = 8
ONSET_GROUP_EPSILON = 1e-6
MAX_CANDIDATES_PER_GROUP = 20


@dataclass
class StringFretNote:
    string: int
    fret: int
    pitch_midi: int
    onset: float
    offset: float
    velocity: float
    pitch_bend_contour: Optional[list]


def valid_positions_for_pitch(pitch: int) -> list[tuple[int, int]]:
    positions = []
    for string, open_midi in OPEN_STRING_MIDI.items():
        fret = pitch - open_midi
        if 0 <= fret <= MAX_FRET:
            positions.append((string, fret))
    return positions


def _fret_cost(fret: int) -> float:
    cost = 0.0 if fret == 0 else 0.08 * fret
    if fret == 0:
        cost -= 0.5  # open string bonus
    if fret > 12:
        cost += 0.5 * (fret - 12) ** 2
    return cost


def _chord_cluster_cost(frets: list[int]) -> float:
    fretted = [f for f in frets if f > 0]
    if len(fretted) < 2:
        return 0.0
    span = max(fretted) - min(fretted)
    return 0.0 if span <= 5 else 0.5 * (span - 5) ** 2


def _transition_cost(last_fret: Optional[int], new_fret: int) -> float:
    if last_fret is None:
        return 0.0
    diff = abs(new_fret - last_fret)
    return 0.3 * diff + 0.05 * diff ** 2


def _position_cost(new_mean: Optional[float], last_mean: Optional[float]) -> float:
    if new_mean is None or last_mean is None:
        return 0.0
    return 0.15 * abs(new_mean - last_mean)


def _group_by_onset(notes: list[DetectedNote]) -> list[list[DetectedNote]]:
    groups: list[list[DetectedNote]] = []
    for note in sorted(notes, key=lambda n: n.onset):
        if groups and abs(groups[-1][0].onset - note.onset) <= ONSET_GROUP_EPSILON:
            groups[-1].append(note)
        else:
            groups.append([note])
    return groups


def _assign_group_recursive(group: list[DetectedNote], used_strings: frozenset):
    if not group:
        yield []
        return
    note = group[0]
    for string, fret in valid_positions_for_pitch(note.pitch_midi):
        if string in used_strings:
            continue
        for rest in _assign_group_recursive(group[1:], used_strings | {string}):
            yield [(note, string, fret)] + rest


def _group_candidates_sorted(group: list[DetectedNote]) -> list[tuple[list, float]]:
    candidates = []
    for assignment in _assign_group_recursive(group, frozenset()):
        frets = [fret for _, _, fret in assignment]
        intra_cost = sum(_fret_cost(f) for f in frets) + _chord_cluster_cost(frets)
        candidates.append((assignment, intra_cost))
    candidates.sort(key=lambda c: c[1])
    return candidates[:MAX_CANDIDATES_PER_GROUP]


@dataclass
class _BeamState:
    cost: float
    last_fret: dict
    last_mean: Optional[float]
    path: list


def assign_strings(notes: list[DetectedNote]) -> list[StringFretNote]:
    """Assign each note to a (string, fret) using a beam-search DP.

    Notes sharing an onset (a chord) are jointly assigned to distinct strings;
    the DP then picks the lowest-cost path across onset groups for overall
    neck-position smoothness.
    """
    playable_notes = [n for n in notes if valid_positions_for_pitch(n.pitch_midi)]
    if not playable_notes:
        return []

    groups = _group_by_onset(playable_notes)
    beam = [_BeamState(cost=0.0, last_fret={}, last_mean=None, path=[])]

    for group in groups:
        candidates = _group_candidates_sorted(group)
        new_beam = []
        for state in beam:
            for assignment, intra_cost in candidates:
                trans_cost = sum(
                    _transition_cost(state.last_fret.get(string), fret) for _, string, fret in assignment
                )
                frets = [fret for _, _, fret in assignment]
                fretted = [f for f in frets if f > 0]
                new_mean = (sum(fretted) / len(fretted)) if fretted else state.last_mean
                pos_cost = _position_cost(new_mean, state.last_mean)

                new_last_fret = dict(state.last_fret)
                for _, string, fret in assignment:
                    new_last_fret[string] = fret

                new_beam.append(
                    _BeamState(
                        cost=state.cost + intra_cost + trans_cost + pos_cost,
                        last_fret=new_last_fret,
                        last_mean=new_mean,
                        path=state.path + [assignment],
                    )
                )
        new_beam.sort(key=lambda s: s.cost)
        beam = new_beam[:BEAM_WIDTH]

    best = min(beam, key=lambda s: s.cost)

    result = [
        StringFretNote(
            string=string,
            fret=fret,
            pitch_midi=note.pitch_midi,
            onset=note.onset,
            offset=note.offset,
            velocity=note.velocity,
            pitch_bend_contour=note.pitch_bend_contour,
        )
        for assignment in best.path
        for note, string, fret in assignment
    ]
    result.sort(key=lambda n: n.onset)
    return result
