import logging
import random
from collections import defaultdict
from dataclasses import dataclass

from sbs.common.store import Store
from sbs.terms import training
from sbs.terms.contexts import Matcher
from sbs.terms.training import Repos

log = logging.getLogger("sbs")

COLUMNS = ("occ_id", "term", "domain", "repo_id", "sentence", "start", "end")


@dataclass(frozen=True)
class Occurrence:
    occ_id: int
    term: str
    domain: str
    repo_id: int
    sentence: list[str]
    start: int
    end: int


def sample(repos: Repos, candidates: list[tuple[str, list[str]]], max_per_domain: int,
           seed: int) -> list[Occurrence]:
    """At most `max_per_domain` occurrences of each candidate in each of its compared domains,
    drawn uniformly by reservoir sampling, ordered by (term, domain, repo_id, position)."""
    wanted = {term: set(domains) for term, domains in candidates}
    matcher = Matcher({tuple(t.split(" ")) for t in wanted})
    rng = random.Random(seed)
    reservoirs: dict[tuple[str, str], list] = defaultdict(list)
    seen: dict[tuple[str, str], int] = defaultdict(int)
    for repo_id, domain, sentences in repos():
        for s in sentences:
            for a, b in matcher.find(s):
                term = " ".join(s[a:b])
                if domain not in wanted.get(term, ()):
                    continue
                key = term, domain
                item = (repo_id, s, a, b)
                seen[key] += 1
                if len(reservoirs[key]) < max_per_domain:
                    reservoirs[key].append(item)
                else:
                    j = rng.randrange(seen[key])
                    if j < max_per_domain:
                        reservoirs[key][j] = item
    out = []
    for (term, domain), items in sorted(reservoirs.items()):
        for repo_id, s, a, b in sorted(items, key=lambda x: (x[0], x[2], x[1])):
            out.append(Occurrence(len(out), term, domain, repo_id, s, a, b))
    return out


def load(store: Store) -> list[Occurrence]:
    rows = store.db.execute(f"SELECT {','.join(COLUMNS)} FROM term_occurrences ORDER BY occ_id")
    return [Occurrence(i, t, d, r, s.split(" "), a, b) for i, t, d, r, s, a, b in rows]


def run(store: Store, settings: dict) -> int:
    cfg = settings["experiment"]["vectors"]["occurrences"]
    candidates = store.candidates(cfg["max_terms"])
    if not candidates:
        raise RuntimeError("term_candidates is empty; run `terms filter` first")
    found = sample(training.train_repos(store, settings), candidates, cfg["max_per_domain"], cfg["seed"])
    store.reset("term_occurrences")
    count = store.replace_all("term_occurrences", COLUMNS, (
        (o.occ_id, o.term, o.domain, o.repo_id, " ".join(o.sentence), o.start, o.end) for o in found))
    log.info("vectors occurrences: %d occurrences of %d candidates", count, len({o.term for o in found}))
    return count
