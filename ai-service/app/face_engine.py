
from functools import lru_cache

import cv2
import numpy as np
from insightface.app import FaceAnalysis


@lru_cache(maxsize=1)
def get_face_engine():
    engine = FaceAnalysis(
        name="buffalo_l",
        providers=["CPUExecutionProvider"],
    )
    engine.prepare(
        ctx_id=-1,
        det_size=(640, 640),
    )
    return engine


def extract_embedding(image_bytes: bytes) -> np.ndarray:
    image_array = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

    if image is None:
        raise ValueError("Invalid image file.")

    engine = get_face_engine()
    faces = engine.get(image)

    if len(faces) != 1:
        raise ValueError(
            f"Expected one face, detected {len(faces)}."
        )

    embedding = faces[0].embedding.astype(np.float32)

    # Normalize the embedding for cosine similarity.
    norm = np.linalg.norm(embedding)
    if norm == 0:
        raise ValueError("Could not generate a valid embedding.")

    return embedding / norm


def compare_embeddings(
    embedding_a: np.ndarray,
    embedding_b: np.ndarray,
) -> float:
    return float(np.dot(embedding_a, embedding_b))
