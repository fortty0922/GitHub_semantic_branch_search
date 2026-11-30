import importlib.util

import pytest

from sbs.vectors import steps
from tests.vectors.conftest import build, domain_encoder, text_embedder

HAVE_GENSIM = importlib.util.find_spec("gensim") is not None


def test_all_steps_write_every_table(store, tmp_path):
    settings = build(store, tmp_path)
    for step in steps.ALL:
        if step == "word2vec" and not HAVE_GENSIM:
            continue
        steps.run_step(step, store, settings, encoder=domain_encoder, embedder=text_embedder)
    count = lambda t: store.db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    assert count("term_occurrences") == 18 + 2
    reps = {r[0] for r in store.db.execute("SELECT representation FROM probe_scores")}
    assert "contextual" in reps and (not HAVE_GENSIM or {"word2vec", "word2vec_term"} <= reps)
    f1 = store.db.execute("SELECT macro_f1 FROM probe_scores WHERE representation = 'contextual'").fetchone()[0]
    assert f1 == pytest.approx(1.0)
    assert count("repo_cluster") == 13 and count("cluster_choice") > 0 and count("term_clusters") == 1
