"""Phase 2 of the RAG pipeline: CHUNKING.

Strategy (and why)
------------------
The 5 pages are short, fact-heavy and have no FAQ section, so we chunk by TOPIC, not by size:
  * Each scheme page becomes 5 small chunks: key facts, fees and exit load, risk/benchmark/lock-in,
    fund details, tax. Small topic chunks keep one question's answer in one chunk, so retrieval
    returns the right numbers instead of a long page where numbers of several topics are mixed.
  * Every chunk text starts with the full scheme name, so a chunk never answers for the wrong
    scheme, and the scheme is also stored as metadata for filtering.
  * The AMC page becomes 3 chunks: about, registration/sponsors, and a note on what the page lacks.
  * If a page is loaded live or saved by hand (unstructured text), we also add overlapping text
    windows (about 800 tokens, 100 token overlap) so no content is lost.
Output: data/chunks.jsonl, one chunk per line with id, text and metadata
(url, scheme, title, section, fetch_date).
"""
import json

from src import config

WINDOW_CHARS = 3200    # about 800 tokens
OVERLAP_CHARS = 400    # about 100 tokens


def _s(label: str, value: str) -> str:
    return f"{label} is {value.rstrip('.')}."


def _chunk(rec: dict, section: str, text: str, n: int) -> dict:
    return {
        "id": f"{rec['id']}-{section}-{n}",
        "text": text.strip(),
        "url": rec["url"],
        "scheme": rec["scheme"],
        "title": rec["title"],
        "section": section,
        "fetch_date": rec["fetch_date"],
    }


def _scheme_chunks(rec: dict) -> list[dict]:
    t, f = rec["title"], rec["key_facts"]
    chunks = []

    def add(section, sentences):
        sentences = [s for s in sentences if s]
        if sentences:
            chunks.append(_chunk(rec, section, f"{t}. " + " ".join(sentences), len(chunks)))

    g = f.get
    add("key_facts", [
        _s("The expense ratio", g("expense_ratio", "")) if g("expense_ratio") else "",
        _s("The exit load", g("exit_load", "")) if g("exit_load") else "",
        _s("The minimum SIP", g("min_sip", "")) if g("min_sip") else "",
        f"Lock-in: {g('lock_in').rstrip('.')}." if g("lock_in") else "",
        _s("The riskometer level", g("riskometer", "")) if g("riskometer") else "",
        _s("The benchmark", g("benchmark", "")) if g("benchmark") else "",
    ])
    add("fees_and_exit_load", [
        _s("The expense ratio", g("expense_ratio")) if g("expense_ratio") else "",
        _s("The exit load", g("exit_load")) if g("exit_load") else "",
        _s("The minimum SIP amount", g("min_sip")) if g("min_sip") else "",
        _s("The minimum lump sum investment", g("min_lump_sum")) if g("min_lump_sum") else "",
        "Stamp duty is 0.005% on investment, effective from 1 July 2020." if "Stamp duty" in rec["text"] else "",
    ])
    add("risk_benchmark_lockin", [
        _s("The riskometer level (risk level)", g("riskometer")) if g("riskometer") else "",
        _s("The benchmark", g("benchmark")) if g("benchmark") else "",
        f"Lock-in period: {g('lock_in').rstrip('.')}." if g("lock_in") else "",
        f"Category: {g('category').rstrip('.')}." if g("category") else "",
        f"Plan: {g('plan').rstrip('.')}." if g("plan") else "",
        f"Investment objective: {g('objective').rstrip('.')}." if g("objective") else "",
    ])
    add("fund_details", [
        f"NAV: {g('nav').rstrip('.')}." if g("nav") else "",
        f"AUM (fund size): {g('aum').rstrip('.')}." if g("aum") else "",
        f"Fund managers: {g('fund_managers').rstrip('.')}." if g("fund_managers") else "",
        f"Launch date: {g('launch_date').rstrip('.')}." if g("launch_date") else "",
    ])
    lines, tax = rec["text"].splitlines(), []
    for i, ln in enumerate(lines):
        if ln.startswith("Tax implication"):
            tax = [ln] + [x for x in lines[i + 1:i + 3] if len(x) > 40][:1]   # heading + the sentence after it
            break
    add("tax", tax)
    return chunks


def _amc_chunks(rec: dict) -> list[dict]:
    t, lines = rec["title"], [ln for ln in rec["text"].splitlines()[1:] if ln.strip()]
    about = [ln for ln in lines if ln.startswith(("AMC name", "Total AMC AUM", "Number of schemes", "The page describes"))]
    reg = [ln for ln in lines if ln.startswith(("AMC incorporation", "SEBI approval", "Portfolio management", "Sponsors", "Trustee"))]
    note = [ln for ln in lines if "no FAQ" in ln or "download" in ln.lower()]
    chunks = []
    for section, sents in (("about_amc", about), ("registration_sponsors", reg), ("limits_statements_faq", note)):
        if sents:
            chunks.append(_chunk(rec, section, f"{t}. " + " ".join(sents), len(chunks)))
    return chunks


def _text_windows(rec: dict) -> list[dict]:
    text, out, start, n = rec["text"], [], 0, 0
    while start < len(text):
        piece = text[start:start + WINDOW_CHARS]
        out.append(_chunk(rec, "page_text", f"{rec['title']}. {piece}", n))
        n += 1
        if start + WINDOW_CHARS >= len(text):
            break
        start += WINDOW_CHARS - OVERLAP_CHARS
    return out


def chunk_record(rec: dict) -> list[dict]:
    chunks = _amc_chunks(rec) if rec["scheme"] == "AMC" else _scheme_chunks(rec)
    if rec.get("method") != "fetch_tool_snapshot":   # unstructured text: keep everything too
        chunks += _text_windows(rec)
    return chunks


def chunk_all() -> list[dict]:
    all_chunks = []
    for src in config.SOURCES:
        rec = json.loads((config.RAW_DIR / f"{src['id']}.json").read_text(encoding="utf-8"))
        all_chunks += chunk_record(rec)
    config.CHUNKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(config.CHUNKS_FILE, "w", encoding="utf-8") as f:
        for c in all_chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    return all_chunks
