"""H1 first real-data test: prevalence of BES 'most important issue' categories
from LLM codes, with and without a random gold-coded sample.

Plan (written before running): docs/results/H1_bes_plan.md
Data: analysis/fetch_bes_mii.sh (Mellon et al. 2024 replication package, CC0).

Estimators (same definitions as sim/prevalence.py, written with counts so that
50 categories x 81,549 answers x thousands of reps runs in seconds):
  naive      machine-code share on all answers
  gold_only  gold-code share in the random gold sample
  ppi        machine share on the non-gold answers + mean(gold - machine) on gold sample
  ppi++      PPI with per-category power tuning lambda (Angelopoulos, Duchi & Zrnic)

Usage: python analysis/bes_mii_prevalence.py [--reps 1000] [--seed 1]
"""
import argparse, os
import numpy as np
import pyreadr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC = os.path.join(ROOT, "data", "raw", "_data", "proc")
Z = 1.959963984540054
PRIMARY = ["gpt_4_label", "claude_2_label"]
SECONDARY = ["gpt_3.5_turbo_label", "claude_1.3_label", "chat_bison_001_label"]


def load():
    L = pyreadr.read_r(os.path.join(PROC, "overall_large_coded.rda"))["overall.large"]
    S = pyreadr.read_r(os.path.join(PROC, "overall_sample_coded.rda"))["overall.sample"]
    return L, S


def encode(L, cols):
    cats = sorted(set(L["label"]).union(*[set(L[c]) for c in cols]))
    idx = {c: i for i, c in enumerate(cats)}
    y = L["label"].map(idx).to_numpy()
    yh = {c: L[c].map(idx).to_numpy() for c in cols}
    return cats, y, yh


def run_reps(y, yhat, K, n, reps, rng):
    """Return dict estimator -> (reps x K estimates), and se arrays for CI estimators."""
    N_all = len(y)
    full_h = np.bincount(yhat, minlength=K)
    out = {k: np.empty((reps, K)) for k in ("naive", "gold_only", "ppi", "ppi++")}
    se = {k: np.empty((reps, K)) for k in ("gold_only", "ppi", "ppi++")}
    for r in range(reps):
        g = rng.choice(N_all, size=n, replace=False)
        yg, hg = y[g], yhat[g]
        cy = np.bincount(yg, minlength=K) / n                      # gold share in sample
        ch = np.bincount(hg, minlength=K) / n                      # machine share in sample
        cyh = np.bincount(yg[yg == hg], minlength=K) / n           # P(y=k, yhat=k) in sample
        N = N_all - n
        hu = (full_h - np.bincount(hg, minlength=K)) / N           # machine share off-sample
        out["naive"][r] = full_h / N_all
        out["gold_only"][r] = cy
        se["gold_only"][r] = np.sqrt(cy * (1 - cy) / (n - 1))
        # PPI
        rect_mean = cy - ch
        rect_var = (cy + ch - 2 * cyh) - rect_mean ** 2
        out["ppi"][r] = hu + rect_mean
        se["ppi"][r] = np.sqrt(hu * (1 - hu) / (N - 1) + rect_var * n / (n - 1) / n)
        # PPI++ (power-tuned)
        cov = (cyh - cy * ch) * n / (n - 1)
        h_all = full_h / N_all
        var_h = h_all * (1 - h_all)
        lam = np.clip(np.where(var_h > 0, cov / ((1 + n / N) * np.maximum(var_h, 1e-12)), 0), 0, 1)
        out["ppi++"][r] = cy + lam * (hu - ch)
        # var of (Y - lam H) on gold sample
        v_res = (cy * (1 - cy) + lam ** 2 * ch * (1 - ch) - 2 * lam * (cyh - cy * ch)) * n / (n - 1)
        se["ppi++"][r] = np.sqrt(lam ** 2 * hu * (1 - hu) / (N - 1) + np.maximum(v_res, 0) / n)
    return out, se


