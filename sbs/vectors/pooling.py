import numpy as np


def span_mean(hidden: np.ndarray, word_ids: list[int | None], start: int, end: int) -> np.ndarray | None:
    """Mean of the hidden states of the subword tokens belonging to words start..end-1; None when
    truncation cut all of them off. Special tokens (word id None) never count."""
    positions = [i for i, w in enumerate(word_ids) if w is not None and start <= w < end]
    if not positions:
        return None
    return hidden[positions].mean(axis=0)
