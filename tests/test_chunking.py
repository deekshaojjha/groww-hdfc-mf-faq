import json
from src import chunking, config

def _chunks():
    return chunking.chunk_all()

def test_every_scheme_has_chunks():
    schemes = {c["scheme"] for c in _chunks()}
    assert schemes == {s["scheme"] for s in config.SOURCES}

def test_no_empty_chunk_and_metadata_present():
    for c in _chunks():
        assert c["text"].strip()
        for k in ("id", "url", "scheme", "title", "section", "fetch_date"):
            assert c[k]

def test_every_chunk_names_its_scheme():
    for c in _chunks():
        assert c["text"].startswith(c["title"])

def test_urls_only_from_the_5_sources():
    allowed = {s["url"] for s in config.SOURCES}
    assert {c["url"] for c in _chunks()} <= allowed

def test_elss_lock_in_chunk():
    t = " ".join(c["text"] for c in _chunks() if c["scheme"] == "ELSS")
    assert "3 years" in t

def test_chunks_file_valid_jsonl():
    chunking.chunk_all()
    lines = config.CHUNKS_FILE.read_text(encoding="utf-8").splitlines()
    assert all(json.loads(l) for l in lines)
