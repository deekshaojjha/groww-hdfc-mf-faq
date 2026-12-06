"""Diagnostic: show where a keyword appears in a LIVE Groww page.
Usage: python scripts\\check_page.py elss lock
ids: amc, large_cap, flexi_cap, elss, mid_cap"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import config, loading  # noqa: E402

if len(sys.argv) < 3:
    sys.exit("Usage: python scripts\\check_page.py <id> <keyword>")
src = next((s for s in config.SOURCES if s["id"] == sys.argv[1]), None)
if not src:
    sys.exit("Unknown id. Use: " + ", ".join(s["id"] for s in config.SOURCES))
code, html = loading._fetch(src["url"])
print(f"HTTP {code}, {len(html)} characters of HTML")
hits = [m.start() for m in re.finditer(re.escape(sys.argv[2]), html, re.I)]
print(f"'{sys.argv[2]}' found {len(hits)} times in the raw HTML")
for pos in hits[:8]:
    print("...", html[max(0, pos - 100):pos + 160].replace("\n", " "), "...\n")
