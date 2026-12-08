import time
from typing import Optional
import numpy as np

from backend.config import DOCUMENTS
from backend.database import db_session

# Multilingual offline model (Arabic + English + French + Russian) running 100% locally via ONNX / FastEmbed
PREFERRED_MODEL = "intfloat/multilingual-e5-small"
FALLBACK_MODEL = "BAAI/bge-small-en-v1.5"

_embedder = None
_active_model_name: Optional[str] = None


def get_embedder():
    global _embedder, _active_model_name
    if _embedder is not None:
        return _embedder, _active_model_name

    from fastembed import TextEmbedding

    try:
        _embedder = TextEmbedding(model_name=PREFERRED_MODEL)
        _active_model_name = PREFERRED_MODEL
    except Exception:
        _embedder = TextEmbedding(model_name=FALLBACK_MODEL)
        _active_model_name = FALLBACK_MODEL
    return _embedder, _active_model_name


def _pack_vector(vec: np.ndarray) -> bytes:
    vec = vec.astype(np.float32)
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec.tobytes()


def _unpack_vector(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)


def build_page_embedding_text(page: dict) -> str:
    doc_label = DOCUMENTS.get(page.get("doc_id", "mr312"), {}).get("short_label", page.get("doc_id", ""))
    parts = [
        f"[{doc_label} · p.{page['page_number']}] {page.get('doc_title', '')}",
        f"Chapter: {page.get('chapter_or_system', '')}",
        f"Section: {page.get('section_title', '')}",
        f"Codes: {page.get('component_codes', '')}",
        f"Keywords: {page.get('keywords', '')}",
        f"Text: {page.get('transcribed_text', '')[:2500]}",
        f"Visual: {page.get('visual_description', '')[:2500]}",
    ]
    return "\n".join(p for p in parts if p.strip())


def embed_pages(page_ids: Optional[list[int]] = None, doc_id: Optional[str] = None) -> int:
    """Compute and store offline local embeddings for specified or unembedded pages."""
    with db_session() as conn:
        if page_ids:
            placeholders = ",".join("?" for _ in page_ids)
            rows = conn.execute(
                f"SELECT * FROM pages WHERE id IN ({placeholders}) ORDER BY id ASC",
                page_ids,
            ).fetchall()
        elif doc_id:
            rows = conn.execute(
                """
                SELECT p.* FROM pages p
                LEFT JOIN page_embeddings e ON p.id = e.page_id
                WHERE p.doc_id = ? AND e.page_id IS NULL
                ORDER BY p.page_number ASC
                """,
                (doc_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT p.* FROM pages p
                LEFT JOIN page_embeddings e ON p.id = e.page_id
                WHERE e.page_id IS NULL
                ORDER BY p.id ASC
                """
            ).fetchall()

    if not rows:
        return 0

    embedder, model_name = get_embedder()
    prefix = "passage: " if "e5" in (model_name or "").lower() else ""
    texts = [prefix + build_page_embedding_text(dict(r)) for r in rows]
    vectors = list(embedder.embed(texts))
    now = time.time()

    with db_session() as conn:
        for row, vec in zip(rows, vectors):
            arr = np.asarray(vec, dtype=np.float32)
            conn.execute(
                """
                INSERT INTO page_embeddings (page_id, doc_id, page_number, model_name, dim, embedding, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(page_id) DO UPDATE SET
                    doc_id = excluded.doc_id,
                    page_number = excluded.page_number,
                    model_name = excluded.model_name,
                    dim = excluded.dim,
                    embedding = excluded.embedding,
                    updated_at = excluded.updated_at
                """,
                (row["id"], row["doc_id"], row["page_number"], model_name, int(arr.shape[0]), _pack_vector(arr), now),
            )
    return len(rows)


def semantic_search(query: str, limit: int = 30, doc_id: Optional[str] = None) -> list[tuple[int, float]]:
    """Offline cosine similarity search over stored page embeddings. Returns list of (page_id, sim)."""
    with db_session() as conn:
        if doc_id:
            rows = conn.execute(
                "SELECT page_id, embedding FROM page_embeddings WHERE doc_id = ?",
                (doc_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT page_id, embedding FROM page_embeddings").fetchall()
    if not rows:
        return []

    embedder, model_name = get_embedder()
    prefix = "query: " if "e5" in (model_name or "").lower() else ""
    q_vec = np.asarray(next(embedder.embed([prefix + query])), dtype=np.float32)
    q_norm = np.linalg.norm(q_vec)
    if q_norm > 0:
        q_vec = q_vec / q_norm

    scores: list[tuple[int, float]] = []
    for r in rows:
        p_vec = _unpack_vector(r["embedding"])
        if p_vec.shape == q_vec.shape:
            sim = float(np.dot(q_vec, p_vec))
            scores.append((int(r["page_id"]), sim))

    scores.sort(key=lambda x: x[1], reverse=True)
    return scores[:limit]
