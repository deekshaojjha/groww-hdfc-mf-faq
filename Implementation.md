# Implementation Plan: Mutual Fund FAQ Assistant

Based on PRD.md and architecture.md. Build one phase at a time. After each phase, run the checks, then stop and review before starting the next.

**Rules for the coding agent**
- Do only the phase you are asked to do. Do not build ahead.
- Follow the folder structure in architecture.md.
- Corpus is exactly the 5 Groww URLs in `src/config.py`. Never follow internal links.
- Never hardcode secrets. Use `.env`.
- At the end of each phase, print what was done, the check results, and anything that failed.

---

## Phase 1: Project setup
**Goal:** Empty but runnable project skeleton.

**Tasks**
1. Create the folders and empty files from architecture.md section 2.
2. `requirements.txt`: `streamlit`, `chromadb`, `sentence-transformers`, `requests`, `beautifulsoup4`, `python-dotenv`, `groq`, `pytest`. Pin versions after installing.
3. `.env.example` with `GROQ_API_KEY=` and `GROQ_MODEL=qwen/qwen3.8-27b`.
4. `.gitignore`: `.env`, `__pycache__/`, `.venv/`, `data/chroma/`.
5. `src/config.py` with:
   - `SOURCES`: list of dicts `{id, scheme, title, url}` for the 5 pages (scheme is `AMC`, `Large Cap`, `Flexi Cap`, `ELSS`, `Mid Cap`).
   - `EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"`, `CHROMA_PATH`, `COLLECTION = "hdfc_mf_faq"`, `TOP_K = 4`, `DISTANCE_THRESHOLD`.
   - `EDU_LINK = "https://www.amfiindia.com/investor"`.
   - Paths for `data/raw` and `data/chunks.jsonl`. Load `.env`.
6. `sources.csv` listing the 5 URLs.

**Check:** `python -c "from src import config; print(len(config.SOURCES))"` prints 5.
**Done when:** The project installs and imports cleanly.

---

## Phase 2: Loading
**Goal:** Save clean text and key facts for each of the 5 pages.

**Files:** `src/loading.py`, `scripts/run_loading.py`

**Tasks**
1. Fetch each URL with a normal browser User-Agent and a timeout. No crawling.
2. Extract data in this order:
   - JSON embedded in the page (for example `__NEXT_DATA__`), if present.
   - Otherwise visible text with BeautifulSoup after removing scripts, styles, nav and footer.
3. Build `key_facts` where found: expense ratio, exit load, minimum SIP, minimum lump sum, lock-in, riskometer, benchmark, fund manager, AUM, category, plan type.
4. Save `data/raw/<id>.json` with: `id`, `scheme`, `title`, `url`, `fetch_date` (YYYY-MM-DD), `key_facts`, `text`.
5. Print a table: id, HTTP status, character count, number of key facts found. Warn if text is under 1500 characters.
6. If a page cannot be fetched or has no usable text, do not stop. Report it. The user can then save the page manually into `data/raw_manual/<id>.html`, and the loader must read from there when the file exists, keeping the original URL as the source.

**Check:** Run `python scripts/run_loading.py`. Open each raw JSON and compare the key facts with the live page by eye.
**Done when:** 5 raw files exist with text and a fetch date. Show me the report table before moving on.

---

## Phase 3: Chunking
**Goal:** Turn raw pages into searchable chunks with metadata.

**Files:** `src/chunking.py`, `scripts/run_chunking.py`

**Tasks**
1. Strategy: one chunk per section of the page (fund details, fees and exit load, tax, fund manager, FAQs, about the AMC). Keep tables whole. Keep each question with its answer. Split a section only if it is over about 800 tokens, with a small overlap.
2. Add one **key-facts chunk** per scheme built from `key_facts`, written as short plain sentences, for example "HDFC ELSS Tax Saver Fund: lock-in is 3 years." Start each chunk text with the scheme name.
3. Every chunk gets metadata: `id`, `url`, `scheme`, `title`, `section`, `fetch_date`.
4. Write `data/chunks.jsonl`, one chunk per line.
5. Print the chunk count per scheme and the shortest and longest chunk length.
6. Write the chosen strategy and the reason as a short comment block at the top of `chunking.py` (it goes into the README).

