from sbs.common.store import Store
from sbs.vectors import clustering, contextual, embeddings, occurrences, sense_probe, word2vec

VECTORS_STEPS = ("occurrences", "word2vec", "contextual", "embed", "probe", "cluster", "all")
ALL = ("occurrences", "word2vec", "contextual", "embed", "probe", "cluster")


def run_step(step: str, store: Store, settings: dict, encoder=None, embedder=None) -> None:
    if step == "occurrences":
        occurrences.run(store, settings)
    elif step == "word2vec":
        word2vec.run(store, settings)
    elif step == "contextual":
        contextual.run(store, settings, encoder)
    elif step == "embed":
        embeddings.run(store, settings, embedder)
    elif step == "probe":
        sense_probe.run(store, settings)
    elif step == "cluster":
        clustering.run(store, settings)
