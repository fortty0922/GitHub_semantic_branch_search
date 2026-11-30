import logging
from collections.abc import Callable

import numpy as np

from sbs.common.store import Store
from sbs.vectors import arrays, device, occurrences, pooling
from sbs.vectors.occurrences import Occurrence

log = logging.getLogger("sbs")

# A batch of word lists -> per sentence, its hidden states and the word id of each subword.
Encoder = Callable[[list[list[str]]], list[tuple[np.ndarray, list[int | None]]]]


def hf_encoder(cfg: dict) -> Encoder:
    import torch
    from transformers import AutoModel, AutoTokenizer

    dev = device.resolve(cfg["device"])
    tokenizer = AutoTokenizer.from_pretrained(cfg["model"], use_fast=True)
    model = AutoModel.from_pretrained(cfg["model"]).to(dev).eval()
    if cfg["fp16"] and dev.startswith("cuda"):
        model = model.half()

    layers = cfg["layers"]

    def encode(batch: list[list[str]]):
        enc = tokenizer(batch, is_split_into_words=True, truncation=True, max_length=cfg["max_length"],
                        padding=True, return_tensors="pt")
        with torch.inference_mode():
            states = model(**{k: v.to(dev) for k, v in enc.items()}, output_hidden_states=True).hidden_states
            hidden = torch.stack([states[i].float() for i in layers]).mean(dim=0)
        hidden = hidden.cpu().numpy()
        return [(hidden[i], enc.word_ids(i)) for i in range(len(batch))]

    return encode


def vectors(occs: list[Occurrence], encode: Encoder, batch_size: int) -> tuple[list[int], np.ndarray]:
    """One vector per occurrence: the mean hidden state over the term's subwords. Occurrences
    whose term lies beyond the encoder's maximum length are dropped."""
    ids, rows = [], []
    for i in range(0, len(occs), batch_size):
        batch = occs[i:i + batch_size]
        for o, (hidden, word_ids) in zip(batch, encode([o.sentence for o in batch])):
            v = pooling.span_mean(hidden, word_ids, o.start, o.end)
            if v is not None:
                ids.append(o.occ_id)
                rows.append(v)
    if len(ids) < len(occs):
        log.info("vectors contextual: %d occurrences cut off by max_length, dropped", len(occs) - len(ids))
    return ids, np.vstack(rows) if rows else np.zeros((0, 0), dtype=np.float32)


def run(store: Store, settings: dict, encode: Encoder | None = None) -> int:
    cfg = settings["experiment"]["vectors"]["contextual"]
    occs = occurrences.load(store)
    if not occs:
        raise RuntimeError("term_occurrences is empty; run `vectors occurrences` first")
    ids, matrix = vectors(occs, encode or hf_encoder(cfg), cfg["batch_size"])
    arrays.save(arrays.vectors_dir(settings) / arrays.OCCURRENCES, ids, matrix)
    log.info("vectors contextual: %d occurrence vectors", len(ids))
    return len(ids)