**Check:** Every scheme has chunks. No chunk is empty. Every chunk text names its scheme.
**Done when:** `chunks.jsonl` exists and the counts look sensible. Show me 3 sample chunks.

---

## Phase 4: Embedding and vector store
**Goal:** Chunks stored in ChromaDB and searchable.

**Files:** `src/embedding.py`, `scripts/run_embedding.py`

**Tasks**
1. Load `sentence-transformers/all-MiniLM-L6-v2` once.
2. Create a persistent ChromaDB client at `data/chroma/`, collection `hdfc_mf_faq`, cosine distance.
3. Clear the collection first so reruns are safe. Add all chunks with their text, vectors and metadata.
4. Provide `build_if_missing()` that builds the store from `chunks.jsonl` when `data/chroma/` does not exist (used by the hosted app).
5. Print how many vectors were stored.

**Check:** Run 4 test queries and print the top result's scheme, section and distance:
- "ELSS lock-in" should return the ELSS chunk
- "exit load large cap" should return the Large Cap chunk
- "minimum SIP mid cap" should return the Mid Cap chunk
- "benchmark flexi cap" should return the Flexi Cap chunk

**Done when:** All 4 return the right scheme. Show me the output.

---

## Phase 5: Guardrails and retrieval
**Goal:** All non-LLM decisions work and are tested.

**Files:** `src/guardrails.py`, `src/retrieval.py`, `tests/test_guardrails.py`, `scripts/ask.py`

**Tasks**
1. `guardrails.check(question)` runs in this order and returns `action`, `reply_text`, `link`, `scheme`:
   1. **PII:** regex for PAN (`[A-Z]{5}[0-9]{4}[A-Z]`), Aadhaar (12 digits, with or without spaces), email, phone (10 digits, optional +91), OTP phrases ("otp" with digits), and long account or folio numbers (9 or more digits). Reply: "Please don't share personal details. I can only answer general facts about these schemes." Do not log or store the text.
   2. **Advice or opinion:** "should I", "buy", "sell", "hold", "invest in", "better", "best fund", "worth it", "recommend", "good fund", "safe". Reply with a polite facts-only refusal and `EDU_LINK`.
   3. **Returns or performance:** "returns", "return", "cagr", "performance", "profit", "how much did it give". Reply that returns are not covered and link the relevant scheme page, or the AMC page if no scheme is named.
   4. **Out of scope:** another AMC or fund house, or an unrelated topic. Reply that it only covers the 4 HDFC schemes.
   5. **Scheme detection:** map names and short forms (large cap, flexi cap or "equity fund", elss or tax saver, mid cap or midcap) to a scheme. If a scheme-specific question has none, reply asking which of the 4. If more than one is named, ask the user to pick one.
2. `retrieval.retrieve(question, scheme, k)` embeds the question, queries ChromaDB with a scheme filter when set, and returns chunks with distance. Statement and AMC questions use the `AMC` scheme.
3. If the best distance is above `DISTANCE_THRESHOLD`, mark the result as not found.
4. `scripts/ask.py "<question>"` prints the guardrail decision and, if allowed, the top chunks (no LLM yet).
5. Unit tests for every row of PRD section 10 that does not need the LLM.

**Check:** `pytest` passes. `ask.py` behaves correctly for: PAN message, "Should I invest in Mid Cap?", "Which fund gave the best returns?", "Expense ratio?" (no scheme), "Exit load of SBI Bluechip?", "ELSS lock-in?".
**Done when:** Tests pass and the 6 manual cases behave as expected.

---

## Phase 6: LLM answer and formatting
**Goal:** Full online flow returns a correct, cited, short answer.

