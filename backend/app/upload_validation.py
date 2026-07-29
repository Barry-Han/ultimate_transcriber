from fastapi import HTTPException, UploadFile

MAX_UPLOAD_BYTES = 50 * 1024 * 1024
_CHUNK_SIZE = 1024 * 1024


async def read_capped(upload: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    """Read an upload's bytes, aborting as soon as it exceeds max_bytes.

    Reads in chunks instead of upload.read() so an oversized file doesn't
    have to be fully buffered in memory before we notice it's too big.
    """
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(_CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(status_code=413, detail="File exceeds maximum upload size of 50MB")
        chunks.append(chunk)
    return b"".join(chunks)


def sniff_is_audio(data: bytes) -> bool:
    """Check magic bytes for wav/mp3 — don't trust the filename extension."""
    if len(data) < 12:
        return False
    if data[0:4] == b"RIFF" and data[8:12] == b"WAVE":
        return True
    if data[0:3] == b"ID3":
        return True
    if data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:
        return True
    return False


async def validate_audio_upload(upload: UploadFile) -> bytes:
    data = await read_capped(upload)
    if not sniff_is_audio(data):
        raise HTTPException(status_code=415, detail="File is not a recognized wav/mp3 audio file")
    return data
