"""Run Phase 1 (Loading) and print a report."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import loading  # noqa: E402

rows = loading.load_all()
print(f"{'id':<12}{'http':<22}{'chars':<8}{'facts':<7}result")
for r in rows:
    flag = "  <-- short text" if 0 < r["chars"] < loading.MIN_TEXT and "snapshot" not in r["result"] else ""
    print(f"{r['id']:<12}{r['status']:<22}{r['chars']:<8}{r['facts']:<7}{r['result']}{flag}")
if any(r["result"].startswith("FAILED") for r in rows):
    sys.exit(1)
