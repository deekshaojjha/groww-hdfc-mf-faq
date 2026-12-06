"""UI smoke test with the assistant and vector store patched out."""
from pathlib import Path
from streamlit.testing.v1 import AppTest
from src import assistant, config, embedding


def test_ui_flow(monkeypatch):
    monkeypatch.setattr(embedding, "build_if_missing", lambda: None)
    def fake(q, **kw):
        if "PAN" in q:
            return assistant.Reply("Please don't share personal details.", config.EDU_LINK, None, "pii")
        return assistant.Reply("The lock-in is 3 years.", config.SCHEME_URL["ELSS"], "2026-12-03", "answer")
    monkeypatch.setattr(assistant, "answer", fake)

    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=30).run()
    assert not at.exception
    assert len([b for b in at.button if str(b.key).startswith("ex-")]) == 3   # 3 example questions
    assert "Facts-only. No investment advice." in " ".join(m.value for m in at.markdown)

    [b for b in at.button if str(b.key).startswith("ex-")][0].click().run()
    assert not at.exception
    assert any("3 years" in m.value for m in at.markdown)
    assert any("Last updated from sources: 2026-12-03" in m.value for m in at.markdown)

    at.chat_input[0].set_value("My PAN is ABCDE1234F").run()
    texts = " ".join(str(getattr(e, "value", "")) for e in at.main)
    assert "ABCDE1234F" not in texts                 # PII never shown or stored
    assert all("ABCDE1234F" not in m["text"] for m in at.session_state.messages)
