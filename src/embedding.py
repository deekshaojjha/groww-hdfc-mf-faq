"""Phase 3 of the RAG pipeline: EMBEDDING.

Reads data/chunks.jsonl, embeds each chunk with sentence-transformers/all-MiniLM-L6-v2 and
stores vectors + text + metadata in a persistent ChromaDB collection (cosine distance).
"""
import json
import os
from pathlib import Path

import chromadb

from src import config

_model = None


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed with all-MiniLM-L6-v2 (loaded once). Vectors are normalised."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        try:
            _model = SentenceTransformer(config.EMBED_MODEL)
        except Exception as e:  # first run downloads about 90 MB from Hugging Face
            raise RuntimeError(
                f"Could not load {config.EMBED_MODEL}. The first run needs internet access to "
                f"huggingface.co to download the model once. Original error: {e}") from e
    return _model.encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()


def get_client(path: str | None = None):
    return chromadb.PersistentClient(path=path or config.CHROMA_PATH)


def get_collection(client=None):
    client = client or get_client()
    return client.get_or_create_collection(config.COLLECTION, metadata={"hnsw:space": "cosine"})


def load_chunks(path: Path | None = None) -> list[dict]:
    path = path or config.CHUNKS_FILE
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def build_index(embed_fn=None, chroma_path: str | None = None, chunks_path: Path | None = None) -> int:
    """Clear the collection and store all chunks. Safe to rerun. Returns number of vectors."""
    embed_fn = embed_fn or embed_texts
    chunks = load_chunks(chunks_path)
    client = get_client(chroma_path)
    try:
        client.delete_collection(config.COLLECTION)
    except Exception:
        pass
    col = get_collection(client)
    meta_keys = ("url", "scheme", "title", "section", "fetch_date")
    col.add(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        embeddings=embed_fn([c["text"] for c in chunks]),
        metadatas=[{k: c[k] for k in meta_keys} for c in chunks],
    )
    return col.count()


def build_if_missing() -> None:
    """Used by the hosted app: build the store from chunks.jsonl if data/chroma/ is absent or empty."""
    path = Path(config.CHROMA_PATH)
    if path.exists() and any(path.iterdir()):
        try:
            if get_collection().count() > 0:
                return
        except Exception:
            pass
    build_index()


def search(question: str, k: int = config.TOP_K, scheme: str | None = None, embed_fn=None,
           chroma_path: str | None = None) -> list[dict]:
    """Minimal vector search (full retrieval logic comes in the next phase)."""
    embed_fn = embed_fn or embed_texts
    col = get_collection(get_client(chroma_path))
    res = col.query(query_embeddings=embed_fn([question]), n_results=k,
                    where={"scheme": scheme} if scheme else None)
    return [{"text": d, "distance": dist, **m}
            for d, dist, m in zip(res["documents"][0], res["distances"][0], res["metadatas"][0])]
