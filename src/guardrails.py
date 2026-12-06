"""Rule-based guardrails. These run BEFORE any retrieval or LLM call and are fully testable.

Order: 1 PII -> 2 strong advice -> 3 returns/performance -> 4 weak advice -> 5 out of scope
       -> 6 scheme detection (clarify if missing or if several are named).
"Which fund gave the best returns?" must hit the returns rule (step 3), so only the
weak words better/best are checked after it.
"""
import re
from dataclasses import dataclass

from src import config


@dataclass
class GuardResult:
    action: str                 # "answer" (continue to retrieval) or "reply" (fixed reply)
    kind: str = "answer"        # answer | pii | refusal | returns | out_of_scope | clarify
    reply_text: str = ""
    link: str = ""
    scheme: str | None = None   # "Large Cap" | "Flexi Cap" | "ELSS" | "Mid Cap" | "AMC" | None


PII_PATTERNS = [
    r"\b[A-Za-z]{5}\d{4}[A-Za-z]\b",                       # PAN
    r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",                    # Aadhaar (12 digits)
    r"[\w.+-]+@[\w-]+\.[\w.-]+",                           # email
    r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)",            # Indian mobile
    r"\botp\b[^\n]{0,30}\d{4,8}|\d{4,8}[^\n]{0,30}\botp\b",  # OTP
    r"(?<!\d)\d{9,18}(?!\d)",                              # account / folio style numbers
]
ADVICE_STRONG = [
    r"\b(should|shall|must)\s+(i|we)\b", r"\bbuy or sell\b", r"\bsell or hold\b", r"\bbuy/sell\b",
    r"\b(recommend|recommendation|suggest)\w*", r"\bworth (it|investing|buying)\b",
    r"\b(good|bad|great|right|wise|safe)\s+(fund|investment|choice|time|idea|pick|option)\b",
    r"\bis\b.{0,40}\b(good|bad|safe|worth|risky)\b(?!\s*level)", r"\bportfolio\b",
    r"\b(buy|sell|hold)\s+(it|this|now|or)\b", r"\binvest(ing)?\s+(now|today)\b",
    r"\bwhich\b.{0,20}\b(to|should)\b.{0,15}\b(invest|pick|choose|buy)\b",
]
RETURNS = [r"\breturns?\b", r"\bcagr\b", r"\bxirr\b", r"\bperform\w*",
           r"\bprofits?\b", r"\bhow much (did|will|can|would)\b", r"\bgave\b"]
ADVICE_WEAK = [r"\b(better|best|worst|safest|safer)\b"]

OTHER_AMC = (r"\b(sbi|icici|axis|kotak|nippon|parag|ppfas|motilal|mirae|uti|aditya|birla|tata|dsp|franklin|"
             r"invesco|quant|edelweiss|bandhan|hsbc|canara|sundaram|navi|lic)\b")
OTHER_SCHEME = (r"small[\s-]?cap|multi[\s-]?cap|large\s*(and|&)\s*mid|focused|balanced advantage|liquid|"
                r"index fund|nifty\s*50|\bdebt\b|\bgold\b|arbitrage|overnight|hybrid|infrastructure|"
                r"banking|pharma|technology|\betf\b")

SCHEMES = {  # name -> regex
    "Large Cap": r"large[\s-]?cap",
    "Flexi Cap": r"flexi[\s-]?cap|hdfc equity fund",
    "ELSS": r"\belss\b|tax[\s-]?saver|tax saving|\b80c\b",
    "Mid Cap": r"mid[\s-]?cap",
}
FACT_TOPICS = (r"expense|exit load|\bload\b|\bsip\b|lump|lock[\s-]?in|risk|benchmark|\bnav\b|\baum\b|fund size|"
               r"manager|launch|stamp|\btax\w*|category|objective|minimum|plan\b")
AMC_LEVEL = (r"statement|capital gain|download|fund house|\bamc\b|sponsor|trustee|number of schemes|"
             r"how many schemes|incorporat|sebi approval|registration|hdfc mutual fund|hdfc asset")
DOMAIN = FACT_TOPICS + "|" + AMC_LEVEL + r"|hdfc|mutual fund|\bfund\b|scheme|invest"


def _any(patterns, text: str) -> bool:
    return any(re.search(p, text, re.I) for p in patterns)


def has_pii(text: str) -> bool:
    return _any(PII_PATTERNS, text)


def detect_schemes(text: str) -> list[str]:
    return [name for name, pat in SCHEMES.items() if re.search(pat, text, re.I)]


def _reply(kind, text, link, scheme=None) -> GuardResult:
    return GuardResult("reply", kind, text, link, scheme)


def check(question: str) -> GuardResult:
    q = question.strip()
    found = detect_schemes(q)
    page = config.SCHEME_URL[found[0]] if len(found) == 1 else config.AMC_URL

    if has_pii(q):
        return _reply("pii", "Please don't share personal details such as PAN, Aadhaar, account numbers, OTPs, "
                      "emails or phone numbers. I can only answer general facts about these schemes.", config.EDU_LINK)
    if _any(ADVICE_STRONG, q):
        return _reply("refusal", "I can only share facts, not investment advice or opinions. For help understanding "
                      "mutual funds, this AMFI investor page is a good place to start.", config.EDU_LINK)
    q_ret = re.sub(r"capital gains?", "", q, flags=re.I)
    q_ret = re.sub(r"\breturns?\s+(are\s+|is\s+|get\s+)?tax\w*|\btax\w*\s+on\s+(my\s+)?returns?", "", q_ret, flags=re.I)
    if _any(RETURNS, q_ret):
        return _reply("returns", "I can't state, calculate or compare returns or performance. Please see the "
                      "scheme's official page for its latest figures.", page)
    if _any(ADVICE_WEAK, q):
        return _reply("refusal", "I can only share facts, not investment advice or opinions. For help understanding "
                      "mutual funds, this AMFI investor page is a good place to start.", config.EDU_LINK)
    if re.search(OTHER_AMC, q, re.I) or re.search(OTHER_SCHEME, q, re.I) or not re.search(DOMAIN, q, re.I):
        return _reply("out_of_scope", "I can only answer factual questions about HDFC Mutual Fund's Large Cap, "
                      "Flexi Cap, ELSS Tax Saver and Mid Cap funds.", config.AMC_URL)
    if len(found) > 1:
        return _reply("clarify", "Please ask about one scheme at a time: Large Cap, Flexi Cap, ELSS Tax Saver "
                      "or Mid Cap.", config.AMC_URL)
    if len(found) == 1:
        return GuardResult("answer", scheme=found[0])
    if re.search(AMC_LEVEL, q, re.I):
        return GuardResult("answer", scheme="AMC")
    if re.search(FACT_TOPICS, q, re.I):
        return _reply("clarify", "Which scheme do you mean: HDFC Large Cap, Flexi Cap, ELSS Tax Saver or Mid Cap?",
                      config.AMC_URL)
    return GuardResult("answer", scheme=None)
