import time
import uuid
from typing import Optional

from app.schemas.tab import JobStatusValue, TabResponse

JOB_TTL_SECONDS = 3600  # 1 hour


class Job:
    def __init__(self, status: JobStatusValue, progress: float, tab: Optional[TabResponse] = None):
        self.status = status
        self.progress = progress
        self.tab = tab
        self.error: Optional[str] = None
        self.created_at = time.time()


JOBS: dict[str, Job] = {}


def _sweep_expired_jobs() -> None:
    now = time.time()
    expired = [job_id for job_id, job in JOBS.items() if now - job.created_at > JOB_TTL_SECONDS]
    for job_id in expired:
        del JOBS[job_id]


def create_job(job: Job) -> str:
    _sweep_expired_jobs()
    job_id = uuid.uuid4().hex
    JOBS[job_id] = job
    return job_id


def get_job(job_id: str) -> Optional[Job]:
    return JOBS.get(job_id)
