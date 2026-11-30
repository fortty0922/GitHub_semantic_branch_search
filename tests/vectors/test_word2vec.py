import pytest

from sbs.vectors import word2vec


def test_merge_takes_longest_match():
    terms = {("machine", "learning"), ("machine", "learning", "pipeline")}
    s = "a machine learning pipeline and machine learning".split()
    assert word2vec.merge(s, terms, 3) == ["a", "machine_learning_pipeline", "and", "machine_learning"]


def test_corpus_is_restartable():
    c = word2vec.Corpus(lambda: iter([["machine", "learning", "x"]]), ["machine learning", "x"])
    assert list(c) == list(c) == [["machine_learning", "x"]]


def test_train_gives_merged_term_vectors(tmp_path):
    pytest.importorskip("gensim")
    cfg = {"vector_size": 8, "window": 2, "min_count": 1, "negative": 2, "epochs": 2, "workers": 1, "seed": 0}
    corpus = word2vec.Corpus(lambda: iter([["machine", "learning", "pipeline"]] * 5 + [[]]), ["machine learning"])
    path = tmp_path / "corpus.txt"
    word2vec.write_corpus(corpus, path)
    assert path.read_text(encoding="utf-8").splitlines() == ["machine_learning pipeline"] * 5
    wv = word2vec.train(path, cfg)
    assert "machine_learning" in wv and wv.vector_size == 8
