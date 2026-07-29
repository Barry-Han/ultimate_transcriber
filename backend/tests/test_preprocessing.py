import numpy as np
import pytest
import soundfile as sf

from app.pipeline.preprocessing import AudioTooLongError, TARGET_SAMPLE_RATE, load_and_preprocess


def _write_sine_wav(path, duration_seconds: float, sr: int = 44100, freq: float = 440.0) -> None:
    t = np.linspace(0, duration_seconds, int(sr * duration_seconds), endpoint=False)
    y = 0.5 * np.sin(2 * np.pi * freq * t)
    sf.write(str(path), y, sr)


def test_sine_wave_is_mono_22050_and_in_range(tmp_path):
    wav_path = tmp_path / "sine.wav"
    _write_sine_wav(wav_path, duration_seconds=1.0)

    y = load_and_preprocess(str(wav_path))

    assert y.ndim == 1
    assert y.dtype == np.float32
    assert np.all(y >= -1.0) and np.all(y <= 1.0)
    # length should correspond to ~1 second at the target sample rate
    assert abs(len(y) - TARGET_SAMPLE_RATE) < TARGET_SAMPLE_RATE * 0.05


def test_over_length_audio_is_rejected(tmp_path):
    wav_path = tmp_path / "long.wav"
    _write_sine_wav(wav_path, duration_seconds=1.0)

    with pytest.raises(AudioTooLongError):
        load_and_preprocess(str(wav_path), max_duration_seconds=0.1)
