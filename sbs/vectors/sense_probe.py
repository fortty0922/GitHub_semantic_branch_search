import logging
from collections import defaultdict

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from sbs.common.store import Store
from sbs.terms.ngrams import is_word
from sbs.vectors import arrays, occurrences, word2vec
from sbs.vectors.occurrences import Occurrence

log = logging.getLogger("sbs")

COLUMNS = ("term", "representation", "macro_f1", "n_occurrences", "n_domains")


def context_mean(wv, o: Occurrence, window: int) -> np.ndarray:
    """Mean vector of the known non-stop-word tokens within `window` of the occurrence."""
    words = o.sentence[max(0, o.start - window):o.start] + o.sentence[o.end:o.end + window]
    known = [wv[w] for w in words if is_word(w) and w in wv]
    return np.mean(known, axis=0) if known else np.zeros(wv.vector_size, dtype=np.float32)


def word2vec_features(wv, occs: list[Occurrence], window: int) -> dict[str, dict[int, np.ndarray]]:
    """`word2vec`: term vector + mean context vector; `word2vec_term`: the term vector alone,
    constant per term (reference). Terms missing from the vocabulary get no features."""
    full, term_only = {}, {}
    for o in occs:
        t = word2vec.token(o.term)
        if t not in wv:
            continue
        term_only[o.occ_id] = wv[t]
        full[o.occ_id] = np.concatenate([wv[t], context_mean(wv, o, window)])
    return {"word2vec": full, "word2vec_term": term_only}


def eligible(occs: list[Occurrence], folds: int) -> list[Occurrence]:
    """Occurrences of the domains with at least `folds` repositories, if two such domains remain."""
    repos = defaultdict(set)
    for o in occs:
        repos[o.domain].add(o.repo_id)
    keep = {d for d, r in repos.items() if len(r) >= folds}
    return [o for o in occs if o.domain in keep] if len(keep) >= 2 else []


def macro_f1(X: np.ndarray, y: list[str], groups: list[int], cfg: dict) -> float:
    """Cross-validated macro-F1; folds split by repository, so no repository is on both sides."""
    cv = StratifiedGroupKFold(n_splits=cfg["cv_folds"], shuffle=True, random_state=cfg["seed"])
    model = make_pipeline(StandardScaler(), LogisticRegression(
        C=cfg["C"], class_weight="balanced", max_iter=cfg["max_iter"]))
    pred = cross_val_predict(model, X, y, groups=groups, cv=cv)
    return float(f1_score(y, pred, average="macro"))


def probe(occs: list[Occurrence], features: dict[str, dict[int, np.ndarray]], cfg: dict) -> list[tuple]:
    """Per term and representation, macro-F1 over the occurrences every representation covers."""
    by_term = defaultdict(list)
    for o in occs:
        by_term[o.term].append(o)
    rows, skipped = [], []
    for term, items in sorted(by_term.items()):
        reps = {name: f for name, f in features.items() if any(o.occ_id in f for o in items)}
        common = [o for o in items if all(o.occ_id in f for f in reps.values())]
        common = eligible(common, cfg["cv_folds"])
        if not reps or not common:
            skipped.append(term)
            continue
        y = [o.domain for o in common]
        groups = [o.repo_id for o in common]
        for name, f in sorted(reps.items()):
            X = np.vstack([f[o.occ_id] for o in common])
            rows.append((term, name, macro_f1(X, y, groups, cfg), len(common), len(set(y))))
    if skipped:
        log.info("vectors probe: %d terms skipped (fewer than two domains with %d repositories)",
                 len(skipped), cfg["cv_folds"])
    return rows


def load_features(settings: dict, occs: list[Occurrence], window: int) -> dict[str, dict[int, np.ndarray]]:
    features = {}
    try:
        features |= word2vec_features(word2vec.load(settings), occs, window)
    except (FileNotFoundError, ImportError) as e:
        log.info("vectors probe: word2vec skipped (%s)", e)
    try:
        ids, matrix = arrays.load(arrays.vectors_dir(settings) / arrays.OCCURRENCES)
        features["contextual"] = dict(zip(ids.tolist(), matrix))
    except FileNotFoundError as e:
        log.info("vectors probe: contextual skipped (%s)", e)
    if not features:
        raise RuntimeError("no vectors to probe; run `vectors word2vec` and/or `vectors contextual` first")
    return features


def run(store: Store, settings: dict) -> int:
    cfg = settings["experiment"]["vectors"]["probe"]
    occs = occurrences.load(store)
    rows = probe(occs, load_features(settings, occs, cfg["window"]), cfg)
    store.reset("probe_scores")
    count = store.replace_all("probe_scores", COLUMNS, rows)
    means = defaultdict(list)
    for _, name, f1, _, _ in rows:
        means[name].append(f1)
    log.info("vectors probe: %d scores, mean macro-F1 %s", count,
             {name: round(sum(v) / len(v), 3) for name, v in sorted(means.items())})
    return count
