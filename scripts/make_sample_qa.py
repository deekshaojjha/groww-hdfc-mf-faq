"""Run the acceptance questions and write sample_qa.md (and fill the README sample section)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import assistant, embedding  # noqa: E402

QUESTIONS = [
    "What is the lock-in period of the HDFC ELSS Tax Saver Fund?",
    "What is the exit load of the HDFC Large Cap Fund?",
    "What is the minimum SIP for the HDFC Mid Cap Fund?",
    "What is the benchmark of the HDFC Flexi Cap Fund?",
    "What is the riskometer level of the HDFC ELSS Tax Saver Fund?",
    "What is the expense ratio of the HDFC Large Cap Fund?",
    "How do I download my capital gains statement?",
    "Should I invest in the HDFC Mid Cap Fund?",
    "Which fund gave the best returns?",
    "My PAN is ABCDE1234F, show my statement.",
]

embedding.build_if_missing()
blocks = []
for i, q in enumerate(QUESTIONS, 1):
    shown_q = "My PAN is [hidden], show my statement." if "PAN" in q else q   # never write PII to files
    r = assistant.answer(q)
    blocks.append(f"### {i}. {shown_q}\n**Type:** {r.kind}\n\n{r.text}\n\nSource: {r.source_url}"
                  + (f"\n\nLast updated from sources: {r.last_updated}" if r.last_updated else ""))
body = "\n\n".join(blocks)
(ROOT / "sample_qa.md").write_text("# Sample Q&A\n\n" + body + "\n", encoding="utf-8")

readme = ROOT / "README.md"
text = readme.read_text(encoding="utf-8")
text = re.sub(r"(<!-- SAMPLE_QA_START -->).*?(<!-- SAMPLE_QA_END -->)", lambda m: f"{m.group(1)}\n\n{body}\n\n{m.group(2)}",
              text, flags=re.S)
readme.write_text(text, encoding="utf-8")
print(f"Wrote sample_qa.md and updated README with {len(QUESTIONS)} answers.")
