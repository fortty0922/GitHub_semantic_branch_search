import logging
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from sbs.common.store import Store
from sbs.terms import training
from sbs.terms.ngrams import Gram
from sbs.vectors import arrays

log = logging.getLogger("sbs")

CORPUS_FILE = "word2vec_corpus.txt"


def token(term: str) -> str:
    return term.replace(" ", "_")


def merge(sentence: list[str], terms: set[Gram], max_n: int) -> list[str]:
    """Each multi-word term becomes one token, longest match first, scanning left to right."""
    out, i = [], 0
    while i < len(sentence):
        for n in range(min(max_n, len(sentence) - i), 1, -1):
            if tuple(sentence[i:i + n]) in terms:
                out.append("_".join(sentence[i:i + n]))
                i += n
                break
        else:
            out.append(sentence[i])
            i += 1
    return out


class Corpus:
    """A restartable iterable of merged sentences, as gensim reads the corpus once per epoch."""

    def __init__(self, sentences: Callable[[], Iterable[list[str]]], terms: list[str]):
        self.sentences = sentences
        self.terms = {tuple(t.split(" ")) for t in terms if " " in t}
        self.max_n = max(map(len, self.terms), default=1)

    def __iter__(self) -> Iterator[list[str]]:
        for s in self.sentences():
            yield merge(s, self.terms, self.max_n) if self.terms else s


def write_corpus(corpus: Iterable[list[str]], path: Path) -> None:
    """One space-separated sentence per line. gensim reads the corpus from its own threads, which
    cannot use the SQLite connection, so training reads this file instead."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for s in corpus:
            if s:
                f.write(" ".join(s) + "\n")


def train(corpus_file: Path, cfg: dict):
    from gensim.models import Word2Vec

    model = Word2Vec(corpus_file=str(corpus_file), sg=1, vector_size=cfg["vector_size"],
                     window=cfg["window"], min_count=cfg["min_count"], negative=cfg["negative"],
                     epochs=cfg["epochs"], workers=cfg["workers"], seed=cfg["seed"])
    return model.wv


def load(settings: dict):
    from gensim.models import KeyedVectors

    path = arrays.vectors_dir(settings) / arrays.WORD2VEC
    if not path.exists():
        raise FileNotFoundError(f"{path} not found; run `vectors word2vec` first")
    return KeyedVectors.load(str(path))


def run(store: Store, settings: dict) -> int:
    cfg = settings["experiment"]["vectors"]["word2vec"]
    corpus = Corpus(training.sentences(training.train_docs(store, settings)), store.terms())
    root = arrays.vectors_dir(settings)
    corpus_file = root / CORPUS_FILE
    write_corpus(corpus, corpus_file)
    try:
        wv = train(corpus_file, cfg)
    finally:
        corpus_file.unlink(missing_ok=True)
    path = root / arrays.WORD2VEC
    wv.save(str(path))
    log.info("vectors word2vec: %d words, saved to %s", len(wv), path)
    return len(wv)
