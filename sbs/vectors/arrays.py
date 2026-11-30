from pathlib import Path

import numpy as np

OCCURRENCES = "occurrences.npz"
REPOS = "repo_embeddings.npz"
WORD2VEC = "word2vec.kv"


def vectors_dir(settings: dict) -> Path:
    return Path(settings["experiment"]["paths"]["vectors_dir"])


def save(path: Path, ids: list[int], vectors: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, ids=np.asarray(ids, dtype=np.int64), vectors=vectors.astype(np.float32))


def load(path: Path) -> tuple[np.ndarray, np.ndarray]:
    if not path.exists():
        raise FileNotFoundError(f"{path} not found; run the vectors step that writes it first")
    with np.load(path) as data:
        return data["ids"], data["vectors"]