def summarise(out, se, p, bands):
    rows = {}
    for k, E in out.items():
        b = E.mean(0) - p
        rmse = np.sqrt(((E - p) ** 2).mean(0))
        cov = (np.abs(E - p) <= Z * se[k]).mean(0) if k in se else None
        rows[k] = dict(bias=b, rmse=rmse, cover=cov)
    lines = [f"{'estimator':<10} " + " ".join(f"{'RMSE ' + nm:>16} {'cover ' + nm:>15}" for nm in bands)]
    for k, d in rows.items():
        parts = []
        for nm, m in bands.items():
            parts.append(f"{d['rmse'][m].mean():16.5f}")
            parts.append(f"{d['cover'][m].mean():15.3f}" if d["cover"] is not None else f"{'-':>15}")
        lines.append(f"{k:<10} " + " ".join(parts))
    return rows, "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    L, S = load()
    cats, y, yh = encode(L, PRIMARY + SECONDARY)
    K = len(cats)
    p = np.bincount(y, minlength=K) / len(y)
    bands = {"p>=1%": p >= 0.01, "0.1-1%": (p >= 0.001) & (p < 0.01)}
    print(f"N = {len(y)} answers, {K} category labels; {bands['p>=1%'].sum()} categories with p>=1%, "
          f"{bands['0.1-1%'].sum()} with 0.1-1%\n")

    # ---- Naive bias, exact (no sampling) --------------------------------
    print("== Naive classify-and-count vs human code, full sample ==")
    print(f"{'coder':<22} {'agreement':>9} {'max |bias|':>10} {'sum |bias|/2':>12}  largest relative biases (p>=1%)")
    for c in PRIMARY + SECONDARY:
        q = np.bincount(yh[c], minlength=K) / len(y)
        b = q - p
        acc = (yh[c] == y).mean()
        rel = np.where(bands["p>=1%"], b / np.maximum(p, 1e-12), 0)
        top = np.argsort(-np.abs(rel))[:3]
        tops = ", ".join(f"{cats[i]} {100*p[i]:.1f}%->{100*q[i]:.1f}%" for i in top)
        print(f"{c:<22} {acc:9.3f} {np.abs(b).max():10.4f} {np.abs(b).sum()/2:12.4f}  {tops}")

    # ---- Primary: GPT-4, n = 500 ---------------------------------------
    for c in PRIMARY + SECONDARY:
        for n in ([250, 500, 1000, 2000] if c in PRIMARY else [500]):
            out, se = run_reps(y, yh[c], K, n, a.reps, rng)
            rows, txt = summarise(out, se, p, bands)
            tag = " (PRIMARY)" if (c == "gpt_4_label" and n == 500) else ""
            print(f"\n== {c}, n = {n} gold, {a.reps} reps{tag} ==")
            print(txt)
            if c == "gpt_4_label" and n == 500:
                print("\nPer-category detail, categories with p >= 1% (GPT-4, n = 500):")
                print(f"{'category':<20} {'p':>6} {'naive':>7} {'RMSE gold':>9} {'RMSE ppi':>9} {'RMSE ppi++':>10} {'cov ppi':>7} {'cov ppi++':>9}")
                for i in np.argsort(-p):
                    if p[i] < 0.01:
                        break
                    print(f"{cats[i]:<20} {p[i]:6.3f} {out['naive'][0][i]:7.3f} {rows['gold_only']['rmse'][i]:9.4f} "
                          f"{rows['ppi']['rmse'][i]:9.4f} {rows['ppi++']['rmse'][i]:10.4f} "
                          f"{rows['ppi']['cover'][i]:7.3f} {rows['ppi++']['cover'][i]:9.3f}")

    # ---- Secondary: wave contrast W23 - W21 ------------------------------
    print("\n== Wave contrast W23 - W21, GPT-4, top 10 categories (n = 500 gold per wave, 1000 reps) ==")
    w = L["wave"].to_numpy()
    print(f"{'category':<20} {'true':>7} {'naive':>7} {'PPI mean':>8} {'PPI RMSE':>8} {'PPI cover':>9}")
    res = {}
    for wv in (21.0, 23.0):
        m = w == wv
        o, s = run_reps(y[m], yh["gpt_4_label"][m], K, 500, a.reps, rng)
        res[wv] = (np.bincount(y[m], minlength=K) / m.sum(), o, s)
    true = res[23.0][0] - res[21.0][0]
    naive = res[23.0][1]["naive"][0] - res[21.0][1]["naive"][0]
    ppi = res[23.0][1]["ppi"] - res[21.0][1]["ppi"]
    ppise = np.sqrt(res[23.0][2]["ppi"] ** 2 + res[21.0][2]["ppi"] ** 2)
    for i in np.argsort(-p)[:10]:
        cover = (np.abs(ppi[:, i] - true[i]) <= Z * ppise[:, i]).mean()
        print(f"{cats[i]:<20} {true[i]:7.4f} {naive[i]:7.4f} {ppi[:, i].mean():8.4f} "
              f"{np.sqrt(((ppi[:, i] - true[i]) ** 2).mean()):8.4f} {cover:9.3f}")

    # ---- Secondary: gold noise on the 1,000 double-coded answers --------
    print("\n== Gold noise: 1,000 double-coded answers ==")
    S = S.dropna(subset=["newhandcoder_label"])
    cs = sorted(set(S.label) | set(S.newhandcoder_label) | set(S.gpt_4_label))
    ix = {c: i for i, c in enumerate(cs)}
    o = np.bincount(S.label.map(ix), minlength=len(cs)) / len(S)
    h2 = np.bincount(S.newhandcoder_label.map(ix), minlength=len(cs)) / len(S)
    g4 = np.bincount(S.gpt_4_label.map(ix), minlength=len(cs)) / len(S)
    print(f"answers {len(S)}; agreement human2-vs-original {(S.label == S.newhandcoder_label).mean():.3f}, "
          f"GPT-4-vs-original {(S.label == S.gpt_4_label).mean():.3f}")
    print(f"total variation distance from original code: human2 {np.abs(h2 - o).sum()/2:.4f}, GPT-4 {np.abs(g4 - o).sum()/2:.4f}")
    print(f"{'category':<20} {'original':>8} {'human2':>7} {'GPT-4':>7}")
    for i in np.argsort(-o)[:10]:
        print(f"{cs[i]:<20} {o[i]:8.3f} {h2[i]:7.3f} {g4[i]:7.3f}")


if __name__ == "__main__":
    main()
