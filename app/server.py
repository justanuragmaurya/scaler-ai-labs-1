from __future__ import annotations

import base64
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from pii_redactor.engine import redact_document

STATIC = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    from pii_redactor.detectors.presidio import get_analyzer

    get_analyzer()
    yield


app = FastAPI(title="PII Redaction Tool", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/redact")
async def redact(file: UploadFile = File(...)):
    name = file.filename or "upload.txt"
    if Path(name).suffix.lower() not in {".docx", ".txt"}:
        raise HTTPException(400, "Upload a .docx or .txt file")
    data = await file.read()
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(413, "File too large (25 MB limit)")

    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / name
        dst = Path(tmp) / f"redacted-{Path(name).name}"
        src.write_bytes(data)
        result = redact_document(src, dst)
        out_bytes = dst.read_bytes()

    return {
        "filename": dst.name,
        "counts": result.counts,
        "mapping": [e.as_dict() for e in result.mapping],
        "file_b64": base64.b64encode(out_bytes).decode("ascii"),
    }
