from sbs.terms import training
from sbs.vectors import occurrences
from tests.vectors.conftest import build, corpus


def test_sample_caps_each_domain_and_keeps_compared_domains_only():
    repos = lambda: iter(corpus())
    found = occurrences.sample(repos, [("pipeline", ["ops"])], max_per_domain=3, seed=0)
    assert len(found) == 3 and {o.domain for o in found} == {"ops"}
    assert [o.occ_id for o in found] == [0, 1, 2]
    assert found == occurrences.sample(repos, [("pipeline", ["ops"])], max_per_domain=3, seed=0)
    assert all(o.sentence[o.start:o.end] == ["pipeline"] for o in found)


def test_run_reads_training_repositories_only(store, tmp_path):
    settings = build(store, tmp_path)
    assert occurrences.run(store, settings) == 18
    loaded = occurrences.load(store)
    assert 99 not in {o.repo_id for o in loaded}
    assert sum(o.domain == "ml" for o in loaded) == 12
    assert {o.repo_id for o in loaded} <= training.train_set(store, settings)
