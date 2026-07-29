import os
import tempfile

from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile
from fastapi.responses import Response

from app.jobs import Job, create_job, get_job
from app.pipeline.gp5_export import export_gp5_bytes
from app.pipeline.run import run_pipeline
from app.schemas.tab import StatusResponse, TabResponse
from app.upload_validation import validate_audio_upload

router = APIRouter(prefix="/api")


@router.post("/transcribe")
async def transcribe(file: UploadFile, background_tasks: BackgroundTasks) -> dict[str, str]:
    data = await validate_audio_upload(file)

    suffix = os.path.splitext(file.filename or "")[1] or ".wav"
    fd, tmp_path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "wb") as f:
        f.write(data)

    job_id = create_job(Job(status="queued", progress=0.0))
    background_tasks.add_task(run_pipeline, job_id, tmp_path)
    return {"job_id": job_id}


@router.get("/status/{job_id}")
async def get_status(job_id: str) -> StatusResponse:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return StatusResponse(job_id=job_id, status=job.status, progress=job.progress, error=job.error)


@router.get("/result/{job_id}")
async def get_result(job_id: str) -> TabResponse:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.tab is None:
        raise HTTPException(status_code=409, detail="Job has no result yet")
    return job.tab


@router.get("/export/gp5/{job_id}")
async def export_gp5(job_id: str) -> Response:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.tab is None:
        raise HTTPException(status_code=409, detail="Job has no result yet")

    gp5_bytes = export_gp5_bytes(job.tab)
    return Response(
        content=gp5_bytes,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{job_id}.gp5"'},
    )
