# Architecture: Mutual Fund FAQ Assistant

Based on PRD.md. Product: Groww. AMC: HDFC Mutual Fund. Corpus: 5 Groww pages.

## 1. System overview
Two flows share one vector store.

- **Offline pipeline (run once):** Loading, Chunking, Embedding. Each stage is its own module and saves its output to disk.
- **Online flow (every question):** Guardrails, Retrieval, Generation, Response formatting. The UI calls this flow.

```mermaid
flowchart LR
  subgraph Offline
    U[5 Groww URLs] --> L[1. Loading]
    L -->|data/raw| C[2. Chunking]
    C -->|data/chunks.jsonl| E[3. Embedding]
    E --> V[(ChromaDB data/chroma)]
  end
  subgraph Online
    Q[User question] --> G[Guardrails]
    G -->|allowed| R[4. Retrieval]
    V --> R
    R --> B[Broker: prompt builder]
    B --> M[Groq LLM]
    M --> F[Formatter]
    F --> A[Answer + 1 link + date]
  end
  G -->|PII / advice / returns / out of scope| X[Fixed reply + 1 link]
  UI[Streamlit UI] --> Q
  A --> UI
  X --> UI
```

## 2. Folder structure
```
mf-faq-assistant/
  app.py                 # Streamlit UI only
  src/
    config.py            # URLs, model names, k, paths, links, env loading
    loading.py           # Phase 1
    chunking.py          # Phase 2
    embedding.py         # Phase 3
    retrieval.py         # Phase 4a: query ChromaDB
    guardrails.py        # PII, advice, returns, scope, clarify rules
    prompts.py           # system prompt and prompt builder (broker)
    llm.py               # Groq client, strips reasoning text
    assistant.py         # orchestrates the online flow
  data/
    raw/                 # Loading output (committed)
    chunks.jsonl         # Chunking output (committed)
    chroma/              # Embedding output
  scripts/
    run_loading.py
    run_chunking.py
    run_embedding.py
    ask.py               # command line test of the online flow
    make_sample_qa.py    # writes sample_qa.md
  tests/test_guardrails.py
  sources.csv  README.md  PRD.md  architecture.md
  requirements.txt  .env.example  .gitignore
```

## 3. Offline pipeline

### 3.1 Loading (`loading.py`)
- **Input:** the 5 URLs in `config.py`. No crawling, no internal links.
- **Method:** fetch HTML. Read the JSON embedded in the page first (for example `__NEXT_DATA__`), then fall back to visible text with BeautifulSoup.
- **Output:** `data/raw/<page>.json` with `url`, `scheme`, `page_title`, `fetch_date`, `key_facts` (expense ratio, exit load, minimum SIP, lock-in, riskometer, benchmark, fund manager, AUM where present) and `text`.
- **Report:** per URL, status and character count. Flag pages with little text.
- **Fallback:** raw files are committed, so the app runs without internet.

