from collections import Counter

from sbs.terms import contexts


def test_matcher_finds_overlapping_terms():
    m = contexts.Matcher({("pipeline",), ("machine", "learning", "pipeline"), ("machine", "learning")})
    s = "a machine learning pipeline".split()
    assert sorted(m.find(s)) == [(1, 3), (1, 4), (3, 4)]


def test_context_words_window_and_wanted_pairs():
    docs = lambda: [("ml", [["train", "the", "pipeline", "with", "data", "now"]]),
                    ("ops", [["deploy", "pipeline", "jobs"]])]
    m = contexts.Matcher({("pipeline",)})
    ctx = contexts.context_words(docs, m, {"pipeline": {"ml"}}, window=2)
    assert ctx["pipeline"]["ml"] == Counter({"train": 1, "data": 1})
    assert "ops" not in ctx["pipeline"]
    assert contexts.occurrences(docs, m)["pipeline"] == Counter({"ml": 1, "ops": 1})


def test_top_k_and_mean_jaccard():
    assert contexts.top_k(Counter({"b": 2, "a": 2, "c": 1}), 2) == {"a", "b"}
    assert contexts.mean_jaccard([{"a", "b"}, {"a", "b"}, {"c"}]) == (1 + 0 + 0) / 3
