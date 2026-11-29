from collections.abc import Callable, Iterator
from pathlib import Path

from sbs.common.store import Store
from sbs.corpus import split, tokens

Docs = Callable[[], Iterator[tuple[str, list[list[str]]]]]


def train_docs(store: Store, settings: dict) -> Docs:
    """A re-iterable stream of (domain, sentences) over the training repositories."""
    path = Path(settings["experiment"]["paths"]["test_set"])
    if not path.exists():
        raise FileNotFoundError(f"{path} not found; run `corpus split` first")
    ids = split.train_ids(store, path)
    sql = ("SELECT t.repo_id, l.domain, t.text FROM tokens t JOIN labels l ON l.repo_id = t.repo_id "
           "ORDER BY t.repo_id")

    def docs():
        for repo_id, domain, text in store.iter_rows(sql):
            if repo_id in ids:
                yield domain, tokens.deserialize(text)

    return docs


def sentences(docs: Docs) -> Callable[[], Iterator[list[str]]]:
    return lambda: (s for _, doc in docs() for s in doc)
