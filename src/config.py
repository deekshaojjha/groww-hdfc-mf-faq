"""Central configuration. All URLs, paths, model names and thresholds live here."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# Corpus: exactly these 5 pages. Never follow internal links.
SOURCES = [
    {"id": "amc", "scheme": "AMC", "title": "HDFC Mutual Fund (AMC overview)",
     "url": "https://groww.in/mutual-funds/amc/hdfc-mutual-funds"},
    {"id": "large_cap", "scheme": "Large Cap", "title": "HDFC Large Cap Fund Direct Growth",
     "url": "https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth"},
    {"id": "flexi_cap", "scheme": "Flexi Cap", "title": "HDFC Flexi Cap Direct Plan Growth",
     "url": "https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth"},
    {"id": "elss", "scheme": "ELSS", "title": "HDFC ELSS Tax Saver Fund Direct Plan Growth",
     "url": "https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth"},
    {"id": "mid_cap", "scheme": "Mid Cap", "title": "HDFC Mid Cap Fund Direct Growth",
     "url": "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth"},
]

# Paths
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
MANUAL_DIR = DATA_DIR / "raw_manual"   # optional: pages saved by hand as <id>.html
CHUNKS_FILE = DATA_DIR / "chunks.jsonl"
CHROMA_PATH = str(DATA_DIR / "chroma")

# RAG settings
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
COLLECTION = "hdfc_mf_faq"
TOP_K = 4
DISTANCE_THRESHOLD = 0.8   # cosine distance; lenient on purpose, tune with the real model

# LLM (Groq)
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")

# Links
EDU_LINK = "https://www.amfiindia.com/investor"

# Derived helpers
SCHEME_URL = {s["scheme"]: s["url"] for s in SOURCES}
AMC_URL = SCHEME_URL["AMC"]
SCHEME_TITLE = {s["scheme"]: s["title"] for s in SOURCES}

# UI text
DISCLAIMER_SHORT = "Facts-only. No investment advice."
DISCLAIMER_LONG = ("Facts-only. No investment advice. Answers come from public Groww pages for "
                   "HDFC Mutual Fund schemes and may be out of date. Please check the linked source before acting.")
EXAMPLES = [
    "What is the lock-in period of the HDFC ELSS Tax Saver Fund?",
    "What is the exit load of the HDFC Large Cap Fund?",
    "What is the minimum SIP for the HDFC Mid Cap Fund?",
]
