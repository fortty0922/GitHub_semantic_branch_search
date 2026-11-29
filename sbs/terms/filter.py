import json
import logging
from collections import Counter

import numpy as np

from sbs.common.store import Store
from sbs.terms import contexts, training
from sbs.terms.training import Docs

log = logging.getLogger("sbs")


def comparable(occ: dict[str, Counter], cfg: dict) -> dict[str, dict[str, int]]:
    """Per term, the domains where it occurs at least `min_domain_count` times, for terms with at
    least `min_domains` such domains."""
    out = {}
    for term, counts in occ.items():
        kept = {d: c for d, c in counts.items() if c >= cfg["min_domain_count"]}
        if len(kept) >= cfg["min_domains"]:
            out[term] = kept
    return out


def tfidf_scores(occ: dict[str, Counter]) -> dict[str, float]:
    """Each domain is one document of term counts. A term's relative frequencies across domains are
    normalised to sum to one, so its score max(share) * idf does not grow with its overall frequency;
    a term spread evenly over many domains scores lowest."""
    terms = sorted(occ)
    domains = sorted({d for counts in occ.values() for d in counts})
    counts = np.array([[occ[t].get(d, 0) for t in terms] for d in domains], dtype=float)
    tf = counts / counts.sum(axis=1, keepdims=True)
    share = tf / tf.sum(axis=0, keepdims=True)
    df = (counts > 0).sum(axis=0)
    idf = np.log((1 + len(domains)) / (1 + df)) + 1
    return dict(zip(terms, (share.max(axis=0) * idf).tolist()))


def candidates(docs: Docs, terms: list[str], cfg: dict) -> list[dict]:
    matcher = contexts.Matcher({tuple(t.split(" ")) for t in terms})
    occ = contexts.occurrences(docs, matcher)
    if not occ:
        return []
    compared = comparable(occ, cfg)
    ctx = contexts.context_words(docs, matcher, {t: set(ds) for t, ds in compared.items()}, cfg["window"])
    scores = tfidf_scores(occ)
    out = []
    for term, counts in compared.items():
        sets = [contexts.top_k(ctx[term][d], cfg["context_top_k"]) for d in sorted(counts)]
        jaccard = contexts.mean_jaccard(sets)
        if jaccard < cfg["max_jaccard"]:
            out.append({"term": term, "domain_counts": dict(sorted(counts.items())),
                        "jaccard": jaccard, "tfidf": scores[term]})
    out.sort(key=lambda e: (e["tfidf"], e["term"]))
    for rank, e in enumerate(out, 1):
        e["rank"] = rank
    return out


def run(store: Store, settings: dict) -> int:
    cfg = settings["experiment"]["terms"]["filter"]
    found = candidates(training.train_docs(store, settings), store.terms(), cfg)
    store.reset("term_candidates")
    count = store.replace_all(
        "term_candidates", ("term", "domain_counts", "jaccard", "tfidf", "rank"),
        ((e["term"], json.dumps(e["domain_counts"]), e["jaccard"], e["tfidf"], e["rank"]) for e in found))
    log.info("terms filter: %d polysemy candidates, top %s", count, [e["term"] for e in found[:10]])
    return count
