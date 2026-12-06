"""Online flow: guardrails -> retrieval -> prompt (broker) -> LLM -> formatting."""
import json
from dataclasses import dataclass

from src import config, guardrails, llm, prompts, retrieval

_dates: dict[str, str] = {}


def date_for_url(url: str) -> str | None:
    """fetch_date of a corpus page (None for links outside the corpus, e.g. the AMFI page)."""
    if not _dates:
        for s in config.SOURCES:
            p = config.RAW_DIR / f"{s['id']}.json"
            if p.exists():
                _dates[s["url"]] = json.loads(p.read_text(encoding="utf-8"))["fetch_date"]
    return _dates.get(url)


@dataclass
class Reply:
    text: str
    source_url: str
    last_updated: str | None
    kind: str   # answer | not_found | pii | refusal | returns | out_of_scope | clarify | error

    def formatted(self) -> str:
        out = f"{self.text}\n\nSource: {self.source_url}"
        if self.last_updated:
            out += f"\nLast updated from sources: {self.last_updated}"
        return out


def _fixed(kind: str, text: str, link: str) -> Reply:
    return Reply(text, link, date_for_url(link), kind)


def answer(question: str, embed_fn=None, llm_fn=None, chroma_path: str | None = None) -> Reply:
    guard = guardrails.check(question)
    if guard.action == "reply":
        return _fixed(guard.kind, guard.reply_text, guard.link)

    fallback_link = config.SCHEME_URL.get(guard.scheme or "AMC", config.AMC_URL)
    chunks = retrieval.retrieve(question, guard.scheme, embed_fn=embed_fn, chroma_path=chroma_path)
    if not retrieval.is_relevant(chunks):
        return _fixed("not_found", prompts.NOT_FOUND, fallback_link)

    try:
        raw = (llm_fn or llm.complete)(prompts.build_messages(question, chunks))
    except Exception as e:
        return _fixed("error", f"Sorry, I couldn't get an answer right now. ({type(e).__name__})", fallback_link)

    text = llm.clean_answer(raw)
    link = chunks[0]["url"]
    if not text or "couldn't find" in text.lower():
        return _fixed("not_found", prompts.NOT_FOUND, link)
    return Reply(text, link, date_for_url(link) or chunks[0]["fetch_date"], "answer")
