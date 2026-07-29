from typing import Literal, Optional

from pydantic import BaseModel, Field

Technique = Literal["bend", "slide", "hammer-on", "pull-off", "vibrato"]
JobStatusValue = Literal["queued", "processing", "done", "failed"]


class TabNote(BaseModel):
    string: int = Field(ge=1, le=6, description="1 = high e, 6 = low E")
    fret: int = Field(ge=0, le=24)
    technique: Optional[Technique] = None
    duration: float = Field(gt=0, description="Duration in beats")
    bend_amount: Optional[float] = Field(default=None, description="Semitones, only set when technique == 'bend'")


class TabBeat(BaseModel):
    position: float = Field(ge=0, description="Beat position within the bar")
    notes: list[TabNote]


class TabBar(BaseModel):
    time_signature: str = "4/4"
    beats: list[TabBeat]


class TabResponse(BaseModel):
    bpm: float = Field(gt=0)
    tuning: list[str]
    bars: list[TabBar]


class StatusResponse(BaseModel):
    job_id: str
    status: JobStatusValue
    progress: float = Field(ge=0, le=1)
    error: Optional[str] = None
