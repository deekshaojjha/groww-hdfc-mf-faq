"""Phase 1 of the RAG pipeline: LOADING.

Reads only the 5 pages listed in config.SOURCES. Never follows internal links.
Order of preference per page:
  1. data/raw_manual/<id>.html  (page saved by hand from the browser)
  2. live download from the URL
  3. keep the existing snapshot in data/raw/<id>.json if 1 and 2 fail
Output: data/raw/<id>.json with id, scheme, title, url, fetch_date, method, key_facts, text.
"""
import datetime
import json
import re

import requests
from bs4 import BeautifulSoup

from src import config

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
MIN_TEXT = 1500
INTERESTING = re.compile(
    r"expense|exit|sip|lock|risk|bench|aum|fund_?size|manager|scheme_?name|nav|category|launch|objective|stamp|lump",
    re.I)

FACT_PATTERNS = {
    "expense_ratio": r"expense ratio\W{0,12}(\d+(?:\.\d+)?\s?%)",
    "exit_load": r"exit load\W{0,12}([^\n]{3,120})",
    "min_sip": r"min(?:imum)?\.?\s*(?:for\s*)?sip\W{0,12}(₹\s?[\d,]+)",
    "min_lump_sum": r"min(?:imum)?\.?\s*(?:for\s*)?(?:1st|first)?\s*investment\W{0,12}(₹\s?[\d,]+)",
    "riskometer": r"(very high|moderately high|moderate|low to moderate|low|high)\s+risk",
    "benchmark": r"benchmark\W{0,12}([^\n]{3,80})",
    "lock_in": r"lock[-_ ]?in\w*\W{0,12}([^\n]{2,60})",
}


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header", "svg"]):
        tag.decompose()
    text = soup.get_text("\n", strip=True)
    return re.sub(r"\n{2,}", "\n", text)


def next_data_lines(html: str) -> list[str]:
    """Flatten interesting scalar values from the embedded __NEXT_DATA__ JSON."""
    soup = BeautifulSoup(html, "html.parser")
    tag = soup.find("script", id="__NEXT_DATA__")
    if not tag or not tag.string:
        return []
    try:
        data = json.loads(tag.string)
    except json.JSONDecodeError:
        return []
    out: list[str] = []

    def walk(node, key=""):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, k)
        elif isinstance(node, list):
            for v in node[:50]:
                walk(v, key)
        elif isinstance(node, (str, int, float)) and INTERESTING.search(key):
            s = str(node).strip()
            if s and len(s) < 300:
                out.append(f"{key}: {s}")

    walk(data)
    return out


# A candidate value is accepted only if it looks like a real value (not glossary text).
_VALID = {
    "exit_load": lambda v: bool(re.search(r"\d|\bnil\b|\bno exit\b", v, re.I)),
    "lock_in": lambda v: bool(re.search(r"\d|\bnil\b|\bno\b|\bnone\b", v, re.I)),
    "benchmark": lambda v: bool(re.search(r"index|nifty|sensex|\btri\b", v, re.I)),
}


def _clean(name: str, value: str) -> str:
    value = value.strip()
    if name in ("exit_load", "lock_in"):
        value = re.sub(r"^(period\W*|of\s+|is\s+|[:\-]\s*)", "", value, flags=re.I).strip()
    if name == "lock_in" and re.fullmatch(r"\d+", value):
        value = f"{value} years" if int(value) > 1 else (f"{value} year" if value == "1" else "None")
    return value


def extract_key_facts(text: str) -> dict:
    facts = {}
    for name, pattern in FACT_PATTERNS.items():
        ok = _VALID.get(name, lambda v: True)
        for m in re.finditer(pattern, text, re.I):   # first match that is a real value, not glossary text
            value = m.group(1).strip()
            if ok(value):
                facts[name] = _clean(name, value)
                break
    return facts


def parse_html(html: str) -> tuple[str, dict]:
    text = html_to_text(html)
    extra = next_data_lines(html)          # always add the page's structured data (it often holds lock-in etc.)
    if extra:
        text = text + "\nStructured page data:\n" + "\n".join(dict.fromkeys(extra))
    return text, extract_key_facts(text)


def _fetch(url: str) -> tuple[int, str]:
    r = requests.get(url, headers={"User-Agent": UA}, timeout=25)
    return r.status_code, r.text


def load_one(src: dict) -> dict:
    """Load one page. Returns a report row."""
    out_path = config.RAW_DIR / f"{src['id']}.json"
    manual = config.MANUAL_DIR / f"{src['id']}.html"
    html, method, status = None, None, "-"

    if manual.exists():
        html, method, status = manual.read_text(encoding="utf-8", errors="ignore"), "manual_html", "manual"
    else:
        try:
            code, body = _fetch(src["url"])
            status = str(code)
            if code == 200:
                html, method = body, "live_fetch"
        except requests.RequestException as e:
            status = f"error: {type(e).__name__}"

    if html:
        text, facts = parse_html(html)
        if len(text) >= MIN_TEXT or facts:
            record = {
                "id": src["id"], "scheme": src["scheme"], "title": src["title"], "url": src["url"],
                "fetch_date": datetime.date.today().isoformat(), "method": method,
                "key_facts": facts, "text": text,
            }
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
            return {"id": src["id"], "status": status, "chars": len(text), "facts": len(facts), "result": method}

    if out_path.exists():  # keep the committed snapshot
        rec = json.loads(out_path.read_text(encoding="utf-8"))
        return {"id": src["id"], "status": status, "chars": len(rec["text"]),
                "facts": len(rec["key_facts"]), "result": f"kept snapshot ({rec['method']})"}
    return {"id": src["id"], "status": status, "chars": 0, "facts": 0, "result": "FAILED, save page to data/raw_manual/"}


def load_all() -> list[dict]:
    return [load_one(s) for s in config.SOURCES]
