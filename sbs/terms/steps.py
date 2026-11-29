from sbs.common.store import Store
from sbs.terms import extract
from sbs.terms import filter as term_filter

TERMS_STEPS = ("extract", "filter", "all")
ALL = ("extract", "filter")


def run_step(step: str, store: Store, settings: dict) -> None:
    if step == "extract":
        extract.run(store, settings)
    elif step == "filter":
        term_filter.run(store, settings)
