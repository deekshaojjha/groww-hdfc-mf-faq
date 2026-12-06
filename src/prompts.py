"""System prompt and the 'broker' that joins system prompt + question + retrieved chunks."""
SYSTEM_PROMPT = """You are a facts-only assistant for HDFC Mutual Fund schemes (Large Cap, Flexi Cap, ELSS Tax Saver, Mid Cap) shown on Groww.
Rules:
- Answer ONLY from the Context. If the Context does not contain the answer, reply exactly: I couldn't find this in the source pages.
- Maximum 3 short sentences. Plain text only: no lists, no markdown.
- Facts only. Never give advice, opinions or recommendations. Never state, calculate or compare returns.
- For expense ratio, say which plan it is (the scheme name shows Direct or Regular).
- Use the exact numbers from the Context. Do not guess and do not add outside knowledge.
- Never write URLs or source names. The app adds the source."""

NOT_FOUND = "I couldn't find this in the source pages."


def build_messages(question: str, chunks: list[dict]) -> list[dict]:
    context = "\n\n".join(f"[Scheme: {c['scheme']} | Section: {c['section']}]\n{c['text']}" for c in chunks)
    user = f"Context:\n{context}\n\nQuestion: {question}\n\nAnswer in 3 sentences or fewer."
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]
