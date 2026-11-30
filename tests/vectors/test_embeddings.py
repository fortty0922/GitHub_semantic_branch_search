from sbs.vectors import arrays, embeddings
from tests.vectors.conftest import build, text_embedder


def test_repo_text_joins_fields_and_truncates_readme():
    assert embeddings.repo_text("desc", '["a", "b"]', "readme text", 6) == "desc\na b\nreadme"
    assert embeddings.repo_text(None, None, "r", 10) == "r"


def test_run_embeds_every_kept_repository(store, tmp_path):
    settings = build(store, tmp_path)
    assert embeddings.run(store, settings, text_embedder) == 13
    ids, matrix = arrays.load(tmp_path / "vectors" / arrays.REPOS)
    assert 99 in ids.tolist() and matrix.shape == (13, 2)
