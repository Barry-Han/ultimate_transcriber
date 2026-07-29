import asyncio
import os

from app.jobs import get_job
from app.pipeline.note_detection import detect_notes
from app.pipeline.preprocessing import TARGET_SAMPLE_RATE, AudioTooLongError, load_and_preprocess
from app.pipeline.string_assignment import assign_strings
from app.pipeline.tab_formatter import format_tab
from app.pipeline.technique_detection import detect_techniques
from app.pipeline.tempo_quantize import detect_tempo, quantize_notes

# Basic Pitch inference is CPU-bound; cap how many jobs run at once so a burst
# of uploads doesn't exhaust the box.
PIPELINE_SEMAPHORE = asyncio.Semaphore(2)

_TOTAL_STAGES = 6


async def run_pipeline(job_id: str, audio_path: str) -> None:
    job = get_job(job_id)
    if job is None:
        return

    async with PIPELINE_SEMAPHORE:
        try:
            job.status = "processing"
            job.progress = 0.0

            audio = await asyncio.to_thread(load_and_preprocess, audio_path)
            job.progress = 1 / _TOTAL_STAGES

            notes = await asyncio.to_thread(detect_notes, audio, TARGET_SAMPLE_RATE)
            job.progress = 2 / _TOTAL_STAGES

            bpm = await asyncio.to_thread(detect_tempo, audio, TARGET_SAMPLE_RATE)
            quantized = await asyncio.to_thread(quantize_notes, notes, bpm)
            job.progress = 3 / _TOTAL_STAGES

            assigned = await asyncio.to_thread(assign_strings, quantized)
            job.progress = 4 / _TOTAL_STAGES

            annotated = await asyncio.to_thread(detect_techniques, assigned)
            job.progress = 5 / _TOTAL_STAGES

            tab = await asyncio.to_thread(format_tab, annotated, bpm)
            job.tab = tab
            job.progress = 1.0
            job.status = "done"
        except AudioTooLongError as exc:
            job.status = "failed"
            job.error = str(exc)
        except Exception as exc:  # pipeline stage failures shouldn't crash the worker
            job.status = "failed"
            job.error = str(exc)
        finally:
            try:
                os.remove(audio_path)
            except OSError:
                pass
