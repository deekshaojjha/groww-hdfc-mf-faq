# HDFC Mutual Fund FAQ Assistant (Facts-Only)

A small RAG chat assistant that answers factual questions about HDFC Mutual Fund schemes using only 5 public Groww pages. Every answer has one source link and a "Last updated from sources" date. It never gives investment advice.

**Product:** Groww (https://groww.in/) | **AMC:** HDFC Mutual Fund | **Schemes:** Large Cap, Flexi Cap, ELSS Tax Saver, Mid Cap

## Scope
Questions it answers: expense ratio, exit load, minimum SIP and lump sum, ELSS lock-in, riskometer, benchmark, fund managers, AUM, launch date, tax note, AMC facts.
It refuses: advice or opinions, returns or performance, other AMCs or schemes, and any message containing personal details (PAN, Aadhaar, account numbers, OTP, email, phone).

## How it works (4 RAG stages, each its own module)
| Stage | File | What it does |
|---|---|---|
| 1. Loading | `src/loading.py` | Reads only the 5 URLs (never follows links), saves clean text and key facts to `data/raw/` |
| 2. Chunking | `src/chunking.py` | Splits each page into small topic chunks, saves `data/chunks.jsonl` |
| 3. Embedding | `src/embedding.py` | `all-MiniLM-L6-v2` vectors stored in ChromaDB (`data/chroma/`) |
| 4. Retrieval + answer | `src/retrieval.py`, `src/assistant.py` | Guardrails, top-4 search with scheme filter, Groq LLM (`qwen/qwen3.8-27b`) writes a 3-sentence answer |

Decision rules run in code before the LLM (`src/guardrails.py`): PII, advice, returns, out of scope, which-scheme. The source link and date always come from chunk metadata, never from the LLM.

**Chunking strategy:** by topic, not by size. Each scheme page gives 5 chunks (key facts, fees and exit load, risk/benchmark/lock-in, fund details, tax); the AMC page gives 3. Every chunk starts with the full scheme name so numbers can't be mixed up between funds. Pages loaded live or by hand also get overlapping text windows.

## Setup
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows  (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env        # Mac/Linux: cp .env.example .env   then add GROQ_API_KEY
```
## Run
```bash
python scripts/run_loading.py      # optional: refresh pages (keeps committed snapshots if download fails)
python scripts/run_chunking.py     # writes data/chunks.jsonl
python scripts/run_embedding.py    # builds ChromaDB, prints 4 PASS/FAIL checks (first run downloads the model)
python scripts/ask.py "What is the lock-in period of the HDFC ELSS Tax Saver Fund?"
python scripts/make_sample_qa.py   # writes sample_qa.md and fills the section below
streamlit run app.py               # the chat UI
python -m pytest -q                # tests
```
**Deploy:** push to GitHub, create an app on Streamlit Community Cloud, set `GROQ_API_KEY` and `GROQ_MODEL` in its Secrets. `data/raw/` and `data/chunks.jsonl` are committed, so the host builds the vector store itself and scrapes nothing.

## Known limits
- Only 5 pages. Other questions get "I couldn't find this in the source pages."
- The 5 pages have no FAQ section and no instructions for downloading statements or capital-gains reports, so that question returns the "couldn't find" reply with the AMC page link.
- The Groww pages show a fund-house total AUM in their About section; the header AUM is used for each scheme.
- Values on Groww change (NAV, expense ratio). The "last updated" date is the date the page was read (3 to 6 Dec 2026).
- The committed page snapshots were captured with a fetch tool and are condensed. Run `scripts/run_loading.py` to refresh them from the live pages.
- Answers are limited to 3 sentences and one link. If a question names two schemes, the assistant asks for one at a time.

## Sources (5 public Groww pages)
| # | Page | URL |
|---|---|---|
| 1 | AMC overview, HDFC Mutual Fund | https://groww.in/mutual-funds/amc/hdfc-mutual-funds |
| 2 | HDFC Large Cap Fund Direct Growth | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| 3 | HDFC Flexi Cap Direct Plan Growth | https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth |
| 4 | HDFC ELSS Tax Saver Fund Direct Plan Growth | https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth |
| 5 | HDFC Mid Cap Fund Direct Growth | https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth |

Refusal replies link the AMFI investor page (https://www.amfiindia.com/investor) as the educational link.

## Disclaimer (used in the UI)
> Facts-only. No investment advice. Answers come from public Groww pages for HDFC Mutual Fund schemes and may be out of date. Please check the linked source before acting.

## Sample Q&A
<!-- SAMPLE_QA_START -->

### 1. What is the lock-in period of the HDFC ELSS Tax Saver Fund?
**Type:** answer

The lock-in period for the HDFC ELSS Tax Saver Fund is 3 years.

Source: https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth

Last updated from sources: 2026-12-06

### 2. What is the exit load of the HDFC Large Cap Fund?
**Type:** answer

The HDFC Large Cap Fund Direct Growth has an exit load of 1% if redeemed within 1 year. This exit load structure has been in effect since 08 May 2015.

Source: https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth

Last updated from sources: 2026-12-06

### 3. What is the minimum SIP for the HDFC Mid Cap Fund?
**Type:** answer

The minimum SIP amount for the HDFC Mid Cap Fund Direct Growth is ₹100.

Source: https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth

Last updated from sources: 2026-12-06

### 4. What is the benchmark of the HDFC Flexi Cap Fund?
**Type:** answer

The benchmark for the HDFC Flexi Cap Direct Plan Growth is the NIFTY 500 Total Return Index.

Source: https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth

Last updated from sources: 2026-12-06

### 5. What is the riskometer level of the HDFC ELSS Tax Saver Fund?
**Type:** answer

The riskometer level for the HDFC ELSS Tax Saver Fund Direct Plan Growth is Very High.

Source: https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth

Last updated from sources: 2026-12-06

### 6. What is the expense ratio of the HDFC Large Cap Fund?
**Type:** answer

The expense ratio for the HDFC Large Cap Fund Direct Growth plan is 1.00%.

Source: https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth

Last updated from sources: 2026-12-06

### 7. How do I download my capital gains statement?
**Type:** not_found

I couldn't find this in the source pages.

Source: https://groww.in/mutual-funds/amc/hdfc-mutual-funds

Last updated from sources: 2026-12-06

### 8. Should I invest in the HDFC Mid Cap Fund?
**Type:** refusal

I can only share facts, not investment advice or opinions. For help understanding mutual funds, this AMFI investor page is a good place to start.

Source: https://www.amfiindia.com/investor

### 9. Which fund gave the best returns?
**Type:** returns

I can't state, calculate or compare returns or performance. Please see the scheme's official page for its latest figures.

Source: https://groww.in/mutual-funds/amc/hdfc-mutual-funds

Last updated from sources: 2026-12-06

### 10. My PAN is [hidden], show my statement.
**Type:** pii

Please don't share personal details such as PAN, Aadhaar, account numbers, OTPs, emails or phone numbers. I can only answer general facts about these schemes.

Source: https://www.amfiindia.com/investor

<!-- SAMPLE_QA_END -->
