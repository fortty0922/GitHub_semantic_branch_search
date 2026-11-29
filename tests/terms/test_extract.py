import math
from collections import Counter

from sbs.terms import extract
from sbs.terms.ngrams import BOUNDARY

CFG = {"max_n": 3, "min_count": 3, "min_pmi": 0.5, "min_entropy": 0.5}
LEFT = ["use", "train", "build", "love", "study", "teach"]
RIGHT = ["models", "code", "tools", "papers", "courses", "jobs"]


def corpus():
    sents = [[l, "machine", "learning", r] for l in LEFT for r in RIGHT]
    sents += [["acme", "widget", "corp", "rocks"]] * 10
    sents += [[w] for w in LEFT + RIGHT for _ in range(6)]
    return sents


def test_entropy_counts_each_boundary_as_distinct():
    assert extract.entropy(Counter({"a": 2})) == 0.0
    assert math.isclose(extract.entropy(Counter({BOUNDARY: 2})), math.log(2))


def test_pmi_takes_minimum_over_splits():
    counts = {("a",): 10, ("b",): 10, ("c",): 100, ("a", "b"): 5, ("b", "c"): 5, ("a", "b", "c"): 5}
    total = 1000
    assert math.isclose(extract.pmi(("a", "b", "c"), counts, total),
                        min(math.log(5 * total / (10 * 5)), math.log(5 * total / (5 * 100))))


def test_varied_collocation_extracted_fixed_fragment_rejected():
    found = extract.extract(lambda: corpus(), CFG)
    assert ("machine", "learning") in found
    assert found[("machine", "learning")]["count"] == 36
    assert ("acme", "widget") not in found
    assert ("widget", "corp") not in found
    assert found[("models",)]["pmi"] is None