**Files:** `src/prompts.py`, `src/llm.py`, `src/assistant.py`, `scripts/ask.py` (update)

**Tasks**
1. `prompts.py`: system prompt that says answer only from the context, facts only, at most 3 sentences, say so if the context lacks the answer, no advice, no opinions, no return figures, never output URLs. Prompt builder (broker) joins system prompt, question and the retrieved chunks.
2. `llm.py`: Groq client using `GROQ_API_KEY` and `GROQ_MODEL`, temperature 0. Remove any reasoning block (for example text inside `<think>...</think>`). Cut the answer to 3 sentences. Handle API errors with a friendly message.
3. `assistant.answer(question)` follows architecture.md section 4. It returns `text`, `source_url`, `last_updated`, `kind`.
4. The source link is the top retrieved chunk's `url`, added by code. The `Last updated from sources: <fetch_date>` line is added by code.
5. For expense ratio answers, include the plan type from the page.
6. `ask.py` now prints the final reply.

**Check:** Run all 12 questions from PRD section 10. For each: 3 sentences or fewer, exactly one link, a last-updated line, and no invented numbers (compare with the raw page).
**Done when:** All 12 behave as in PRD section 10. Show me the outputs.

---

## Phase 7: UI
**Goal:** Professional Groww-style chat app.

**Files:** `app.py`, `.streamlit/config.toml`

**Tasks**
1. Chat layout: messages on top, input fixed at the bottom.
2. Header with a welcome line. Three clickable example questions (from PRD section 7). Always-visible note: "Facts-only. No investment advice."
3. Each answer shows the text, the source as a clickable link, and the last-updated line. Refusals and warnings look different (for example a soft yellow note).
4. Groww-style theme: white background, green accent (`#00B386`), clean font, rounded message cards.
5. Chat history in `st.session_state` only. Nothing written to disk. No fields for personal data.
6. Load the vector store once with `st.cache_resource`, using `build_if_missing()`.
7. Show a short spinner while answering.

**Check:** `streamlit run app.py`. Click each example. Try a PAN message and "Should I buy?". Confirm the disclaimer is always visible.
**Done when:** UI works end to end. Show me a screenshot.

---

## Phase 8: Docs, deliverables and hosting
**Goal:** Everything the submission needs.

**Files:** `README.md`, `sources.csv`, `scripts/make_sample_qa.py`, `sample_qa.md`

**Tasks**
1. `scripts/make_sample_qa.py` runs the PRD section 10 questions through `assistant.answer` and writes `sample_qa.md` (question, answer, link, last-updated).
2. `README.md`: what it is, scope (Groww, HDFC Mutual Fund, 4 schemes, 5 pages), setup steps, how to run each phase, the chunking strategy and why, architecture summary, known limits, source list, sample Q&A, and the disclaimer snippet.
3. Confirm `sources.csv` has the 5 URLs.
4. Confirm `.env` is not tracked by git. Commit `data/raw/` and `data/chunks.jsonl`.
5. Push to GitHub.
6. Deploy on Streamlit Community Cloud. Add `GROQ_API_KEY` and `GROQ_MODEL` in app secrets. Confirm the hosted app answers the 3 example questions.

**Check:** A fresh clone runs with `pip install -r requirements.txt` and `streamlit run app.py` after adding `.env`.
**Done when:** Repo link and hosted app link both work.

---

## Submission checklist
- [ ] GitHub link (code, README with source list, sample Q&A, disclaimer)
- [ ] Hosted prototype link
- [ ] Demo video of 3 minutes or less, only if hosting fails
- [ ] LinkedIn post (due 6 Dec, 11:59 PM)

## Known limits to state in README
- Only 5 pages, so other questions get the "couldn't find" reply.
- The pages may not cover how to download statements.
- Groww pages show live values, so the "last updated" date is the date the pages were loaded.
- The assistant gives facts only and never advice.
