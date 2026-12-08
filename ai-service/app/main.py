
import os
import secrets
from pathlib import Path

from fastapi import Depends, File, Header, HTTPException, UploadFile
from app.face_engine import extract_embedding
from dotenv import load_dotenv

from fastapi import FastAPI, File, HTTPException, UploadFile
from app.face_engine import extract_embedding, compare_embeddings

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

app = FastAPI(
    title="Face Attendance AI Service",
    version="0.1.0",
)


@app.get("/health")
def health():
    return {"status": "ok", "service": "face-recognition"}


@app.post("/verify-test")
async def verify_test(
    image_a: UploadFile = File(...),
    image_b: UploadFile = File(...),
):
    allowed_types = {"image/jpeg", "image/png", "image/webp"}

    if image_a.content_type not in allowed_types:
        raise HTTPException(400, "First image must be JPEG, PNG or WebP.")

    if image_b.content_type not in allowed_types:
        raise HTTPException(400, "Second image must be JPEG, PNG or WebP.")

    try:
        bytes_a = await image_a.read()
        bytes_b = await image_b.read()

        if not bytes_a or not bytes_b:
            raise ValueError("Both images are required.")

        if len(bytes_a) > 5_000_000 or len(bytes_b) > 5_000_000:
            raise ValueError("Each image must be no larger than 5 MB.")

        embedding_a = extract_embedding(bytes_a)
        embedding_b = extract_embedding(bytes_b)

        similarity = compare_embeddings(
            embedding_a,
            embedding_b,
        )

        return {
            "success": True,
            "similarity": round(similarity, 4),
            "message": "Comparison completed. Threshold not yet calibrated.",
        }

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Face processing failed.",
        ) from exc


def verify_service_token(
    x_service_token: str = Header(...),
):
    expected = os.getenv("FACE_AI_SERVICE_TOKEN", "")

    if not expected or not secrets.compare_digest(
        x_service_token, expected
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid service credentials.",
        )


@app.post(
    "/internal/embedding",
    dependencies=[Depends(verify_service_token)],
)
async def create_embedding(image: UploadFile = File(...)):
    allowed_types = {"image/jpeg", "image/png", "image/webp"}

    if image.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Upload a JPEG, PNG, or WebP image.",
        )

    image_bytes = await image.read(5_000_001)

    if not image_bytes:
        raise HTTPException(status_code=400, detail="Image is empty.")

    if len(image_bytes) > 5_000_000:
        raise HTTPException(
            status_code=413,
            detail="Image exceeds the 5 MB limit.",
        )

    try:
        embedding = extract_embedding(image_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "embedding": embedding.tolist(),
        "model_name": "buffalo_l",
        "model_version": "1",
    }
