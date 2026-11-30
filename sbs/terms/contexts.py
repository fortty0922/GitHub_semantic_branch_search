import math
from collections import Counter, defaultdict
from collections.abc import Iterator

from sbs.terms.ngrams import Gram, is_word
from sbs.terms.training import Docs


class Matcher:
    """Finds every occurrence of a set of terms in a sentence, overlapping ones included."""

    def __init__(self, terms: set[Gram]):
        self.terms = terms
        self.prefixes = {g[:k] for g in terms for k in range(1, len(g) + 1)}
        self.max_n = max(map(len, terms), default=0)

    def find(self, sentence: list[str]) -> Iterator[tuple[int, int]]:
        for i in range(len(sentence)):
            for n in range(1, min(self.max_n, len(sentence) - i) + 1):
                g = tuple(sentence[i:i + n])
                if g not in self.prefixes:
                    break
                if g in self.terms:
                    yield i, i + n


def occurrences(docs: Docs, matcher: Matcher) -> tuple[dict[str, Counter], dict[str, Counter], dict[str, float]]:
    """Occurrence and repository counts of each term per domain (each document is one repository),
    and the idf log(N / count) of every word."""
    occ: dict[str, Counter] = defaultdict(Counter)
    repos: dict[str, Counter] = defaultdict(Counter)
    words: Counter = Counter()
    total = 0
    for domain, sentences in docs():
        found = set()
        for s in sentences:
            total += len(s)
            words.update(w for w in s if is_word(w))
            for a, b in matcher.find(s):
                term = " ".join(s[a:b])
                occ[term][domain] += 1
                found.add(term)
        for term in found:
            repos[term][domain] += 1
    return occ, repos, {w: math.log(total / c) for w, c in words.items()}


def context_words(docs: Docs, matcher: Matcher, wanted: dict[str, set[str]],
                  window: int) -> dict[str, dict[str, tuple[Counter, Counter]]]:
    """Words within `window` tokens of each occurrence in the same sentence, for the wanted
    (term, domain) pairs only, split into two halves by alternating occurrences; stop words,
    numbers and the occurrence itself are left out."""
    ctx: dict[str, dict[str, tuple[Counter, Counter]]] = defaultdict(dict)
    seen: Counter = Counter()
    for domain, sentences in docs():
        for s in sentences:
            for a, b in matcher.find(s):
                term = " ".join(s[a:b])
                if domain not in wanted.get(term, ()):
                    continue
                halves = ctx[term].setdefault(domain, (Counter(), Counter()))
                halves[seen[term, domain] % 2].update(
                    w for w in s[max(0, a - window):a] + s[b:b + window] if is_word(w))
                seen[term, domain] += 1
    return ctx


def top_k(counts: Counter, k: int, idf: dict[str, float]) -> set[str]:
    """The k context words with the highest count x idf, so words common everywhere drop out."""
    return {w for w, _ in sorted(counts.items(), key=lambda wc: (-wc[1] * idf.get(wc[0], 0.0), wc[0]))[:k]}


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def divergence(halves: dict[str, tuple[set[str], set[str]]]) -> tuple[float, float, float]:
    """(divergence, mean within, mean between) of one term's per-domain half sets.

    within(d) is the Jaccard of a domain's two halves; between(a, b) the mean Jaccard of the four
    cross-domain half pairs. A pair's similarity between / sqrt(within(a) within(b)) is capped at
    one; divergence is one minus the mean over domain pairs whose within values are both positive,
    so a term whose contexts are scattered even inside one domain is not taken as divergent.
    """
    domains = sorted(halves)
    within = {d: jaccard(*halves[d]) for d in domains}
    sims, betweens = [], []
    for i, a in enumerate(domains):
        for b in domains[i + 1:]:
            between = sum(jaccard(x, y) for x in halves[a] for y in halves[b]) / 4
            betweens.append(between)
            if within[a] > 0 and within[b] > 0:
                sims.append(min(1.0, between / math.sqrt(within[a] * within[b])))
    mean_within = sum(within.values()) / len(within)
    mean_between = sum(betweens) / len(betweens)
    return (1 - sum(sims) / len(sims) if sims else 0.0), mean_within, mean_between
