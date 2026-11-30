import numpy as np

from sbs.vectors import sense_probe
from sbs.vectors.occurrences import Occurrence

CFG = {"window": 2, "cv_folds": 3, "C": 1.0, "max_iter": 200, "seed": 0}


def occs():
    return [Occurrence(i, "pipeline", "ml" if i % 2 else "ops", i // 2, ["x", "pipeline"], 1, 2)
            for i in range(24)]


def test_separable_vectors_score_high_and_constant_vectors_low():
    items = occs()
    separable = {o.occ_id: np.array([1.0 if o.domain == "ml" else -1.0, 0.0]) for o in items}
    constant = {o.occ_id: np.array([1.0, 1.0]) for o in items}
    rows = {r[1]: r for r in sense_probe.probe(items, {"good": separable, "flat": constant}, CFG)}
    assert rows["good"][2] == 1.0 and rows["flat"][2] < 0.7
    assert rows["good"][3:] == (24, 2)


def test_folds_never_split_a_repository():
    rng = np.random.default_rng(0)
    repos = np.repeat(range(12), 3)
    items = [Occurrence(i, "t", "ml" if r % 2 else "ops", int(r), ["t"], 0, 1) for i, r in enumerate(repos)]
    by_repo = {o.occ_id: rng.normal(size=4) + o.repo_id * 10 for o in items}
    assert sense_probe.probe(items, {"repo_only": by_repo}, CFG)[0][2] < 0.8


def test_domains_with_too_few_repositories_are_dropped():
    items = occs() + [Occurrence(100, "pipeline", "cg", 50, ["pipeline"], 0, 1)]
    assert sense_probe.eligible(items, 3) == occs()
    assert sense_probe.eligible([o for o in occs() if o.domain == "ml"], 3) == []


def test_only_occurrences_covered_by_every_representation_are_compared():
    items = occs()
    full = {o.occ_id: np.array([1.0 if o.domain == "ml" else -1.0]) for o in items}
    part = {k: v for k, v in full.items() if k >= 6}
    assert {r[3] for r in sense_probe.probe(items, {"a": full, "b": part}, CFG)} == {18}


class FakeWV(dict):
    vector_size = 2


def test_word2vec_features_concatenate_term_and_context_mean():
    wv = FakeWV({"pipeline": np.array([1.0, 1.0]), "train": np.array([2.0, 0.0]), "model": np.array([0.0, 4.0])})
    o = Occurrence(0, "pipeline", "ml", 0, ["train", "the", "pipeline", "model"], 2, 3)
    f = sense_probe.word2vec_features(wv, [o], window=2)
    assert f["word2vec"][0].tolist() == [1.0, 1.0, 1.0, 2.0]
    assert f["word2vec_term"][0].tolist() == [1.0, 1.0]
    missing = Occurrence(1, "kernel", "ml", 0, ["kernel"], 0, 1)
    assert sense_probe.word2vec_features(wv, [missing], 2)["word2vec"] == {}
