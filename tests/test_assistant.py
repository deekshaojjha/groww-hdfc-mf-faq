"""End-to-end flow with a fake embedder and fake LLM (no network)."""
import re
from src import assistant, config
from tests.test_embedding import fake_embed

def run(q, llm_text, tmp_path, monkeypatch):
    from src import embedding
    p = str(tmp_path / "chroma")
    embedding.build_index(embed_fn=fake_embed, chroma_path=p)
    monkeypatch.setattr(config, "DISTANCE_THRESHOLD", 1.5)
    return assistant.answer(q, embed_fn=fake_embed, llm_fn=lambda m: llm_text, chroma_path=p)

def test_answer_has_one_link_date_and_short_text(tmp_path, monkeypatch):
    r = run("What is the lock-in period of the HDFC ELSS Tax Saver Fund?",
            "<think>hmm</think>The lock-in is 3 years. See https://evil.example for more. It has no exit load. Extra. Another.",
            tmp_path, monkeypatch)
    assert r.kind == "answer"
    assert r.source_url == config.SCHEME_URL["ELSS"]
    assert r.last_updated
    assert "http" not in r.text and "think" not in r.text
    assert len(re.split(r"(?<=[.!?])\s+", r.text)) <= 3
    assert r.formatted().count("http") == 1
    assert "Last updated from sources:" in r.formatted()

def test_llm_not_found_is_handled(tmp_path, monkeypatch):
    r = run("What is the minimum SIP for the HDFC Mid Cap Fund?", "I couldn't find this in the source pages.", tmp_path, monkeypatch)
    assert r.kind == "not_found" and r.source_url == config.SCHEME_URL["Mid Cap"]

def test_statement_question_links_amc_page(tmp_path, monkeypatch):
    r = run("How do I download my capital gains statement?", "I couldn't find this in the source pages.", tmp_path, monkeypatch)
    assert r.source_url == config.AMC_URL

def test_llm_error_is_friendly(tmp_path, monkeypatch):
    from src import embedding
    p = str(tmp_path / "chroma"); embedding.build_index(embed_fn=fake_embed, chroma_path=p)
    monkeypatch.setattr(config, "DISTANCE_THRESHOLD", 1.5)
    def boom(m): raise RuntimeError("x")
    r = assistant.answer("exit load of HDFC Large Cap Fund", embed_fn=fake_embed, llm_fn=boom, chroma_path=p)
    assert r.kind == "error"

def test_guardrail_replies_skip_llm():
    def never(m): raise AssertionError("LLM must not be called")
    r = assistant.answer("My PAN is ABCDE1234F", llm_fn=never)
    assert r.kind == "pii"
    r = assistant.answer("Should I buy the mid cap fund?", llm_fn=never)
    assert r.kind == "refusal" and r.source_url == config.EDU_LINK
