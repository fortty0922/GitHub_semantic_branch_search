import json
import logging
from collections import Counter

import numpy as np

from sbs.common.store import Store
from sbs.terms import contexts, training
from sbs.terms.training import Docs

log = logging.getLogger("sbs")


def comparable(occ: dict[str, Counter], repos: dict[str, Counter], cfg: dict) -> dict[str, dict[str, int]]:
    """Per term, the domains where it occurs at least `min_domain_count` times in at least
    `min_domain_repos` repositories, for terms with at least `min_domains` such domains."""
    out = {}
    for term, counts in occ.items():
        kept = {d: c for d, c in counts.items()
                if c >= cfg["min_domain_count"] and repos[term][d] >= cfg["min_domain_repos"]}
        if len(kept) >= cfg["min_domains"]:
            out[term] = kept
    return out


def tfidf_scores(occ: dict[str, Counter]) -> dict[str, float]:
    """Reported only, not used for ranking. Each domain is one document of term counts. A term's
    relative frequencies across domains are normalised to sum to one, so its score
    max(share) * idf does not grow with its overall frequency; a term spread evenly over many
    domains scores lowest."""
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
    occ, repos, background = contexts.occurrences(docs, matcher)
    if not occ:
        return []
    compared = comparable(occ, repos, cfg)
    ctx = contexts.context_words(docs, matcher, {t: set(ds) for t, ds in compared.items()}, cfg["window"])
    scores = tfidf_scores(occ)
    k = cfg["context_top_k"]
    out = []
    for term, counts in compared.items():
        halves = {d: tuple(contexts.top_k(h, k, background, d) for h in ctx[term][d]) for d in counts}
        stable = {d: h for d, h in halves.items() if contexts.jaccard(*h) >= cfg["min_within"]}
        if len(stable) < cfg["min_domains"]:
            continue
        div, within, between = contexts.divergence(stable)
        if div >= cfg["min_divergence"]:
            domain_repos = {d: repos[term][d] for d in sorted(stable)}
            out.append({"term": term, "domain_counts": {d: counts[d] for d in sorted(stable)},
                        "domain_repos": domain_repos, "support": sum(domain_repos.values()),
                        "within_jaccard": within, "between_jaccard": between, "divergence": div,
                        "tfidf": scores[term]})
    out.sort(key=lambda e: (-e["divergence"], -e["support"], e["term"]))
    for rank, e in enumerate(out, 1):
        e["rank"] = rank
    return out


COLUMNS = ("term", "domain_counts", "domain_repos", "support", "within_jaccard", "between_jaccard",
           "divergence", "tfidf", "rank")
JSON_COLUMNS = {"domain_counts", "domain_repos"}


def run(store: Store, settings: dict) -> int:
    cfg = settings["experiment"]["terms"]["filter"]
    found = candidates(training.train_docs(store, settings), store.terms(), cfg)
    store.reset("term_candidates")
    count = store.replace_all(
        "term_candidates", COLUMNS,
        (tuple(json.dumps(e[c]) if c in JSON_COLUMNS else e[c] for c in COLUMNS) for e in found))
    log.info("terms filter: %d polysemy candidates, top %s", count, [e["term"] for e in found[:10]])
    return count
