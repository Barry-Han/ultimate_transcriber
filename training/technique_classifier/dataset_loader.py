"""Walks the downloaded SynthTab dev set and yields raw per-note ground-truth
records, ready for feature extraction in features.py.

Layout discovered by inspection (see conversation/spec notes, not SynthTab's
own docs, which don't spell this out):
- `jams/<song_name>/*.jams` — one file per song, 7 annotations: 6 `note_tab`
  (one per string, `sandbox.string_index` 1-6, ticks at 960/quarter-note) +
  1 `tempo`.
- `<timbre_category>/<timbre_variant>/<song_name>/<song_name>/` — a nested
  (duplicated-name) folder containing the rendered audio and, critically,
  `*_string_{n}_pitch.pkl`: a list of per-note pitch contours (Hz, one array
  per note event on that string) already aligned to the JAMS notes for that
  string, with a single throwaway entry prepended for the silence before the
  first note. So pkl[i+1] <-> jams note_tab data[i].
- Coverage is NOT a full cross product: each timbre variant folder only
  contains a subset of the 168 songs (SynthTab randomly sampled renders per
  the paper). `song_name` is the stable join key across all of it.
"""
import glob
import json
import os
import pickle
from dataclasses import dataclass
from typing import Optional

SYNTHTAB_ROOT = os.path.join(
    os.path.dirname(__file__), "..", "data", "synthtab_dev", "extracted", "SynthTab_Dev"
)
TIMBRE_CATEGORIES = ["electric_clean", "electric_muted", "electric_distortion_di", "acoustic"]
TICKS_PER_QUARTER_NOTE = 960


@dataclass
class RawNote:
    string: int
    open_tuning_midi: int
    fret: int
    velocity: int
    onset_seconds: float
    offset_seconds: float
    pitch_contour_hz: Optional[list]
    value: dict  # raw JAMS note_tab value dict — carries hammer/slide/vibrato/bend flags


def _iter_song_variant_dirs():
    for category in TIMBRE_CATEGORIES:
        category_dir = os.path.join(SYNTHTAB_ROOT, category)
        if not os.path.isdir(category_dir):
            continue
        for variant_name in sorted(os.listdir(category_dir)):
            variant_dir = os.path.join(category_dir, variant_name)
            if not os.path.isdir(variant_dir):
                continue
            for song_name in sorted(os.listdir(variant_dir)):
                song_dir = os.path.join(variant_dir, song_name)
                inner_dir = os.path.join(song_dir, song_name)
                if os.path.isdir(inner_dir):
                    yield song_name, variant_name, inner_dir


def _load_jams(song_name: str) -> Optional[dict]:
    matches = glob.glob(os.path.join(SYNTHTAB_ROOT, "jams", song_name, "*.jams"))
    if not matches:
        return None
    with open(matches[0]) as f:
        return json.load(f)


def _load_pitch_pkl(inner_dir: str, string_index: int) -> Optional[list]:
    matches = glob.glob(os.path.join(inner_dir, f"*_string_{string_index}_pitch.pkl"))
    if not matches:
        return None
    with open(matches[0], "rb") as f:
        return pickle.load(f)


def iter_raw_notes():
    """Yields (song_name, timbre_variant, string_index, list[RawNote in onset order])
    — one group per string per (song, timbre) render, so callers can look at
    the previous note on the same string for transition features."""
    for song_name, variant_name, inner_dir in _iter_song_variant_dirs():
        jams_data = _load_jams(song_name)
        if jams_data is None:
            continue

        tempo_ann = next((a for a in jams_data["annotations"] if a["namespace"] == "tempo"), None)
        if not tempo_ann or not tempo_ann["data"]:
            continue
        bpm = tempo_ann["data"][0]["value"]
        seconds_per_tick = 60.0 / bpm / TICKS_PER_QUARTER_NOTE

        for ann in jams_data["annotations"]:
            if ann["namespace"] != "note_tab":
                continue
            string_index = ann["sandbox"]["string_index"]
            open_tuning = ann["sandbox"]["open_tuning"]

            pkl = _load_pitch_pkl(inner_dir, string_index)
            if pkl is None or len(pkl) != len(ann["data"]) + 1:
                continue  # skip renders where the pkl<->jams alignment assumption doesn't hold

            notes = []
            for i, note in enumerate(ann["data"]):
                onset = note["time"] * seconds_per_tick
                offset = onset + note["duration"] * seconds_per_tick
                notes.append(
                    RawNote(
                        string=string_index,
                        open_tuning_midi=open_tuning,
                        fret=note["value"]["fret"],
                        velocity=note["value"].get("velocity", 95),
                        onset_seconds=onset,
                        offset_seconds=offset,
                        pitch_contour_hz=pkl[i + 1],
                        value=note["value"],
                    )
                )

            if notes:
                yield song_name, variant_name, string_index, notes
