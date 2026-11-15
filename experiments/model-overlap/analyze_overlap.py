#!/usr/bin/env python3
"""How much do the two AI authors of this project overlap, and how much new ground does each add?

Applies diversity measures recommended by Su et al. (EMNLP 2026, EmbDivBench) to sentence
embeddings of text written by ChatGPT and by Claude during this project.

Embedding: TF-IDF (word 1-2 grams) reduced with truncated SVD (latent semantic analysis), fit on the
pooled corpus. This is a lexical-topical embedding, not a neural sentence encoder; run with
--embedder minilm to use sentence-transformers/all-MiniLM-L6-v2 (the paper's model) where it is
available.

Measures (cosine distance d = 1 - cos):
  Vendi (q=1)   exp(-sum lambda log lambda), lambda = eigenvalues of K/n, K = cosine similarity
  Graph Entropy sum_i H(d_i. / sum_k d_ik)               (Yu et al. 2022; paper eq. 28-30)
  MST Dispersion total edge length of the minimum spanning tree
  Mean Pairwise Distance (shown for contrast; the paper advises against it)
Two-sample comparisons:
  added ground  Vendi(A1 + B) - Vendi(A1 + A2): does the other model add more new territory than
                more of the same model would?
  separability  5-fold cross-validated AUC of a logistic classifier guessing the author
  MST mixing    share of minimum-spanning-tree edges joining sentences from different authors,
                divided by its value under random relabelling (1 = fully mixed, 0 = fully separate;
                the Friedman-Rafsky two-sample statistic)
"""
import argparse, json
from pathlib import Path

import numpy as np
from scipy.sparse.csgraph import minimum_spanning_tree
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
from sklearn.preprocessing import normalize

HERE = Path(__file__).resolve().parent


def embed(texts, kind, dims, seed):
    if kind == "minilm":
        from sentence_transformers import SentenceTransformer
        return normalize(SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2").encode(texts))
    if kind == "char":
        X = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=2).fit_transform(texts)
    else:
        X = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2, stop_words="english").fit_transform(texts)
    return normalize(TruncatedSVD(dims, random_state=seed).fit_transform(X))


def dist(E):
    return np.clip(1.0 - E @ E.T, 0.0, 2.0)


def vendi(E):
    lam = np.linalg.eigvalsh(E @ E.T / len(E))
    lam = lam[lam > 1e-12]
    return float(np.exp(-(lam * np.log(lam)).sum()))


def graph_entropy(D):
    D = D.copy(); np.fill_diagonal(D, 0.0)
    P = D / D.sum(1, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        H = -np.where(P > 0, P * np.log(P), 0.0).sum(1)
    return float(H.sum())


def mst_edges(D):
    D = D.copy(); D[D <= 0] = 1e-9; np.fill_diagonal(D, 0.0)
    T = minimum_spanning_tree(D).tocoo()
    return T.row, T.col, T.data


def mst_dispersion(D):
    return float(mst_edges(D)[2].sum())


def mean_pairwise(D):
    n = len(D)
    return float(D[np.triu_indices(n, 1)].mean())


def mst_mixing(D, labels, rng, perms=200):
    r, c, _ = mst_edges(D)
    obs = np.mean(labels[r] != labels[c])
    null = [np.mean((p := rng.permutation(labels))[r] != p[c]) for _ in range(perms)]
    return float(obs / np.mean(null)), float(np.mean(np.array(null) <= obs))


def summarize(xs):
    xs = np.asarray(xs)
    return {"mean": float(xs.mean()), "lo": float(np.percentile(xs, 2.5)), "hi": float(np.percentile(xs, 97.5))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--embedder", choices=["lsa", "char", "minilm"], default="lsa")
    ap.add_argument("--dims", type=int, default=100)
    ap.add_argument("--n", type=int, default=200, help="sentences per author per draw")
    ap.add_argument("--draws", type=int, default=200)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--a", default="chatgpt", help="corpus file for author A (corpus/<name>.txt)")
    ap.add_argument("--b", default="claude", help="corpus for author B; 'split' = a random half of A (null check)")
    ap.add_argument("--out", default=str(HERE / "results"))
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    gpt = (HERE / f"corpus/{a.a}.txt").read_text(encoding="utf-8").splitlines()
    if a.b == "split":
        perm = rng.permutation(len(gpt)); half = len(gpt) // 2
        gpt, cla = [gpt[i] for i in perm[:half]], [gpt[i] for i in perm[half:]]
    else:
        cla = (HERE / f"corpus/{a.b}.txt").read_text(encoding="utf-8").splitlines()
    E = embed(gpt + cla, a.embedder, a.dims, a.seed)
    EA, EB = E[: len(gpt)], E[len(gpt):]
    n = min(a.n, len(EA), len(EB)); h = n // 2
    union_same, union_same_b = [], []

    res = {k: {"chatgpt": [], "claude": []} for k in ("vendi", "graph_entropy", "mst_dispersion", "mean_pairwise")}
    added = {"claude_adds_to_chatgpt": [], "chatgpt_adds_to_claude": []}
    mix, auc = [], []
    for _ in range(a.draws):
        ia = rng.choice(len(EA), n, replace=False); ib = rng.choice(len(EB), n, replace=False)
        A, B = EA[ia], EB[ib]
        for name, X in (("chatgpt", A), ("claude", B)):
            D = dist(X)
            res["vendi"][name].append(vendi(X)); res["graph_entropy"][name].append(graph_entropy(D))
            res["mst_dispersion"][name].append(mst_dispersion(D)); res["mean_pairwise"][name].append(mean_pairwise(D))
        same = vendi(np.vstack([A[:h], A[h:]])); union_same.append(same)
        added["claude_adds_to_chatgpt"].append(vendi(np.vstack([A[:h], B[:h]])) - same)
        same_b = vendi(np.vstack([B[:h], B[h:]])); union_same_b.append(same_b)
        added["chatgpt_adds_to_claude"].append(vendi(np.vstack([B[:h], A[:h]])) - same_b)
        X = np.vstack([A, B]); y = np.r_[np.zeros(n), np.ones(n)]
        mix.append(mst_mixing(dist(X), y, rng, perms=50)[0])
    for _ in range(min(a.draws, 30)):
        ia = rng.choice(len(EA), n, replace=False); ib = rng.choice(len(EB), n, replace=False)
        X = np.vstack([EA[ia], EB[ib]]); y = np.r_[np.zeros(n), np.ones(n)]
        auc.append(cross_val_score(LogisticRegression(max_iter=2000, C=1.0), X, y, cv=5, scoring="roc_auc").mean())

    out = {"a": a.a, "b": a.b, "vendi_same_author_union": {"a": summarize(union_same), "b": summarize(union_same_b)}, "embedder": a.embedder, "dims": a.dims, "n_per_author": n, "draws": a.draws,
           "corpus_sentences": {"chatgpt": len(gpt), "claude": len(cla)},
           "within_author": {k: {s: summarize(v) for s, v in d.items()} for k, d in res.items()},
           "added_ground_vendi": {k: summarize(v) for k, v in added.items()},
           "mst_mixing_ratio": summarize(mix), "author_auc": summarize(auc)}
    Path(a.out).mkdir(parents=True, exist_ok=True)
    tag = f"{a.a}_vs_{a.b}_{a.embedder}{a.dims if a.embedder != 'minilm' else ''}"
    (Path(a.out) / f"overlap_{tag}.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
