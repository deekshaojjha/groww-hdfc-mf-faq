"""Tests the ChromaDB plumbing with a fake bag-of-words embedder (no model download needed).
The real all-MiniLM-L6-v2 check is scripts/run_embedding.py."""
import hashlib
import math
import re

from src import embedding


def fake_embed(texts, dim=256):
    out = []
    for t in texts:
        v = [0.0] * dim
        for w in re.findall(r"[a-z0-9]+", t.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % dim] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        out.append([x / n for x in v])
    return out


def test_build_and_search(tmp_path):
    p = str(tmp_path / "chroma")
    n = embedding.build_index(embed_fn=fake_embed, chroma_path=p)
    assert n == len(embedding.load_chunks())
    top = embedding.search("ELSS lock-in period", k=1, embed_fn=fake_embed, chroma_path=p)[0]
    assert top["scheme"] == "ELSS"
    assert top["url"].startswith("https://groww.in/")


def test_rebuild_is_safe(tmp_path):
    p = str(tmp_path / "chroma")
    a = embedding.build_index(embed_fn=fake_embed, chroma_path=p)
    b = embedding.build_index(embed_fn=fake_embed, chroma_path=p)
    assert a == b


def test_scheme_filter(tmp_path):
    p = str(tmp_path / "chroma")
    embedding.build_index(embed_fn=fake_embed, chroma_path=p)
    res = embedding.search("expense ratio", k=3, scheme="Mid Cap", embed_fn=fake_embed, chroma_path=p)
    assert res and all(r["scheme"] == "Mid Cap" for r in res)
