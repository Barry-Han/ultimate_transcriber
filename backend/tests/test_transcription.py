import asyncio
import io

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.pipeline.run import PIPELINE_SEMAPHORE
from app.upload_validation import MAX_UPLOAD_BYTES

client = TestClient(app)

WAV_HEADER = b"RIFF" + b"\x00\x00\x00\x00" + b"WAVE"
SAMPLE_RATE = 22050
_CHORD_FREQS = [261.63, 329.63, 392.00]  # C major chord


def _chord_wav_bytes(duration_seconds: float = 2.0) -> bytes:
    t = np.linspace(0, duration_seconds, int(SAMPLE_RATE * duration_seconds), endpoint=False)
    y = sum(np.sin(2 * np.pi * f * t) for f in _CHORD_FREQS)
    y = (0.3 * y / len(_CHORD_FREQS)).astype(np.float32)
    buf = io.BytesIO()
    sf.write(buf, y, SAMPLE_RATE, format="WAV")
    return buf.getvalue()


def test_upload_status_result_roundtrip_with_real_pipeline():
    response = client.post(
        "/api/transcribe",
        files={"file": ("chord.wav", io.BytesIO(_chord_wav_bytes()), "audio/wav")},
    )
    assert response.status_code == 200
    job_id = response.json()["job_id"]
    assert job_id

    status_response = client.get(f"/api/status/{job_id}")
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "done"

    result_response = client.get(f"/api/result/{job_id}")
    assert result_response.status_code == 200
    tab = result_response.json()
    assert tab["bpm"] > 0
    assert tab["tuning"] == ["E4", "B3", "G3", "D3", "A2", "E2"]
    assert len(tab["bars"]) > 0

    gp5_response = client.get(f"/api/export/gp5/{job_id}")
    assert gp5_response.status_code == 200
    assert gp5_response.headers["content-type"] == "application/octet-stream"
    assert f'{job_id}.gp5' in gp5_response.headers["content-disposition"]
    assert b"FICHIER GUITAR PRO" in gp5_response.content[:30]


def test_export_gp5_404_for_unknown_job():
    assert client.get("/api/export/gp5/does-not-exist").status_code == 404


def test_rejects_non_audio_file():
    response = client.post(
        "/api/transcribe",
        files={"file": ("not_audio.wav", io.BytesIO(b"just some text" * 5), "audio/wav")},
    )
    assert response.status_code == 415


def test_rejects_oversized_file():
    oversized = WAV_HEADER + b"\x00" * (MAX_UPLOAD_BYTES + 1)
    response = client.post(
        "/api/transcribe",
        files={"file": ("big.wav", io.BytesIO(oversized), "audio/wav")},
    )
    assert response.status_code == 413


def test_status_and_result_404_for_unknown_job():
    assert client.get("/api/status/does-not-exist").status_code == 404
    assert client.get("/api/result/does-not-exist").status_code == 404


def test_pipeline_concurrency_is_capped():
    assert PIPELINE_SEMAPHORE._value == 2  # configured cap, unused before any job runs


async def test_multiple_concurrent_uploads_all_succeed():
    # Real concurrency (asyncio.gather within one event loop, like a real uvicorn
    # server), not multiple threads each spinning their own loop — asyncio.Semaphore
    # isn't safe to share across independent event loops.
    payload = _chord_wav_bytes(duration_seconds=1.0)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as async_client:
        responses = await asyncio.gather(
            *[
                async_client.post(
                    "/api/transcribe",
                    files={"file": ("chord.wav", io.BytesIO(payload), "audio/wav")},
                )
                for _ in range(4)
            ]
        )

        job_ids = []
        for response in responses:
            assert response.status_code == 200
            job_ids.append(response.json()["job_id"])

        for _ in range(50):
            statuses = await asyncio.gather(*[async_client.get(f"/api/status/{job_id}") for job_id in job_ids])
            if all(s.json()["status"] == "done" for s in statuses):
                break
            await asyncio.sleep(0.2)
        else:
            raise AssertionError("jobs did not all complete in time")
