import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

STOP_WORDS = frozenset(ENGLISH_STOP_WORDS)
NUMBER = re.compile(r"[0-9.\-_']+")
BOUNDARY = None

Gram = tuple[str, ...]
Sentences = Callable[[], Iterable[list[str]]]


def is_word(token: str) -> bool:
    return token not in STOP_WORDS and not NUMBER.fullmatch(token)


def spans(sentence: list[str]) -> Iterator[tuple[int, int]]:
    """Maximal runs of words; stop words and numbers are boundaries."""
    start = None
    for i, token in enumerate(sentence):
        if is_word(token):
            if start is None:
                start = i
        elif start is not None:
            yield start, i
            start = None
    if start is not None:
        yield start, len(sentence)


def frequent(sentences: Sentences, max_n: int, min_count: int) -> tuple[dict[Gram, int], int]:
    """Counts of every n-gram (n <= max_n) inside a span reaching min_count, and the total token count.

    Level-wise: an n-gram is counted only when its (n-1)-prefix and suffix are frequent, so every
    contiguous part of a returned n-gram is returned too. N-grams repeating a token (table residue
    such as "yes yes yes") are never counted.
    """
    found: dict[Gram, int] = {}
    total = 0
    prev: set[Gram] = set()
    for n in range(1, max_n + 1):
        counts: Counter = Counter()
        for s in sentences():
            if n == 1:
                total += len(s)
            for a, b in spans(s):
                for i in range(a, b - n + 1):
                    g = tuple(s[i:i + n])
                    if n == 1 or (g[:-1] in prev and g[1:] in prev and len(set(g)) == n):
                        counts[g] += 1
        prev = {g for g, c in counts.items() if c >= min_count}
        if not prev:
            break
        found.update((g, counts[g]) for g in prev)
    return found, total


def neighbours(sentences: Sentences, grams: set[Gram], max_n: int) -> tuple[dict[Gram, Counter], dict[Gram, Counter]]:
    """Left and right neighbour tokens of each gram; a sentence edge is counted under BOUNDARY."""
    left: dict[Gram, Counter] = defaultdict(Counter)
    right: dict[Gram, Counter] = defaultdict(Counter)
    for s in sentences():
        for a, b in spans(s):
            for i in range(a, b):
                for n in range(1, min(max_n, b - i) + 1):
                    g = tuple(s[i:i + n])
                    if g not in grams:
                        break
                    left[g][s[i - 1] if i > 0 else BOUNDARY] += 1
                    right[g][s[i + n] if i + n < len(s) else BOUNDARY] += 1
    return left, right
