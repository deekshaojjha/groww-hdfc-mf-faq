"""Run Phase 2 (Chunking): data/raw -> data/chunks.jsonl, then print a report."""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import chunking, config  # noqa: E402

chunks = chunking.chunk_all()
print(f"Wrote {len(chunks)} chunks to {config.CHUNKS_FILE}")
for scheme, n in Counter(c["scheme"] for c in chunks).items():
    print(f"  {scheme:<10} {n} chunks")
lens = [len(c["text"]) for c in chunks]
print(f"Shortest: {min(lens)} chars | Longest: {max(lens)} chars (about {max(lens)//4} tokens)")
print("\nSample chunks:")
for c in (chunks[0], chunks[1], chunks[-1]):
    print(f"- [{c['id']}] {c['url']}\n  {c['text']}\n")
