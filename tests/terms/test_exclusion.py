from sbs.terms import exclusion, extract

CFG = {"min_count": 2, "min_length": 3, "keep_short": ["ai"], "max_titlecase": 0.9, "exclude": ["endif"]}


def test_titlecase_shares_skip_sentence_and_line_starts():
    texts = ["Robert wrote it. Then Robert and robert met\nRobert again, with Kernel and the kernel",
             "We thank Robert. ROBERT is loud"]
    shares, seen = exclusion.titlecase_shares(texts, {"robert", "kernel"})
    assert seen["robert"] == 3 and shares["robert"] == 2 / 3
    assert shares["kernel"] == 1 / 2


def test_is_excluded_rules():
    shares, seen = {"robert": 0.95, "python": 0.83, "joey": 1.0}, {"robert": 10, "python": 10, "joey": 1}
    excluded = lambda *g: exclusion.is_excluded(g, CFG, shares, seen)
    assert excluded("robert") and not excluded("python")
    assert not excluded("joey")
    assert excluded("heavy_check_mark") and excluded("if", "endif")
    assert excluded("rr") and not excluded("ai") and not excluded("ci", "cd")


def test_drop_excluded_keeps_terms():
    found = {("robert",): {}, ("kernel",): {}, ("ea",): {}, ("machine", "learning"): {}}
    texts = ["thanks to Robert and Robert for the kernel and machine learning"]
    kept = extract.drop_excluded(found, texts, CFG)
    assert set(kept) == {("kernel",), ("machine", "learning")}
