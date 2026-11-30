import argparse
import logging
import sys

from sbs.common import settings as settings_mod
from sbs.common.store import Store
from sbs.corpus import split
from sbs.corpus import steps as corpus_steps
from sbs.terms import steps as terms_steps
from sbs.vectors import steps as vectors_steps


def run_corpus(step: str, store: Store, settings: dict) -> None:
    for s in corpus_steps.ALL if step == "all" else (step,):
        try:
            corpus_steps.run_step(s, store, settings)
        except split.FrozenError as e:
            logging.getLogger("sbs").info("split skipped: %s", e)


def run_terms(step: str, store: Store, settings: dict) -> None:
    for s in terms_steps.ALL if step == "all" else (step,):
        terms_steps.run_step(s, store, settings)


def run_vectors(step: str, store: Store, settings: dict) -> None:
    for s in vectors_steps.ALL if step == "all" else (step,):
        try:
            vectors_steps.run_step(s, store, settings)
        except ImportError as e:
            sys.exit(f"vectors {s} needs {e.name}; install requirements.txt")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m sbs")
    parser.add_argument("--db", default="crawler.db")
    parser.add_argument("--config", default="config")
    sub = parser.add_subparsers(dest="stage", required=True)
    corpus = sub.add_parser("corpus", help="data preparation")
    corpus.add_argument("step", choices=corpus_steps.CORPUS_STEPS)
    terms = sub.add_parser("terms", help="term extraction and polysemy candidates")
    terms.add_argument("step", choices=terms_steps.TERMS_STEPS)
    vectors = sub.add_parser("vectors", help="word vectors, sense probe and clustering")
    vectors.add_argument("step", choices=vectors_steps.VECTORS_STEPS)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    try:
        settings = settings_mod.load(args.config)
    except (settings_mod.MissingConfigError, settings_mod.IncompleteConfigError) as e:
        sys.exit(str(e))
    store = Store(args.db)
    try:
        {"corpus": run_corpus, "terms": run_terms, "vectors": run_vectors}[args.stage](args.step, store, settings)
    finally:
        store.close()


if __name__ == "__main__":
    main()
