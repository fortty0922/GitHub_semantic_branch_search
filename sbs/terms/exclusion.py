import re
from collections import Counter
from collections.abc import Iterable

from sbs.terms.ngrams import Gram

WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*")
SENTENCE_START = ".!?:;#*-|>"


def titlecase_shares(texts: Iterable[str], words: set[str]) -> tuple[dict[str, float], Counter]:
    """Share of each word's mid-sentence occurrences written in title case (Robert, not ROBERT or
    robert) in the original text, and the number of mid-sentence occurrences seen."""
    title: Counter = Counter()
    seen: Counter = Counter()
    for text in texts:
        for line in text.split("\n"):
            for m in WORD.finditer(line):
                word = m.group(0)
                lower = word.lower()
                if lower not in words:
                    continue
                before = line[:m.start()].rstrip()
                if not before or before[-1] in SENTENCE_START:
                    continue
                seen[lower] += 1
                if word[0].isupper() and word[1:].islower():
                    title[lower] += 1
    return {w: title[w] / n for w, n in seen.items()}, seen


def is_excluded(g: Gram, cfg: dict, shares: dict[str, float], seen: Counter) -> bool:
    """Not a term: a configured junk token anywhere in it, a word with an underscore (emoji codes
    and identifiers such as heavy_check_mark), a single word shorter than `min_length` unless kept,
    or a single word mostly written in title case mid-sentence (a personal name)."""
    if any(t in cfg["exclude"] or "_" in t for t in g):
        return True
    if len(g) > 1:
        return False
    word = g[0]
    if len(word) < cfg["min_length"] and word not in cfg["keep_short"]:
        return True
    return seen.get(word, 0) >= cfg["min_count"] and shares.get(word, 0.0) >= cfg["max_titlecase"]
