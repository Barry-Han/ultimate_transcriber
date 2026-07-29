import os
import tempfile
from dataclasses import dataclass
from typing import Optional

import numpy as np
import soundfile as sf
from basic_pitch.inference import predict


@dataclass
class DetectedNote:
    pitch_midi: int
    onset: float
    offset: float
    velocity: float
    pitch_bend_contour: Optional[list]


def detect_notes(audio: np.ndarray, sample_rate: int) -> list[DetectedNote]:
    """Run Spotify Basic Pitch on preprocessed audio, return detected note events."""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name
    try:
        sf.write(tmp_path, audio, sample_rate)
        _, _, note_events = predict(tmp_path)
    finally:
        os.remove(tmp_path)

    return [
        DetectedNote(
            pitch_midi=int(pitch),
            onset=float(onset),
            offset=float(offset),
            velocity=float(velocity),
            pitch_bend_contour=list(pitch_bend) if pitch_bend is not None else None,
        )
        for onset, offset, pitch, velocity, pitch_bend in note_events
    ]
