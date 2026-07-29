import librosa
import numpy as np

TARGET_SAMPLE_RATE = 22050
MAX_DURATION_SECONDS = 180.0  # 3 minutes — Basic Pitch on CPU is slow, keep jobs bounded
_TARGET_PEAK = 10 ** (-1 / 20)  # -1dB relative to full scale


class AudioTooLongError(Exception):
    pass


def load_and_preprocess(
    path: str,
    target_sr: int = TARGET_SAMPLE_RATE,
    max_duration_seconds: float = MAX_DURATION_SECONDS,
) -> np.ndarray:
    """Load an audio file, resample to mono target_sr, normalize peak to -1dB.

    Raises AudioTooLongError if the decoded audio exceeds max_duration_seconds.
    """
    y, sr = librosa.load(path, sr=target_sr, mono=True)

    duration = len(y) / sr
    if duration > max_duration_seconds:
        raise AudioTooLongError(
            f"Audio duration {duration:.1f}s exceeds max of {max_duration_seconds:.1f}s"
        )

    peak = np.max(np.abs(y)) if len(y) else 0.0
    if peak > 0:
        y = y * (_TARGET_PEAK / peak)

    return y.astype(np.float32)
