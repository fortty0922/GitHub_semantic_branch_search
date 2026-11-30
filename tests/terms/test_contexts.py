from collections import Counter

from sbs.terms import contexts


def test_matcher_finds_overlapping_terms():
    m = contexts.Matcher({("pipeline",), ("machine", "learning", "pipeline"), ("machine", "learning")})
    s = "a machine learning pipeline".split()
    assert sorted(m.find(s)) == [(1, 3), (1, 4), (3, 4)]


def test_context_words_window_halves_and_wanted_pairs():
    docs = lambda: [("ml", [["train", "the", "pipeline", "with", "data", "now"],
                            ["fit", "pipeline", "model"]]),
                    ("ops", [["deploy", "pipeline", "jobs"]])]
    m = contexts.Matcher({("pipeline",)})
    ctx = contexts.context_words(docs, m, {"pipeline": {"ml"}}, window=2)
    assert ctx["pipeline"]["ml"] == (Counter({"train": 1, "data": 1}), Counter({"fit": 1, "model": 1}))
    assert "ops" not in ctx["pipeline"]
    occ, repos, background = contexts.occurrences(docs, m)
    assert occ["pipeline"] == Counter({"ml": 2, "ops": 1})
    assert repos["pipeline"] == Counter({"ml": 1, "ops": 1})
    assert background.totals == Counter({"ml": 6, "ops": 3})
    assert background.share("ml", "pipeline") == 2 / 6


def test_top_k_keeps_words_specific_to_the_term_within_the_domain():
    background = contexts.Background()
    background.add("ml", ["data"] * 60 + ["gradient", "epoch"] * 2 + ["model"] * 40)
    near_term = Counter({"data": 5, "gradient": 2, "epoch": 2, "model": 1})
    assert contexts.top_k(near_term, 3, background, "ml") == {"gradient", "epoch"}


def test_divergence_normalised_by_within_domain_agreement():
    ml, ops = {"train", "model"}, {"deploy", "jobs"}
    div, within, between = contexts.divergence({"ml": (ml, ml), "ops": (ops, ops)})
    assert (div, within, between) == (1.0, 1.0, 0.0)
    shared = {"a", "b"}
    assert contexts.divergence({"ml": (shared, shared), "ops": (shared, shared)})[0] == 0.0
    scattered = {"ml": ({"a"}, {"b"}), "ops": ({"c"}, {"d"})}
    assert contexts.divergence(scattered)[0] == 0.0
