import logging
import math
from collections import Counter

from sbs.common.store import Store
from sbs.terms import exclusion, ngrams, training
from sbs.terms.ngrams import BOUNDARY, Gram

log = logging.getLogger("sbs")


def entropy(neigh: Counter) -> float:
    """Branching entropy; every sentence edge counts as a distinct neighbour."""
    boundary = neigh.get(BOUNDARY, 0)
    total = sum(neigh.values())
    h = -sum(c / total * math.log(c / total) for t, c in neigh.items() if t is not BOUNDARY)
    return h + boundary / total * math.log(total)


def pmi(g: Gram, counts: dict[Gram, int], total: int) -> float:
    """Minimum over all binary splits of log p(g) / (p(x) p(y))."""
    return min(math.log(counts[g] * total / (counts[g[:k]] * counts[g[k:]])) for k in range(1, len(g)))


def extract(sentences: ngrams.Sentences, cfg: dict) -> dict[Gram, dict]:
    counts, total = ngrams.frequent(sentences, cfg["max_n"], cfg["min_count"])
    cohesive = {}
    for g in counts:
        score = pmi(g, counts, total) if len(g) > 1 else None
        if score is None or score >= cfg["min_pmi"]:
            cohesive[g] = score
    left, right = ngrams.neighbours(sentences, set(counts), cfg["max_n"])
    out = {}
    for g, score in cohesive.items():
        hl, hr = entropy(left[g]), entropy(right[g])
        if hl >= cfg["min_entropy"] and hr >= cfg["min_entropy"]:
            out[g] = {"count": counts[g], "pmi": score, "left_entropy": hl, "right_entropy": hr}
    return out


def drop_excluded(found: dict[Gram, dict], texts, cfg: dict) -> dict[Gram, dict]:
    words = {g[0] for g in found if len(g) == 1}
    shares, seen = exclusion.titlecase_shares(texts, words)
    return {g: e for g, e in found.items() if not exclusion.is_excluded(g, cfg, shares, seen)}


def run(store: Store, settings: dict) -> int:
    cfg = settings["experiment"]["terms"]["extract"]
    found = extract(training.sentences(training.train_docs(store, settings)), cfg)
    kept = drop_excluded(found, training.train_texts(store, settings), cfg)
    log.info("terms extract: %d of %d candidates excluded (junk, short, names)", len(found) - len(kept), len(found))
    found = kept
    store.reset("terms")
    count = store.replace_all(
        "terms", ("term", "n", "count", "pmi", "left_entropy", "right_entropy"),
        ((" ".join(g), len(g), e["count"], e["pmi"], e["left_entropy"], e["right_entropy"])
         for g, e in sorted(found.items())))
    by_n = Counter(len(g) for g in found)
    log.info("terms extract: %d terms, by length %s", count, dict(sorted(by_n.items())))
    return count
