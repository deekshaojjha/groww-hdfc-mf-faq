"""Run Phase 3 (Embedding): data/chunks.jsonl -> ChromaDB, then 4 test queries."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import embedding  # noqa: E402

n = embedding.build_index()
print(f"Stored {n} vectors in ChromaDB.\n")

TESTS = [("ELSS lock-in", "ELSS"), ("exit load large cap", "Large Cap"),
         ("minimum SIP mid cap", "Mid Cap"), ("benchmark flexi cap", "Flexi Cap")]
ok = True
for q, expected in TESTS:
    top = embedding.search(q, k=1)[0]
    good = top["scheme"] == expected
    ok &= good
    print(f"{'PASS' if good else 'FAIL'}  '{q}' -> {top['scheme']} / {top['section']} / distance {top['distance']:.3f}")
sys.exit(0 if ok else 1)
