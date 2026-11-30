from collections.abc import Callable, Iterator
from pathlib import Path

from sbs.common.store import Store
from sbs.corpus import split, tokens

Docs = Callable[[], Iterator[tuple[str, list[list[str]]]]]
Repos = Callable[[], Iterator[tuple[int, str, list[list[str]]]]]


def train_set(store: Store, settings: dict) -> set[int]:
    path = Path(settings["experiment"]["paths"]["test_set"])
    if not path.exists():
        raise FileNotFoundError(f"{path} not found; run `corpus split` first")
    return split.train_ids(store, path)


def train_repos(store: Store, settings: dict) -> Repos:
    """A re-iterable stream of (repo_id, domain, sentences) over the training repositories."""
    ids = train_set(store, settings)
    sql = ("SELECT t.repo_id, l.domain, t.text FROM tokens t JOIN labels l ON l.repo_id = t.repo_id "
           "ORDER BY t.repo_id")

    def repos():
        for repo_id, domain, text in store.iter_rows(sql):
            if repo_id in ids:
                yield repo_id, domain, tokens.deserialize(text)

    return repos


def train_docs(store: Store, settings: dict) -> Docs:
    """A re-iterable stream of (domain, sentences) over the training repositories."""
    repos = train_repos(store, settings)
    return lambda: ((domain, sentences) for _, domain, sentences in repos())


def train_texts(store: Store, settings: dict) -> Iterator[str]:
    """The cleaned (not lower-cased) README text of each training repository."""
    ids = train_set(store, settings)
    for repo_id, text in store.iter_rows("SELECT repo_id, text FROM docs_clean ORDER BY repo_id"):
        if repo_id in ids:
            yield text


def sentences(docs: Docs) -> Callable[[], Iterator[list[str]]]:
    return lambda: (s for _, doc in docs() for s in doc)
