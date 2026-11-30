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

COLUMNS = ("term", "representation", "macro_f1", "n_occurrences", "n_domains", "control_f1", "gain")
CONTROL_COLUMNS = ("domains", "term", "representation", "macro_f1", "n_occurrences")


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


def score(items: list[Occurrence], features: dict[str, dict[int, np.ndarray]],
          cfg: dict) -> tuple[tuple[str, ...], int, dict[str, float]] | None:
    """(domains, occurrences, macro-F1 per representation) of one term, over the occurrences every
    representation covers; None when fewer than two domains are left."""
    reps = {name: f for name, f in features.items() if any(o.occ_id in f for o in items)}
    common = eligible([o for o in items if all(o.occ_id in f for f in reps.values())], cfg["cv_folds"])
    if not reps or not common:
        return None
    y = [o.domain for o in common]
    groups = [o.repo_id for o in common]
    f1 = {name: macro_f1(np.vstack([f[o.occ_id] for o in common]), y, groups, cfg)
          for name, f in sorted(reps.items())}
    return tuple(sorted(set(y))), len(common), f1


def by_term(occs: list[Occurrence]) -> dict[str, list[Occurrence]]:
    out = defaultdict(list)
    for o in occs:
        out[o.term].append(o)
    return dict(sorted(out.items()))


def control_baseline(controls: dict[str, list[Occurrence]], domains: tuple[str, ...],
                     features: dict[str, dict[int, np.ndarray]], cfg: dict) -> list[tuple]:
    """Scores of the control terms on exactly these domains: (term, representation, macro-F1,
    occurrences). A control that misses one of the domains is left out."""
    rows = []
    for term, items in controls.items():
        result = score([o for o in items if o.domain in domains], features, cfg)
        if result is not None and result[0] == domains:
            rows.extend((term, name, f1, result[1]) for name, f1 in result[2].items())
    return rows


def probe(occs: list[Occurrence], features: dict[str, dict[int, np.ndarray]],
          cfg: dict) -> tuple[list[tuple], list[tuple]]:
    """Candidate rows (term, representation, macro-F1, occurrences, domains, control F1, gain) and
    control rows (domains, term, representation, macro-F1, occurrences). The control F1 is the mean
    score of the control terms on the candidate's domains, so the gain is what the candidate's
    senses add beyond domain vocabulary and writing style."""
    controls = by_term([o for o in occs if o.control])
    baselines: dict[tuple[str, ...], dict[str, float]] = {}
    rows, control_rows, skipped = [], [], []
    for term, items in by_term([o for o in occs if not o.control]).items():
        result = score(items, features, cfg)
        if result is None:
            skipped.append(term)
            continue
        domains, n, f1 = result
        if domains not in baselines:
            found = control_baseline(controls, domains, features, cfg)
            control_rows.extend((",".join(domains), *r) for r in found)
            means = defaultdict(list)
            for _, name, value, _ in found:
                means[name].append(value)
            baselines[domains] = {name: sum(v) / len(v) for name, v in means.items()}
        for name, value in f1.items():
            base = baselines[domains].get(name)
            rows.append((term, name, value, n, len(domains), base, None if base is None else value - base))
    if skipped:
        log.info("vectors probe: %d terms skipped (fewer than two domains with %d repositories)",
                 len(skipped), cfg["cv_folds"])
    return rows, control_rows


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
    rows, control_rows = probe(occs, load_features(settings, occs, cfg["window"]), cfg)
    for table in ("probe_scores", "control_scores"):
        store.reset(table)
    count = store.replace_all("probe_scores", COLUMNS, rows)
    store.replace_all("control_scores", CONTROL_COLUMNS, control_rows)
    log.info("vectors probe: %d scores; mean macro-F1 %s; mean gain over controls %s", count,
             means(rows, 2), means([r for r in rows if r[6] is not None], 6))
    return count


def means(rows: list[tuple], column: int) -> dict[str, float]:
    values = defaultdict(list)
    for r in rows:
        values[r[1]].append(r[column])
    return {name: round(sum(v) / len(v), 3) for name, v in sorted(values.items())}
