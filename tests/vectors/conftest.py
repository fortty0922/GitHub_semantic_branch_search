import json

import numpy as np

from sbs.corpus import split, tokens
from tests.corpus.conftest import add_repo, db_path, store  # noqa: F401

ML = ["train", "model", "gradient", "epoch", "loss"]
OPS = ["deploy", "build", "runner", "release", "jobs"]
VECTORS = {"occurrences": {"max_terms": 10, "max_per_domain": 100, "seed": 0},
           "word2vec": {"vector_size": 8, "window": 2, "min_count": 1, "negative": 2, "epochs": 2,
                        "workers": 1, "seed": 0},
           "contextual": {"batch_size": 4},
           "embeddings": {"max_chars": 100},
           "probe": {"window": 2, "cv_folds": 2, "C": 1.0, "max_iter": 200, "seed": 0},
           "clustering": {"k_min": 2, "k_max": 4, "n_init": 2, "silhouette_sample": 100, "seed": 0,
                          "term_k_min": 2, "term_k_max": 3}}


def corpus(n=6):
    """(repo_id, domain, sentences): `pipeline` in ML and DevOps contexts, plus one test repo (99)."""
    out = []
    for i in range(n):
        out.append((i, "ml", [[ML[i % 5], "pipeline", ML[(i + 1) % 5]], ["machine", "learning", "pipeline"]]))
        out.append((100 + i, "ops", [[OPS[i % 5], "pipeline", OPS[(i + 1) % 5]]]))
    out[0][2].append(["please", "install", "it"])
    out[1][2].append(["install", "it", "now"])
    out.append((99, "ml", [["secret", "pipeline", "test"]]))
    return out


def text(sentences):
    return " ".join(" ".join(s) for s in sentences)


def build(store, tmp_path, n=6):
    docs = corpus(n)
    for repo_id, domain, sents in docs:
        add_repo(store, repo_id, readme=text(sents), topics=[domain], description=f"{domain} repo")
    store.replace_all("tokens", ("repo_id", "text", "n_tokens"),
                      [(r, tokens.serialize(s), sum(map(len, s))) for r, _, s in docs])
    store.replace_all("docs_clean", ("repo_id", "text"), [(r, text(s)) for r, _, s in docs])
    store.replace_all("labels", ("repo_id", "domain", "label_source", "confidence"),
                      [(r, d, "topic", None) for r, d, _ in docs])
    store.replace_all("dedup", ("repo_id", "status", "kept_id"), [(r, "kept", None) for r, _, _ in docs])
    store.replace_all("terms", ("term", "n", "count", "pmi", "left_entropy", "right_entropy"),
                      [("pipeline", 1, 13, None, 1.0, 1.0), ("machine learning", 2, 6, 3.0, 1.0, 1.0)])
    store.replace_all("term_candidates", ("term", "domain_counts", "domain_repos", "support", "within_jaccard",
                                          "between_jaccard", "divergence", "tfidf", "rank"),
                      [("pipeline", json.dumps({"ml": 12, "ops": 6}), json.dumps({"ml": 6, "ops": 6}),
                        12, 1.0, 0.0, 1.0, 1.0, 1)])
    path = tmp_path / "test_set.json"
    split.freeze(path, [99], seed=0)
    return {"experiment": {"paths": {"test_set": str(path), "vectors_dir": str(tmp_path / "vectors")},
                           "vectors": VECTORS},
            "control_terms": {"terms": ["install"]}}


def domain_encoder(batch):
    """Fake contextual encoder: each word's hidden state says whether the sentence has an ML word,
    so occurrences separate by domain. Positions 0 and -1 stand for special tokens."""
    out = []
    for words in batch:
        flag = 1.0 if any(w in ML or w == "machine" for w in words) else -1.0
        hidden = np.array([[0.0, 0.0]] + [[flag, float(i)] for i in range(len(words))] + [[0.0, 0.0]])
        out.append((hidden, [None] + list(range(len(words))) + [None]))
    return out


def text_embedder(texts):
    base = np.array([[1.0, 0.0] if t.startswith("ml") else [0.0, 1.0] for t in texts])
    return base + np.random.default_rng(0).normal(0, 0.01, base.shape)
