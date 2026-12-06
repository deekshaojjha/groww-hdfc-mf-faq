"""Phase 4a of the RAG pipeline: RETRIEVAL (vector search over ChromaDB)."""
from src import config, embedding


def retrieve(question: str, scheme: str | None = None, k: int = config.TOP_K,
             embed_fn=None, chroma_path: str | None = None) -> list[dict]:
    """Top-k chunks, filtered by scheme when one is known. Each has text, distance, url, scheme, section, fetch_date."""
    return embedding.search(question, k=k, scheme=scheme, embed_fn=embed_fn, chroma_path=chroma_path)


def is_relevant(chunks: list[dict]) -> bool:
    return bool(chunks) and chunks[0]["distance"] <= config.DISTANCE_THRESHOLD
