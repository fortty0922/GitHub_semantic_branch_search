import numpy as np

from sbs.vectors import arrays, contextual, occurrences
from tests.vectors.conftest import build, domain_encoder


def test_vectors_drop_occurrences_cut_off():
    occ = occurrences.Occurrence(0, "pipeline", "ml", 1, ["a", "pipeline"], 1, 2)
    cut = occurrences.Occurrence(1, "pipeline", "ml", 1, ["a", "long", "pipeline"], 2, 3)
    encode = lambda batch: [(np.ones((4, 2)), [None, 0, 1, None]), (np.ones((3, 2)), [None, 0, None])]
    ids, matrix = contextual.vectors([occ, cut], encode, batch_size=2)
    assert ids == [0] and matrix.shape == (1, 2)


def test_run_saves_vectors_aligned_with_occurrences(store, tmp_path):
    settings = build(store, tmp_path)
    occurrences.run(store, settings)
    assert contextual.run(store, settings, domain_encoder) == 18 + 2
    ids, matrix = arrays.load(tmp_path / "vectors" / arrays.OCCURRENCES)
    loaded = occurrences.load(store)
    assert sorted(ids.tolist()) == [o.occ_id for o in loaded]
    domains = {o.occ_id: o.domain for o in loaded if not o.control}
    assert all((v[0] > 0) == (domains[i] == "ml") for i, v in zip(ids.tolist(), matrix) if i in domains)
