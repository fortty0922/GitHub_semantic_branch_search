import logging
from collections import defaultdict

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score

from sbs.common.store import Store
from sbs.terms import training
from sbs.vectors import arrays, occurrences

log = logging.getLogger("sbs")


def choose_k(X: np.ndarray, k_min: int, k_max: int, cfg: dict) -> tuple[KMeans | None, dict[int, float]]:
    """K-means for every k in k_min..k_max (capped below the number of points); the model with the
    best silhouette score, computed on at most `silhouette_sample` points."""
    scores, best = {}, None
    sample = min(cfg["silhouette_sample"], len(X))
    for k in range(k_min, min(k_max, len(X) - 1) + 1):
        model = KMeans(n_clusters=k, n_init=cfg["n_init"], random_state=cfg["seed"]).fit(X)
        if len(set(model.labels_)) < 2:
            continue
        scores[k] = float(silhouette_score(X, model.labels_, sample_size=sample, random_state=cfg["seed"]))
        if best is None or scores[k] > scores[best.n_clusters]:
            best = model
    return best, scores


def cluster_repos(ids: np.ndarray, X: np.ndarray, train: set[int], cfg: dict) -> tuple[dict[int, int], dict[int, float]]:
    """k and centroids from the training repositories only; every repository is then assigned."""
    mask = np.array([i in train for i in ids.tolist()])
    model, scores = choose_k(X[mask], cfg["k_min"], cfg["k_max"], cfg)
    if model is None:
        raise RuntimeError("too few training repositories to cluster")
    return dict(zip(ids.tolist(), model.predict(X).tolist())), scores


def cluster_terms(occs: list[occurrences.Occurrence], ids: np.ndarray, X: np.ndarray, cfg: dict) -> list[tuple]:
    """Per candidate, K-means on its occurrence vectors (analysis only): chosen k, silhouette and
    the adjusted Rand index against the occurrences' domains."""
    row = {i: n for n, i in enumerate(ids.tolist())}
    by_term = defaultdict(list)
    for o in occs:
        if o.occ_id in row and not o.control:
            by_term[o.term].append(o)
    out = []
    for term, items in sorted(by_term.items()):
        model, scores = choose_k(X[[row[o.occ_id] for o in items]], cfg["term_k_min"], cfg["term_k_max"], cfg)
        if model is not None:
            ari = adjusted_rand_score([o.domain for o in items], model.labels_)
            out.append((term, model.n_clusters, scores[model.n_clusters], float(ari)))
    return out


def run(store: Store, settings: dict) -> int:
    cfg = settings["experiment"]["vectors"]["clustering"]
    root = arrays.vectors_dir(settings)
    ids, X = arrays.load(root / arrays.REPOS)
    assigned, scores = cluster_repos(ids, X, training.train_set(store, settings), cfg)
    for table in ("repo_cluster", "cluster_choice", "term_clusters"):
        store.reset(table)
    store.replace_all("repo_cluster", ("repo_id", "cluster"), sorted(assigned.items()))
    store.replace_all("cluster_choice", ("k", "silhouette"), sorted(scores.items()))
    best = max(scores, key=scores.get)
    log.info("vectors cluster: k = %d (silhouette %.3f), %d repositories", best, scores[best], len(assigned))
    if (root / arrays.OCCURRENCES).exists():
        occ_ids, occ_X = arrays.load(root / arrays.OCCURRENCES)
        rows = cluster_terms(occurrences.load(store), occ_ids, occ_X, cfg)
        store.replace_all("term_clusters", ("term", "k", "silhouette", "ari"), rows)
        log.info("vectors cluster: %d candidates clustered", len(rows))
    return len(assigned)
