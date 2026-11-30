import pytest

from sbs.common import settings


def test_loads_example_config(example_config):
    s = settings.load(example_config)
    assert set(s) == set(settings.FILES) | {"config_dir"}
    assert set(s["domains"]) == set(s["topic_map"]) == set(s["awesome_lists"])
    assert all(e["seed_topics"] for e in s["domains"].values())
    for key in ("topics", "clean", "dedup", "labels", "split"):
        assert key in s["experiment"]["corpus"]
    assert set(s["experiment"]["terms"]) == {"extract", "filter"}
    assert s["control_terms"]["terms"]


def test_missing_config_points_to_example(example_config):
    (example_config / "domains.toml").unlink()
    with pytest.raises(settings.MissingConfigError, match="domains.toml.example"):
        settings.load(example_config)


def test_incomplete_experiment_names_missing_sections(example_config):
    path = example_config / "experiment.toml"
    text = path.read_text(encoding="utf-8")
    start, end = text.index("[terms.extract]"), text.index("[paths]")
    path.write_text(text[:start] + text[end:].replace("seed = 20261126\n", "", 1), encoding="utf-8")
    with pytest.raises(settings.IncompleteConfigError) as e:
        settings.load(example_config)
    assert "terms" in str(e.value) and "experiment.toml.example" in str(e.value)


def test_missing_keys_reports_nested_paths():
    expected = {"a": {"b": 1, "c": {"d": 2}}, "e": 3}
    assert settings.missing_keys(expected, {"a": {"c": {}}}) == ["a.b", "a.c.d", "e"]
