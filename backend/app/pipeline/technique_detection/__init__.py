"""Config-selected technique detection backend.

Set TECHNIQUE_BACKEND=classifier to opt into the trained classifier
(classifier.py). Defaults to the heuristic (heuristics.py) — the classifier
scores well on held-out SynthTab data (macro F1 0.79) but a real-recording
spot check found it predicts zero techniques on a clip the heuristic
correctly flags 12 on, most likely a domain gap between SynthTab's clean
synthetic contours and real Basic-Pitch-derived contours from actual audio.
Not defaulted to until that gap gets investigated with real-recording
validation data, not just held-out synthetic data.
"""
import os

from app.pipeline.string_assignment import StringFretNote
from app.pipeline.technique_detection.types import AnnotatedNote


def detect_techniques(notes: list[StringFretNote]) -> list[AnnotatedNote]:
    from app.pipeline.technique_detection import heuristics

    if os.environ.get("TECHNIQUE_BACKEND", "heuristic") != "classifier":
        return heuristics.detect_techniques(notes)

    from app.pipeline.technique_detection import classifier

    try:
        return classifier.detect_techniques(notes)
    except classifier.ModelNotAvailableError:
        return heuristics.detect_techniques(notes)
