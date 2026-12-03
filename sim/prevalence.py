"""Coding error -> prevalence error: exact identities and a Monte Carlo check.

Setting (memo section 7). True category Y in {0..K-1}, automated code Yhat.
M[j, k] = P(Yhat = j | Y = k)  (columns sum to 1).
p = true prevalence vector, q = M p = expected coded prevalence.

Exact facts checked here:
  1. Naive classify-and-count is biased by (M - I) p, whatever the accuracy.
  2. Accuracy = sum_k M[k, k] p[k] can be high while a rare category's
     relative bias is large.
  3. If M differs by subgroup, the naive subgroup contrast is biased by
     (M1 - I) p1 - (M0 - I) p0: a spurious difference appears when p1 = p0.
  4. Prediction-powered inference (PPI; Angelopoulos et al. 2023) with a
     random gold-coded validation sample is unbiased for p, and its CI covers.
     PPI++ (power-tuned) is never worse than the gold sample alone asymptotically.
  5. Misclassification-matrix inversion (multiclass Rogan-Gladen / adjusted
     classify-and-count, Forman 2008) is consistent if M transports from the
     validation sample to the full sample.

Usage: python sim/prevalence.py [--reps 2000] [--seed 1]
Only numpy is required.
"""
import argparse
import numpy as np

Z = 1.959963984540054  # 97.5% normal quantile


def confusion(K, recall, leak_to):
    """Column-stochastic M: category k is coded correctly with prob recall[k];
    its errors go to category leak_to[k]."""
    M = np.zeros((K, K))
    for k in range(K):
        M[k, k] = recall[k]
        M[leak_to[k], k] += 1 - recall[k]
    return M


def draw(rng, n, p, M):
    y = rng.choice(len(p), size=n, p=p)
    u = rng.random(n)
    cum = np.cumsum(M[:, y], axis=0)            # K x n
    yhat = (u[None, :] > cum).sum(axis=0)
    return y, yhat


def onehot(v, K):
    out = np.zeros((len(v), K)); out[np.arange(len(v)), v] = 1; return out


def estimators(y_val, yhat_val, yhat_unl, K):
    Hv, Yv, Hu = onehot(yhat_val, K), onehot(y_val, K), onehot(yhat_unl, K)
    n, N = len(y_val), len(yhat_unl)
    est = {}
    # naive classify-and-count on the unlabeled set
    est["naive"] = (Hu.mean(0), None)
    # gold sample only
    se = Yv.std(0, ddof=1) / np.sqrt(n)
    est["gold_only"] = (Yv.mean(0), se)
    # PPI: mean prediction on unlabeled + mean rectifier on labeled
    rect = Yv - Hv
    se = np.sqrt(Hu.var(0, ddof=1) / N + rect.var(0, ddof=1) / n)
    est["ppi"] = (Hu.mean(0) + rect.mean(0), se)
    # PPI++ (Angelopoulos, Duchi & Zrnic 2023): per-category power tuning
    # lam = Cov(Y, Yhat) / ((1 + n/N) Var(Yhat)); lam = 0 is gold-only, 1 is PPI.
    Hall = np.vstack([Hv, Hu])
    cov = ((Yv - Yv.mean(0)) * (Hv - Hv.mean(0))).sum(0) / (n - 1)
    var = Hall.var(0, ddof=1)
    lam = np.clip(np.where(var > 0, cov / ((1 + n / N) * np.maximum(var, 1e-12)), 0), 0, 1)
    m = Yv.mean(0) + lam * (Hu.mean(0) - Hv.mean(0))
    se = np.sqrt((lam ** 2) * Hu.var(0, ddof=1) / N + (Yv - lam * Hv).var(0, ddof=1) / n)
    est["ppi++"] = (m, se)
    # matrix inversion with M estimated on the validation sample
    counts = Hv.T @ Yv                           # [j, k] = #(yhat=j, y=k)
    colsum = counts.sum(0)
    Mhat = np.where(colsum > 0, counts / np.maximum(colsum, 1), np.eye(K))
    try:
        pinv = np.linalg.solve(Mhat, Hu.mean(0))
        pinv = np.clip(pinv, 0, None); pinv = pinv / pinv.sum()
        if not np.all(np.isfinite(pinv)):
            raise np.linalg.LinAlgError
    except np.linalg.LinAlgError:
        pinv = np.full(K, np.nan)
    est["matrix_inv"] = (pinv, None)
    return est


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)

    # ---- 1-2. Exact: high accuracy, large rare-category bias -------------
    K = 5
    p = np.array([0.50, 0.25, 0.15, 0.08, 0.02])
    M = confusion(K, recall=[0.97, 0.93, 0.90, 0.85, 0.55], leak_to=[4, 2, 1, 2, 3])
    q = M @ p
    acc = float(np.diag(M) @ p)
    print("== Exact identities ==")
    print(f"overall accuracy           {acc:.3f}")
    print("true prevalence p          ", np.round(p, 4))
    print("expected coded q = M p     ", np.round(q, 4))
    print("bias (M - I) p             ", np.round(q - p, 4))
    print("relative bias              ", np.round((q - p) / p, 3))

    # ---- 3. Exact: differential error creates a spurious subgroup gap ------
    M0 = M
    M1 = confusion(K, recall=[0.97, 0.80, 0.90, 0.85, 0.55], leak_to=[4, 2, 1, 2, 3])
    gap = (M1 - np.eye(K)) @ p - (M0 - np.eye(K)) @ p
    print("\nsubgroups share p; group 1 has lower recall for category 1")
    print("true subgroup gap          ", np.zeros(K))
    print("naive expected gap         ", np.round(gap, 4))

    # ---- 4-5. Monte Carlo: N coded by machine, n gold-coded at random ------
    N, n = 10_000, 300
    names = ["naive", "gold_only", "ppi", "ppi++", "matrix_inv"]
    est = {k: [] for k in names}; cover = {k: [] for k in ("gold_only", "ppi", "ppi++")}; widths = {k: [] for k in cover}
    for _ in range(a.reps):
        y_all, yhat_all = draw(rng, N + n, p, M)
        val = slice(0, n); unl = slice(n, None)
        e = estimators(y_all[val], yhat_all[val], yhat_all[unl], K)
        for k in names:
            est[k].append(e[k][0])
        for k in cover:
            m, se = e[k]
            cover[k].append(np.abs(m - p) <= Z * se); widths[k].append(2 * Z * se)
    print(f"\n== Monte Carlo: N={N} machine-coded, n={n} gold-coded, {a.reps} reps ==")
    print(f"{'estimator':<11} {'max|bias|':>9} {'rare-cat bias':>13} {'rare-cat RMSE':>13} {'mean RMSE':>10}")
    for k in names:
        E = np.array(est[k]); ok = np.isfinite(E).all(1); E = E[ok]
        b = E.mean(0) - p; rmse = np.sqrt(((E - p) ** 2).mean(0))
        note = "" if ok.all() else f"  ({(~ok).sum()} reps singular, dropped)"
        print(f"{k:<11} {np.abs(b).max():9.4f} {b[-1]:13.4f} {rmse[-1]:13.4f} {rmse.mean():10.4f}{note}")
    for k in cover:
        c = np.array(cover[k]).mean(0); w = np.array(widths[k]).mean(0)
        print(f"95% CI {k:<9} coverage by category {np.round(c, 3)}  mean width {np.round(w, 4)}")


if __name__ == "__main__":
    main()
