from sbs.terms import ngrams


def test_spans_split_on_stop_words_and_numbers():
    s = "the machine learning pipeline is in 2024 fast".split()
    assert [s[a:b] for a, b in ngrams.spans(s)] == [["machine", "learning", "pipeline"], ["fast"]]


def test_frequent_is_level_wise_and_never_crosses_stop_words():
    sents = [["machine", "learning", "of", "data"]] * 3 + [["deep", "learning"]]
    counts, total = ngrams.frequent(lambda: sents, max_n=3, min_count=2)
    assert total == 14
    assert counts[("machine", "learning")] == 3
    assert ("deep", "learning") not in counts
    assert not any("of" in g for g in counts)
    assert all(g[:-1] in counts and g[1:] in counts for g in counts if len(g) > 1)


def test_neighbours_mark_sentence_edges():
    sents = [["a", "kernel", "panic"], ["kernel", "panic", "now"]]
    left, right = ngrams.neighbours(lambda: sents, {("kernel",), ("kernel", "panic")}, max_n=2)
    assert left[("kernel", "panic")] == {"a": 1, ngrams.BOUNDARY: 1}
    assert right[("kernel", "panic")] == {ngrams.BOUNDARY: 1, "now": 1}


def test_frequent_skips_repeated_tokens():
    sents = [["yes", "yes", "yes", "docker", "docker", "compose"]] * 3
    counts, _ = ngrams.frequent(lambda: sents, max_n=3, min_count=2)
    assert ("yes", "yes") not in counts and ("docker", "docker", "compose") not in counts
    assert ("docker", "compose") in counts
