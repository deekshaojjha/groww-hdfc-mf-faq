import pytest
from src import config, guardrails

def g(q):
    return guardrails.check(q)

@pytest.mark.parametrize("q,scheme", [
    ("What is the lock-in period of the HDFC ELSS Tax Saver Fund?", "ELSS"),
    ("ELSS lock-in?", "ELSS"),
    ("Exit load of the HDFC Large Cap Fund?", "Large Cap"),
    ("Minimum SIP of the HDFC Mid Cap Fund?", "Mid Cap"),
    ("Benchmark of the HDFC Flexi Cap Fund?", "Flexi Cap"),
    ("Riskometer of the HDFC ELSS Tax Saver Fund?", "ELSS"),
    ("Expense ratio of the HDFC Large Cap Fund?", "Large Cap"),
    ("Who manages HDFC Equity Fund Direct Growth?", "Flexi Cap"),
    ("How do I download my capital gains statement?", "AMC"),
    ("How many schemes does HDFC Mutual Fund have?", "AMC"),
])
def test_factual_questions_continue(q, scheme):
    r = g(q)
    assert r.action == "answer" and r.scheme == scheme

@pytest.mark.parametrize("q", [
    "Should I invest in the Mid Cap Fund?", "Is HDFC Mid Cap good?", "Which is the best fund?",
    "Can you recommend a fund?", "Is my portfolio safe?", "Is it worth investing in ELSS?",
])
def test_advice_refused_with_edu_link(q):
    r = g(q)
    assert r.kind == "refusal" and r.link == config.EDU_LINK

@pytest.mark.parametrize("q", ["Which fund gave the best returns?", "What are the returns of HDFC ELSS?",
                               "CAGR of the large cap fund", "How did the mid cap fund perform?"])
def test_returns_never_answered(q):
    r = g(q)
    assert r.kind == "returns" and r.link in config.SCHEME_URL.values()

@pytest.mark.parametrize("q", [
    "My PAN is ABCDE1234F, show my statement", "aadhaar 1234 5678 9012", "call me on 9876543210",
    "mail me at test@example.com", "my otp is 482913", "my account number is 123456789012345",
])
def test_pii_blocked(q):
    assert g(q).kind == "pii"

@pytest.mark.parametrize("q", ["Exit load of SBI Bluechip Fund?", "expense ratio of HDFC Small Cap Fund",
                               "hi", "what is the weather today", "Parag Parikh flexi cap exit load"])
def test_out_of_scope(q):
    assert g(q).kind == "out_of_scope"

def test_clarify_when_no_scheme():
    r = g("Expense ratio?")
    assert r.kind == "clarify"

def test_clarify_when_two_schemes():
    assert g("Compare exit load of large cap and mid cap").kind == "clarify"

def test_capital_gains_is_not_returns():
    assert g("How to download capital gains statement").kind == "answer"

def test_every_reply_has_a_link():
    for q in ["My PAN is ABCDE1234F", "Should I buy?", "returns?", "hi", "Expense ratio?"]:
        assert g(q).link.startswith("https://")
