import librosa
import numpy as np

from app.pipeline.note_detection import DetectedNote
from app.pipeline.tempo_quantize import detect_tempo, quantize_notes

SAMPLE_RATE = 22050


def test_detect_tempo_matches_known_click_track():
    true_bpm = 120.0
    beat_interval = 60.0 / true_bpm
    duration = 8.0
    click_times = np.arange(0, duration, beat_interval)
    audio = librosa.clicks(times=click_times, sr=SAMPLE_RATE, length=int(duration * SAMPLE_RATE))

    detected_bpm = detect_tempo(audio.astype(np.float32), SAMPLE_RATE)

    # Beat trackers can lock onto a half/double-tempo multiple of the true bpm.
    candidates = [true_bpm, true_bpm / 2, true_bpm * 2]
    assert min(abs(detected_bpm - c) for c in candidates) < 5.0


def test_quantize_notes_snaps_jittered_onsets_to_grid():
    bpm = 120.0
    grid = 60.0 / bpm / 4  # 0.125s per 16th note

    notes = [
        DetectedNote(pitch_midi=60, onset=0.13, offset=0.24, velocity=90, pitch_bend_contour=None),
        DetectedNote(pitch_midi=64, onset=0.26, offset=0.49, velocity=90, pitch_bend_contour=None),
    ]

    quantized = quantize_notes(notes, bpm)

    assert abs(quantized[0].onset - grid) < 1e-9
    assert abs(quantized[0].offset - 2 * grid) < 1e-9
    assert abs(quantized[1].onset - 2 * grid) < 1e-9
    assert abs(quantized[1].offset - 4 * grid) < 1e-9
    for note in quantized:
        assert note.offset > note.onset
