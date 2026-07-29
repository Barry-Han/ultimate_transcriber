from dataclasses import replace

import librosa
import numpy as np

from app.pipeline.note_detection import DetectedNote

DEFAULT_SUBDIVISIONS_PER_BEAT = 4  # 16th notes, assuming a quarter-note beat
FALLBACK_BPM = 120.0  # librosa returns 0 when it can't find a rhythmic pulse (e.g. a sustained chord)


def detect_tempo(audio: np.ndarray, sample_rate: int) -> float:
    tempo, _ = librosa.beat.beat_track(y=audio, sr=sample_rate)
    if isinstance(tempo, np.ndarray):
        tempo = tempo.item() if tempo.size == 1 else float(np.mean(tempo))
    tempo = float(tempo)
    return tempo if tempo > 0 else FALLBACK_BPM


def quantize_time(t: float, bpm: float, subdivisions_per_beat: int = DEFAULT_SUBDIVISIONS_PER_BEAT) -> float:
    grid = 60.0 / bpm / subdivisions_per_beat
    return round(t / grid) * grid


def quantize_notes(
    notes: list[DetectedNote],
    bpm: float,
    subdivisions_per_beat: int = DEFAULT_SUBDIVISIONS_PER_BEAT,
) -> list[DetectedNote]:
    grid = 60.0 / bpm / subdivisions_per_beat
    quantized = []
    for note in notes:
        onset_q = quantize_time(note.onset, bpm, subdivisions_per_beat)
        offset_q = quantize_time(note.offset, bpm, subdivisions_per_beat)
        if offset_q <= onset_q:
            offset_q = onset_q + grid
        quantized.append(replace(note, onset=onset_q, offset=offset_q))
    return quantized
