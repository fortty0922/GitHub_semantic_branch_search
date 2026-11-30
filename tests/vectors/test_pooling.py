import numpy as np

from sbs.vectors import pooling


def test_span_mean_over_term_subwords_only():
    hidden = np.array([[9.0], [1.0], [3.0], [5.0], [9.0]])
    word_ids = [None, 0, 1, 1, None]
    assert pooling.span_mean(hidden, word_ids, 1, 2).tolist() == [4.0]
    assert pooling.span_mean(hidden, word_ids, 0, 2).tolist() == [3.0]


def test_span_mean_none_when_truncated():
    assert pooling.span_mean(np.zeros((3, 1)), [None, 0, None], 2, 3) is None
