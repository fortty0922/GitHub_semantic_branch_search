from collections import Counter, defaultdict
from collections.abc import Iterator
from itertools import combinations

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


def occurrences(docs: Docs, matcher: Matcher) -> dict[str, Counter]:
    """Occurrence count of each term per domain."""
    occ: dict[str, Counter] = defaultdict(Counter)
    for domain, sentences in docs():
        for s in sentences:
            for a, b in matcher.find(s):
                occ[" ".join(s[a:b])][domain] += 1
    return occ


def context_words(docs: Docs, matcher: Matcher, wanted: dict[str, set[str]], window: int) -> dict[str, dict[str, Counter]]:
    """Words within `window` tokens of each occurrence in the same sentence, for the wanted
    (term, domain) pairs only; stop words, numbers and the occurrence itself are left out."""
    ctx: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    for domain, sentences in docs():
        for s in sentences:
            for a, b in matcher.find(s):
                term = " ".join(s[a:b])
                if domain not in wanted.get(term, ()):
                    continue
                ctx[term][domain].update(w for w in s[max(0, a - window):a] + s[b:b + window] if is_word(w))
    return ctx


def top_k(counts: Counter, k: int) -> set[str]:
    return {w for w, _ in sorted(counts.items(), key=lambda wc: (-wc[1], wc[0]))[:k]}


def mean_jaccard(sets: list[set[str]]) -> float:
    pairs = list(combinations(sets, 2))
    return sum(len(a & b) / len(a | b) if a | b else 1.0 for a, b in pairs) / len(pairs)
