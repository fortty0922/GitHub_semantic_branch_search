import json
import logging
from collections.abc import Callable

import numpy as np

from sbs.common.store import Store
from sbs.vectors import arrays, device

log = logging.getLogger("sbs")

Embedder = Callable[[list[str]], np.ndarray]
CHUNK = 10000

SQL = ("SELECT d.repo_id, r.description, r.topics, c.text FROM dedup d "
       "JOIN repos r ON r.id = d.repo_id JOIN docs_clean c ON c.repo_id = d.repo_id "
       "WHERE d.status = 'kept' ORDER BY d.repo_id")


def repo_text(description: str | None, topics: str | None, readme: str, max_chars: int) -> str:
    parts = [description or "", " ".join(json.loads(topics)) if topics else "", readme[:max_chars]]
    return "\n".join(p for p in parts if p)


def st_embedder(cfg: dict) -> Embedder:
    from sentence_transformers import SentenceTransformer

    dev = device.resolve(cfg["device"])
    model = SentenceTransformer(cfg["model"], device=dev)
    if cfg["fp16"] and dev.startswith("cuda"):
        model = model.half()
    return lambda texts: model.encode(texts, batch_size=cfg["batch_size"], normalize_embeddings=True,
                                      convert_to_numpy=True, show_progress_bar=False)


def embed(store: Store, embedder: Embedder, max_chars: int) -> tuple[list[int], np.ndarray]:
    """Embeddings of every kept repository (test ones too: the encoder is pretrained, nothing is
    fitted, and retrieval searches the whole corpus)."""
    ids, chunks, texts = [], [], []
    for repo_id, description, topics, readme in store.iter_rows(SQL):
        ids.append(repo_id)
        texts.append(repo_text(description, topics, readme, max_chars))
        if len(texts) >= CHUNK:
            chunks.append(np.asarray(embedder(texts)))
            texts = []
            log.info("vectors embed: %d repositories", len(ids))
    if texts:
        chunks.append(np.asarray(embedder(texts)))
    return ids, np.vstack(chunks) if chunks else np.zeros((0, 0), dtype=np.float32)


def run(store: Store, settings: dict, embedder: Embedder | None = None) -> int:
    cfg = settings["experiment"]["vectors"]["embeddings"]
    ids, matrix = embed(store, embedder or st_embedder(cfg), cfg["max_chars"])
    arrays.save(arrays.vectors_dir(settings) / arrays.REPOS, ids, matrix)
    log.info("vectors embed: %d repository embeddings", len(ids))
    return len(ids)
