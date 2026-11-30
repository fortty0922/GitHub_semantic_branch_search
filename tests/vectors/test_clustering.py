import numpy as np

from sbs.vectors import clustering
from sbs.vectors.occurrences import Occurrence

CFG = {"k_min": 2, "k_max": 5, "n_init": 2, "silhouette_sample": 1000, "seed": 0,
       "term_k_min": 2, "term_k_max": 4}


def blobs(k, n=10):
    rng = np.random.default_rng(0)
    return np.vstack([rng.normal(c * 10, 0.1, (n, 2)) for c in range(k)])


def test_choose_k_finds_the_number_of_blobs():
    model, scores = clustering.choose_k(blobs(3), 2, 5, CFG)
    assert model.n_clusters == 3 and max(scores, key=scores.get) == 3


def test_repo_clusters_fitted_on_training_ids_and_assigned_to_all():
    X = np.vstack([blobs(2), [[1000.0, 1000.0]]])
    assigned, scores = clustering.cluster_repos(np.arange(len(X)), X, set(range(20)), CFG)
    assert len(assigned) == 21 and max(scores, key=scores.get) == 2
    assert assigned[20] == assigned[19]


def test_term_clusters_report_agreement_with_domains():
    occs = [Occurrence(i, "pipeline", "ml" if i < 10 else "ops", i, ["pipeline"], 0, 1) for i in range(20)]
    rows = clustering.cluster_terms(occs, np.arange(20), blobs(2), CFG)
    assert rows[0][:2] == ("pipeline", 2) and rows[0][3] == 1.0