### 3.2 Chunking (`chunking.py`)
- **Input:** `data/raw/`.
- **Strategy (agent's choice, document the reason in README):** one chunk per section (fund details, fees and exit load, tax, fund manager, FAQs). Keep the key-facts table whole and keep each question with its answer. Add a key-facts chunk per scheme built from `key_facts`, so basic facts are easy to retrieve.
- **Output:** `data/chunks.jsonl`. Each line: `id`, `text`, and metadata `url`, `scheme`, `page_title`, `section`, `fetch_date`.

### 3.3 Embedding (`embedding.py`)
- **Model:** `sentence-transformers/all-MiniLM-L6-v2`.
- **Store:** ChromaDB persistent collection `hdfc_mf_faq` in `data/chroma/`, cosine distance.
- **Stored per chunk:** vector, text, all metadata.
- Rebuild from `chunks.jsonl` is safe to repeat (clear the collection first).

## 4. Online flow

Runs in `assistant.py` in this order.

| Step | Module | What happens |
|---|---|---|
| 1 | `guardrails.py` | PII check (PAN, Aadhaar, account/folio number, OTP, email, phone) using regex. If found, return the fixed reply. The text is not logged, not stored, not sent anywhere |
| 2 | `guardrails.py` | Advice or opinion check (keywords plus patterns such as "should I", "better", "worth it"). Return the refusal and the educational link |
| 3 | `guardrails.py` | Returns or performance check. Return a no-performance reply and the relevant scheme page link |
| 4 | `guardrails.py` | Scope check (other AMC, other scheme, unrelated topic). Return the out-of-scope reply |
| 5 | `guardrails.py` | Scheme detection. If the question needs a scheme and none is named, ask which of the 4. If more than one is named, ask for one at a time |
| 6 | `retrieval.py` | Embed the question, query ChromaDB top-k (k=4), filtered by scheme when one is detected. AMC and statement questions use the AMC page |
| 7 | `retrieval.py` | If the best distance is above a threshold, return the "couldn't find this in the source pages" reply with the closest page link |
| 8 | `prompts.py` | Broker: build the prompt from the system prompt, the question and the retrieved chunks |
| 9 | `llm.py` | Call Groq with temperature 0. Strip any reasoning block. Trim to 3 sentences |
| 10 | `assistant.py` | Append the source link from the top chunk's metadata and the `Last updated from sources: <fetch_date>` line |

Rules that never change:
- Steps 1 to 5 are code, not LLM calls, so they can be unit tested.
- The LLM never writes a URL. The link always comes from chunk metadata.
- Exactly one link per reply.

## 5. Interfaces
```python
# retrieval.py
retrieve(question: str, scheme: str | None, k: int = 4) -> list[Chunk]
# Chunk: text, url, scheme, section, fetch_date, distance

# guardrails.py
check(question: str) -> GuardResult
# GuardResult: action ("answer" | "reply"), reply_text, link, scheme

# assistant.py
answer(question: str) -> Reply
# Reply: text, source_url, last_updated, kind ("answer" | "refusal" | "pii" | "out_of_scope" | "clarify" | "not_found")
```

## 6. Prompt design
**System prompt must say:** answer only from the context, facts only, at most 3 sentences, say so if the context lacks the answer, no advice, opinions or return figures, never output URLs.
**User prompt shape:** `Context:` the chunks (each with scheme and section), then `Question:`, then the instruction to answer in 3 sentences or fewer.

## 7. UI (`app.py`)
- Streamlit chat layout: messages on top, input fixed at the bottom.
- Welcome line, 3 example question buttons, always-visible "Facts-only. No investment advice."
- Each answer shows the text, one clickable source link and the "Last updated" line.
- Chat history is kept in session memory only. Nothing is written to disk.
- Groww-style theme (white background, green accent) through `.streamlit/config.toml` and a small CSS block.
- The vector store loads once (`st.cache_resource`).

## 8. Configuration and secrets
- `.env` holds `GROQ_API_KEY` and `GROQ_MODEL` (default `qwen/qwen3.8-27b`). `.env` is in `.gitignore`. `.env.example` is committed.
- On Streamlit Community Cloud, the same two values go in app secrets.
- All URLs, links, k, threshold and paths live in `config.py`.

## 9. Privacy and safety
- PII is checked first, before the LLM, before any logging.
- No analytics and no question logging. If debug logging is needed, it is off by default and never includes user text.
- Only the 5 URLs are loaded. No other network sources at run time except the Groq API.

## 10. Testing
- `tests/test_guardrails.py` covers PII, advice, returns, scope and scheme detection with the cases from PRD section 10.
- `scripts/ask.py` runs the full flow from the command line.
- `scripts/make_sample_qa.py` runs the acceptance questions and writes `sample_qa.md`.
- Check each reply: 3 sentences or fewer, one link, a "Last updated" line.

## 11. Deployment
- GitHub repo containing code, `data/raw/` and `data/chunks.jsonl`.
- On first start, if `data/chroma/` is missing, the app builds it from `chunks.jsonl`, so no live scraping happens on the host.
- Host on Streamlit Community Cloud. `sentence-transformers` is large, so first start can be slow. Pin versions in `requirements.txt`.

## 12. Phase map (matches PRD section 12)
| Phase | Deliverable | Done when |
|---|---|---|
| 1 | Setup | Folders, requirements, `.env.example`, `.gitignore` exist |
| 2 | Loading | 5 raw files saved with key facts and fetch date |
| 3 | Chunking | `chunks.jsonl` with metadata, chunk count per scheme printed |
| 4 | Embedding | Chroma collection built, a test query returns the right chunk |
| 5 | Guardrails and retrieval | All non-LLM cases in PRD section 10 pass |
| 6 | LLM and formatting | Answers are 3 sentences or fewer with one link and a date |
| 7 | UI | Layout, examples, disclaimer working |
| 8 | Docs | `sample_qa.md`, README, `sources.csv` |

## 13. Risks
| Risk | Mitigation |
|---|---|
| Groww page structure changes or blocks the download | Committed raw snapshots; fall back to visible text |
| Pages do not cover statement download | "Couldn't find" reply with the AMC page link; no extra sources |
| Qwen output includes reasoning text | Strip it in `llm.py` |
| Model name not available in Groq | Model name is configurable in `.env` |
| Wrong scheme's numbers returned | Scheme metadata filter plus a scheme name in every chunk |
