"""Ask one question from the command line.
Usage: python scripts/ask.py "ELSS lock-in?"  [--retrieval-only]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import assistant, embedding, guardrails, retrieval  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
if not args:
    sys.exit('Usage: python scripts/ask.py "your question" [--retrieval-only]')
question = " ".join(args)
embedding.build_if_missing()

if "--retrieval-only" in sys.argv:
    g = guardrails.check(question)
    print(f"Guardrail: action={g.action} kind={g.kind} scheme={g.scheme}")
    if g.action == "reply":
        print(g.reply_text, "\nLink:", g.link)
    else:
        for c in retrieval.retrieve(question, g.scheme):
            print(f"- {c['distance']:.3f} [{c['scheme']} / {c['section']}] {c['text'][:140]}")
else:
    r = assistant.answer(question)
    print(f"[{r.kind}]\n{r.formatted()}")
