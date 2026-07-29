from fastapi import FastAPI

from app.routers import transcription

app = FastAPI(title="Guitar Transcriber API")
app.include_router(transcription.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
