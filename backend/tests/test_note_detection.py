import numpy as np

from app.pipeline.note_detection import detect_notes

SAMPLE_RATE = 22050

# C major chord: C4, E4, G4
_CHORD_FREQS = [261.63, 329.63, 392.00]


def _synth_chord(duration_seconds: float = 2.0) -> np.ndarray:
    t = np.linspace(0, duration_seconds, int(SAMPLE_RATE * duration_seconds), endpoint=False)
    y = sum(np.sin(2 * np.pi * f * t) for f in _CHORD_FREQS)
    return (0.3 * y / len(_CHORD_FREQS)).astype(np.float32)


def test_chord_yields_multiple_notes_with_sensible_timestamps():
    audio = _synth_chord()

    notes = detect_notes(audio, SAMPLE_RATE)

    assert len(notes) >= 2
    for note in notes:
        assert 0 <= note.onset < note.offset <= 2.5
        assert 0 <= note.pitch_midi <= 127
