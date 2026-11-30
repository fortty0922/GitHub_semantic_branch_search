import logging
import random
from collections import defaultdict
from dataclasses import dataclass

from sbs.common.store import Store
from sbs.terms import training
from sbs.terms.contexts import Matcher
from sbs.terms.training import Repos

log = logging.getLogger("sbs")

COLUMNS = ("occ_id", "term", "domain", "repo_id", "sentence", "start", "end", "control")


@dataclass(frozen=True)
class Occurrence:
    occ_id: int
    term: str
    domain: str
    repo_id: int
    sentence: list[str]
    start: int
    end: int
    control: bool = False


def sample(repos: Repos, wanted_terms: list[tuple[str, list[str]]], max_per_domain: int, seed: int,
           controls: frozenset[str] = frozenset()) -> list[Occurrence]:
    """At most `max_per_domain` occurrences of each term in each of its wanted domains, drawn
    uniformly by reservoir sampling, ordered by (term, domain, repo_id, position). Terms in
    `controls` are flagged as control terms."""
    wanted = {term: set(domains) for term, domains in wanted_terms}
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
            out.append(Occurrence(len(out), term, domain, repo_id, s, a, b, term in controls))
    return out


def with_controls(candidates: list[tuple[str, list[str]]], controls: list[str]) -> tuple[list, frozenset[str]]:
    """Candidates plus the control terms, each control wanted in every domain any candidate is
    compared in. A control that is also a candidate is not used as a control."""
    names = {term for term, _ in candidates}
    clash = sorted(set(controls) & names)
    if clash:
        log.info("vectors occurrences: control terms that are candidates, not used as controls: %s", clash)
    kept = sorted(set(controls) - names)
    domains = sorted({d for _, ds in candidates for d in ds})
    return candidates + [(c, domains) for c in kept], frozenset(kept)


def load(store: Store) -> list[Occurrence]:
    rows = store.db.execute(f"SELECT {','.join(COLUMNS)} FROM term_occurrences ORDER BY occ_id")
    return [Occurrence(i, t, d, r, s.split(" "), a, b, bool(c)) for i, t, d, r, s, a, b, c in rows]


def run(store: Store, settings: dict) -> int:
    cfg = settings["experiment"]["vectors"]["occurrences"]
    candidates = store.candidates(cfg["max_terms"])
    if not candidates:
        raise RuntimeError("term_candidates is empty; run `terms filter` first")
    wanted, controls = with_controls(candidates, settings["control_terms"]["terms"])
    found = sample(training.train_repos(store, settings), wanted, cfg["max_per_domain"], cfg["seed"], controls)
    store.reset("term_occurrences")
    count = store.replace_all("term_occurrences", COLUMNS, (
        (o.occ_id, o.term, o.domain, o.repo_id, " ".join(o.sentence), o.start, o.end, int(o.control))
        for o in found))
    log.info("vectors occurrences: %d occurrences of %d candidates and %d control terms", count,
             len({o.term for o in found if not o.control}), len({o.term for o in found if o.control}))
    return count
