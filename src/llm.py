"""Groq LLM client (model from .env, default qwen/qwen3.8-27b)."""
import re

from src import config


def clean_answer(text: str, max_sentences: int = 3) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I)   # reasoning block
    text = re.sub(r"<think>.*", "", text, flags=re.S | re.I)            # unterminated reasoning
    text = re.sub(r"https?://\S+", "", text)                            # the LLM must never give links
    text = re.sub(r"[*_`#>]+", "", text)                                # strip markdown
    text = re.sub(r"\s+", " ", text).strip()
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z₹0-9\"'])", text)
    return " ".join(sentences[:max_sentences]).strip()


def complete(messages: list[dict]) -> str:
    if not config.GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is missing. Add it to .env (or Streamlit secrets).")
    from groq import Groq
    client = Groq(api_key=config.GROQ_API_KEY)
    resp = client.chat.completions.create(model=config.GROQ_MODEL, messages=messages,
                                          temperature=0, max_tokens=400)
    return resp.choices[0].message.content or ""
