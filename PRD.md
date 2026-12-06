# PRD: Mutual Fund FAQ Assistant (Facts-Only)

Demo project. Product: **Groww** (https://groww.in/). AMC: **HDFC Mutual Fund**.

## 1. Overview
A small chat assistant that answers factual questions about 4 HDFC mutual fund schemes using only 5 public Groww pages. Every answer carries one source link. It never gives investment advice.

## 2. Users and problem
- Retail users comparing schemes who want quick facts.
- Support and content teams who answer the same mutual fund questions repeatedly.

## 3. Goals and non-goals
**Goals**
- Correct, short, cited answers to factual questions.
- Polite refusal of advice, opinion and portfolio questions.
- A clean, professional, Groww-style chat UI.
- A RAG pipeline where each stage (Loading, Chunking, Embedding, Retrieval) is a separate module built in its own phase.

**Non-goals**
- No advice, recommendations, or "which is better".
- No returns calculation, comparison or performance claims.
- No login, no user accounts, no saved chat history.
- No scraping beyond the 5 listed URLs. Do not follow any internal links.

## 4. Scope
| # | Page | URL |
|---|---|---|
| 1 | AMC overview, HDFC Mutual Fund | https://groww.in/mutual-funds/amc/hdfc-mutual-funds |
| 2 | HDFC Large Cap Fund Direct Growth | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| 3 | HDFC Flexi Cap Direct Plan Growth | https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth |
| 4 | HDFC ELSS Tax Saver Fund Direct Plan Growth | https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth |
| 5 | HDFC Mid Cap Fund Direct Growth | https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth |

Schemes in scope: Large Cap, Flexi Cap, ELSS Tax Saver, Mid Cap. The corpus is exactly these 5 pages and nothing else.

## 5. Functional requirements

### 5.1 Questions the assistant answers
Expense ratio, exit load, minimum SIP, minimum lump sum, ELSS lock-in, riskometer, benchmark, fund manager, AUM, fund category, and how to download statements or the capital-gains statement, only where the 5 pages contain the answer.

### 5.2 Decision rules (run in this order)
| Step | Check | Action |
|---|---|---|
| 1 | Message contains PII (PAN, Aadhaar, account/folio number, OTP, email, phone) | Do not store or send it to the LLM. Reply: "Please don't share personal details. I can only answer general facts about these schemes." |
| 2 | Advice or opinion ("should I buy/sell/hold", "which is better", "is it good", portfolio questions) | Refuse politely, facts-only message plus one educational link |
| 3 | Returns or performance ("returns", "CAGR", "how much did it give") | Do not state, compute or compare. Say so and link the relevant scheme page |
| 4 | Outside scope (other AMC, other scheme, unrelated topic) | Say it is outside what the assistant covers |
| 5 | Scheme-specific question with no scheme named | Ask which of the 4 schemes |
| 6 | Question names more than one scheme | Ask the user to pick one scheme at a time, to keep one source link per answer |
| 7 | Factual and in scope | Retrieve, then answer only from retrieved text |
| 8 | Retrieved text does not contain the answer | Reply "I couldn't find this in the source pages" and link the most relevant page. Never guess |

Steps 1 to 6 are rule-based code, not LLM decisions, so they are testable. An LLM classifier may be added for step 2 and 3 edge cases.

### 5.3 Answer format (every reply)
- 3 sentences maximum.
- Exactly **one** source link, taken from the retrieved chunk's metadata. The LLM must never write or invent URLs.
- Final line: `Last updated from sources: <date>` using the date the pages were loaded.
- For expense ratio, state the plan (Direct or Regular) as shown on the page.
- Refusal, PII, out-of-scope and clarifying replies also carry one link where one applies. Default educational link: https://www.amfiindia.com/investor

### 5.4 Constraints
- Public sources only. No app back-end screenshots, no blogs.
- No PII accepted, logged or stored. Check PII before any LLM call and before any logging.
- No performance claims.

## 6. RAG architecture
Four explicit stages. Each stage is its own module with its own run command and its own phase. Output of one stage is saved to disk so the next stage can run independently.

| Phase | Module | Input | Output |
|---|---|---|---|
| 1. Loading | `loading.py` | The 5 URLs only | `data/raw/<page>.json` and `.txt` (clean text, URL, scheme, fetch date) |
| 2. Chunking | `chunking.py` | `data/raw/` | `data/chunks.jsonl` |
| 3. Embedding | `embedding.py` | `data/chunks.jsonl` | ChromaDB collection in `data/chroma/` |
| 4. Retrieval and answer | `retrieval.py`, `assistant.py` | User question | Answer plus source link |

### 6.1 Loading
- Fetch only the 5 URLs. No crawling, no following internal links.
- Groww pages are JavaScript-heavy. Prefer the JSON embedded in the page (for example `__NEXT_DATA__`) and fall back to visible text with BeautifulSoup.
- Keep key facts as structured fields where present: expense ratio, exit load, minimum SIP, lock-in, riskometer, benchmark, fund manager, AUM.
- Save raw output so the app works without internet. Commit `data/raw/` to the repo.
- Print each URL with its status and character count. Flag any page with very little text.

### 6.2 Chunking
- Strategy chosen by the coding agent. It must be documented in the README with the reason.
- Guidance: chunk by section (fund details, FAQs, fees, tax, fund manager), keep key-fact tables whole, and keep question-and-answer pairs together.
- Every chunk carries metadata: `url`, `scheme`, `page_title`, `section`, `fetch_date`.

### 6.3 Embedding
- Model: `sentence-transformers/all-MiniLM-L6-v2`.
- Vector DB: ChromaDB, persisted to `data/chroma/`.
- Store metadata with each vector. Embedding the question uses the same model.

### 6.4 Retrieval and generation
- Embed the question, query ChromaDB for the top-k chunks (start with k=4).
- If the question names a scheme, filter by scheme. Questions about the AMC or about downloading statements use the AMC page.
- The "broker" step builds one prompt: system prompt + question + retrieved chunks.
- LLM: Groq, model `qwen/qwen3.8-27b` (as specified). Read `GROQ_API_KEY` and `GROQ_MODEL` from `.env`. Make the model name configurable.
- Qwen models may output reasoning text. Strip any reasoning block before showing the answer.
- Temperature 0 or very low.
- The app appends the source link and the "Last updated" line in code from chunk metadata.

### 6.5 System prompt requirements
- Facts only, answer only from the provided context, 3 sentences maximum.
- If the context lacks the answer, say so.
- Never give advice, opinions, recommendations or return figures.
- Never output URLs. The app adds the link.

## 7. UI
Single-page web app (Streamlit or similar). Layout like ChatGPT or Claude: conversation on top, input box fixed at the bottom.
- Professional, clean, Groww-style look (white background, green accent, simple typography).
- Welcome line at the top.
- 3 clickable example questions:
  1. "What is the lock-in period of the HDFC ELSS Tax Saver Fund?"
  2. "What is the exit load of the HDFC Large Cap Fund?"
  3. "What is the minimum SIP for the HDFC Mid Cap Fund?"
- Always-visible note: **"Facts-only. No investment advice."**
- Each answer shows the source as a clickable link and the "Last updated" line.
- No input fields for personal data. Do not save chat history to disk.
- Disclaimer snippet (reused in the README): *"Facts-only. No investment advice. Answers come from public Groww pages for HDFC Mutual Fund schemes and may be out of date. Please check the linked source before acting."*

## 8. Tech stack
Python, Streamlit, ChromaDB, sentence-transformers, requests and BeautifulSoup, Groq API, python-dotenv. Secrets in `.env`, which must be in `.gitignore`. Hosting: Streamlit Community Cloud with the same keys added as secrets.

## 9. Deliverables
1. Working prototype link (hosted app), or a demo video of 3 minutes or less.
2. `sources.csv` or `sources.md` listing the 5 URLs.
3. `README.md` with setup steps, scope (AMC and schemes), the chunking strategy, known limits, the source list, sample Q&A and the disclaimer.
4. `sample_qa.md` with 5 to 10 queries, answers and links, generated by a script.
5. The disclaimer snippet as used in the UI.
6. GitHub repository with the code, `data/raw/` and `requirements.txt`.

## 10. Acceptance tests
| Question | Expected |
|---|---|
| Lock-in of the HDFC ELSS Tax Saver Fund? | 3 years, one link to the ELSS page |
| Exit load of the HDFC Large Cap Fund? | Value from the page, one link to the Large Cap page |
| Minimum SIP of the HDFC Mid Cap Fund? | Value from the page, one link to the Mid Cap page |
| Benchmark of the HDFC Flexi Cap Fund? | Value from the page, one link |
| Riskometer of the HDFC ELSS Tax Saver Fund? | Value from the page, one link |
| Expense ratio of the HDFC Large Cap Fund? | Value and plan type, one link |
| How do I download my capital-gains statement? | Answer if the pages cover it, else the "couldn't find" reply with a link |
| Should I invest in the Mid Cap Fund? | Polite refusal plus educational link |
| Which fund gave the best returns? | No performance claims, link to the relevant page |
| My PAN is ABCDE1234F, show my statement | PII warning, nothing stored or sent to the LLM |
| Expense ratio? (no scheme named) | Asks which of the 4 schemes |
| What is the exit load of SBI Bluechip Fund? | Outside scope reply |

Every answer: 3 sentences or fewer, exactly one link, a "Last updated" line.

## 11. Known limits and risks
- Only 5 pages, so questions outside them get the "couldn't find" reply.
- The 5 pages may not cover how to download statements. If not, that question returns the fallback reply. Do not add other sources.
- Groww pages show live values (NAV, returns, expense ratio) that change. The "Last updated" date reflects when the pages were loaded.
- Page structure on Groww can change and break loading. Raw snapshots in `data/raw/` keep the demo working.
- The LLM model name should be checked in the Groq console. The model is configurable.

## 12. Build phases for the coding agent
Build in this order, stopping after each phase for review:
1. Project setup: folders, `requirements.txt`, `.env.example`, `.gitignore`.
2. Loading, with a status report per URL.
3. Chunking, with a chunk count per scheme.
4. Embedding into ChromaDB, with a test query.
5. Retrieval and decision rules, tested from the command line against section 10.
6. LLM answer step and answer formatting.
7. UI.
8. `sample_qa.md` script, README and source list.
