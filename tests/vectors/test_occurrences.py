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
    assert occurrences.run(store, settings) == 18 + 2
    loaded = [o for o in occurrences.load(store) if not o.control]
    assert 99 not in {o.repo_id for o in loaded}
    assert sum(o.domain == "ml" for o in loaded) == 12
    assert {o.repo_id for o in loaded} <= training.train_set(store, settings)


def test_controls_are_wanted_in_every_candidate_domain_and_flagged():
    wanted, controls = occurrences.with_controls([("pipeline", ["ml", "ops"]), ("kernel", ["os", "ml"])],
                                                 ["install", "kernel"])
    assert wanted[-1] == ("install", ["ml", "ops", "os"]) and controls == {"install"}
    repos = lambda: iter([(1, "ml", [["install", "pipeline"]]), (2, "ops", [["install"]])])
    found = occurrences.sample(repos, wanted, 10, 0, controls)
    assert {(o.term, o.domain, o.control) for o in found} == {
        ("install", "ml", True), ("install", "ops", True), ("pipeline", "ml", False)}
