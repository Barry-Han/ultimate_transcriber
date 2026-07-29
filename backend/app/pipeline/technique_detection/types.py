from dataclasses import dataclass
from typing import Optional

Technique = Optional[str]  # None, "bend", "slide", "hammer-on", "pull-off", "vibrato"


@dataclass
class AnnotatedNote:
    string: int
    fret: int
    pitch_midi: int
    onset: float
    offset: float
    velocity: float
    technique: Technique
    bend_amount: Optional[float]
