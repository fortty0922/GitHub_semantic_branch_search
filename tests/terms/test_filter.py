import json
from collections import Counter

from sbs.corpus import split, tokens
from sbs.terms import extract
from sbs.terms import filter as term_filter
from sbs.terms import steps

CFG = {"min_domain_count": 3, "min_domain_repos": 3, "min_domains": 2, "window": 2, "context_top_k": 5, "min_within": 0.5,
       "min_divergence": 0.5}
ML = ["train", "model", "data", "features", "gradient"]
OPS = ["deploy", "build", "jobs", "runner", "release"]


def docs():
    out = []
    for i in range(10):
        out.append(("ml", [[ML[i % 5], "pipeline", ML[(i + 1) % 5]], ["pip", "install", "package"],
                           [f"m{i}", "tied", f"n{i}"]]))
        out.append(("ops", [[OPS[i % 5], "pipeline", OPS[(i + 1) % 5]], ["pip", "install", "package"],
                            [f"o{i}", "tied", f"p{i}"]]))
        out.append(("cg", [[f"c{i}", "pipeline", f"d{i}"]]))
    out.append(("ml", [["rare", "kernel"]] * 2))
    out.append(("ops", [["rare", "kernel"]] * 5))
    return out


def test_comparable_ignores_sparse_domains():
    occ = {"kernel": Counter({"ml": 2, "ops": 5}), "pipeline": Counter({"ml": 5, "ops": 5}),
           "gong": Counter({"ml": 50, "ops": 50})}
    repos = {"kernel": Counter({"ml": 2, "ops": 5}), "pipeline": Counter({"ml": 5, "ops": 4}),
             "gong": Counter({"ml": 1, "ops": 2})}
    assert term_filter.comparable(occ, repos, CFG) == {"pipeline": {"ml": 5, "ops": 5}}


def test_divergent_contexts_kept_shared_contexts_dropped():
    found = term_filter.candidates(docs, ["pipeline", "install", "kernel", "tied"], CFG)
    assert [e["term"] for e in found] == ["pipeline"]
    assert found[0]["rank"] == 1 and found[0]["divergence"] == 1.0 and found[0]["within_jaccard"] == 1.0
    assert found[0]["domain_counts"] == {"ml": 10, "ops": 10}


def test_term_with_one_stable_domain_is_dropped():
    cfg = CFG | {"min_within": 1.0}
    one_stable = lambda: [d for d in docs() if d[0] != "ops"]
    assert term_filter.candidates(one_stable, ["pipeline"], cfg) == []


def test_tfidf_low_for_spread_terms():
    scores = term_filter.tfidf_scores({"spread": Counter({"a": 5, "b": 5}), "only_a": Counter({"a": 5})})
    assert scores["spread"] < scores["only_a"]


def test_steps_end_to_end(store, tmp_path):
    rows, labels = [], []
    for i, (domain, sents) in enumerate(docs()):
        rows.append((i, tokens.serialize(sents), sum(map(len, sents))))
        labels.append((i, domain, "topic", None))
    rows.append((99, "pipeline secret", 2))
    labels.append((99, "ml", "topic", None))
    store.replace_all("tokens", ("repo_id", "text", "n_tokens"), rows)
    store.replace_all("labels", ("repo_id", "domain", "label_source", "confidence"), labels)
    store.replace_all("dedup", ("repo_id", "status", "kept_id"), [(r[0], "kept", None) for r in rows])
    path = tmp_path / "test_set.json"
    split.freeze(path, [99], seed=0)
    settings = {"experiment": {"paths": {"test_set": str(path)}, "terms": {
        "extract": {"max_n": 2, "min_count": 3, "min_pmi": 0.0, "min_entropy": 0.0, "min_length": 1,
                    "keep_short": [], "max_titlecase": 0.9, "exclude": []}, "filter": CFG}}}
    for step in steps.ALL:
        steps.run_step(step, store, settings)
    assert "secret" not in store.terms()
    assert "pipeline" in store.terms()
    term, counts = store.db.execute("SELECT term, domain_counts FROM term_candidates WHERE rank = 1").fetchone()
    assert term == "pipeline" and json.loads(counts) == {"ml": 10, "ops": 10}


def test_extract_keeps_unigrams_without_pmi():
    found = extract.extract(lambda: [s for _, d in docs() for s in d], {"max_n": 2, "min_count": 3,
                                                                        "min_pmi": 0.0, "min_entropy": 0.0})
    assert found[("pipeline",)]["pmi"] is None


def test_term_repeated_in_few_repositories_is_dropped():
    one_repo = lambda: docs() + [("ml", [["x", "gong", "y"]] * 20), ("ops", [["z", "gong", "w"]] * 20)]
    assert "gong" not in [e["term"] for e in term_filter.candidates(one_repo, ["pipeline", "gong"], CFG)]


def test_divergence_ties_broken_by_support():
    extra = lambda: docs() + [("ml", [[ML[i % 5], "conduit", ML[(i + 1) % 5]]]) for i in range(4)] +         [("ops", [[OPS[i % 5], "conduit", OPS[(i + 1) % 5]]]) for i in range(4)]
    found = term_filter.candidates(extra, ["pipeline", "conduit"], CFG)
    assert [(e["term"], e["support"]) for e in found] == [("pipeline", 20), ("conduit", 8)]
