from src import loading

SAMPLE = """<html><body><nav>menu</nav><h1>Test Fund Direct Growth</h1>
<div>Expense ratio: 0.74%</div><div>Exit load: 1% if redeemed within 1 year</div>
<div>Min. for SIP ₹100</div><div>Very High Risk</div><div>Benchmark: NIFTY 500 Total Return Index</div>
<script>var x=1;</script><footer>foot</footer></body></html>"""

def test_html_to_text_strips_noise():
    t = loading.html_to_text(SAMPLE)
    assert "menu" not in t and "var x" not in t and "foot" not in t
    assert "Expense ratio" in t

def test_key_facts():
    _, facts = loading.parse_html(SAMPLE)
    assert facts["expense_ratio"] == "0.74%"
    assert facts["min_sip"] == "₹100"
    assert "1%" in facts["exit_load"]
    assert facts["riskometer"].lower() == "very high"


def test_next_data_lines_are_always_added():
    html = SAMPLE.replace("</body>", '<script id="__NEXT_DATA__" type="application/json">{"props":{"lock_in":"3 Years"}}</script></body>')
    text, facts = loading.parse_html(html)
    assert "lock_in: 3 Years" in text
    assert facts["lock_in"].startswith("3 Years")


def test_exit_load_skips_glossary_text():
    text = ("Exit load\nA fee payable to a mutual fund house for exiting a fund before a specified period\n"
            "Exit load of 1% if redeemed within 1 year\nLock-in period: 3\nBenchmark\nNIFTY 100 Total Return Index")
    facts = loading.extract_key_facts(text)
    assert "1%" in facts["exit_load"]
    assert facts["lock_in"] == "3 years"
    assert "NIFTY" in facts["benchmark"]
