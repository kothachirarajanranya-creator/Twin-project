#!/usr/bin/env python3
"""Run-level statistics: each experimental run counts as ONE observation.

Latency samples inside a run are not independent (consecutive messages are
correlated), so this script first reduces every run to a few numbers
(median, p95, p99, update rate, delivery ratio, CPU, memory, payload size)
and then compares the architectures using those run-level values only.

Outputs (in --dir, default results_v2):
  run_level_runs.csv     one row per run
  run_level_summary.csv  mean, SD and 95% CI over runs, per architecture
  run_level_tests.csv    Kruskal-Wallis across the four architectures, then
                         pairwise exact Mann-Whitney U (Holm-corrected),
                         Cliff's delta and a bootstrap 95% CI of the
                         difference in mean run values

Usage:  python3 run_level_stats.py --dir results_v2
Needs only numpy (no scipy).
"""
import argparse, csv, itertools, json, math, os
from collections import defaultdict
import numpy as np

LABELS = [("Baseline", "baseline"), ("20 ms delay", "delay20"),
          ("2% loss", "loss2"), ("5 clients", "clients5"),
          ("20 clients", "clients20")]
ORDER = ["custom", "rosbridge", "mqtt", "http"]
NAMES = {"custom": "Custom", "rosbridge": "rosbridge", "mqtt": "MQTT",
         "http": "HTTP polling"}
TESTED = [("median_ms", "Median latency (ms)"), ("p99_ms", "p99 latency (ms)"),
          ("updates_per_s", "Updates per second"), ("cpu_pct", "CPU (%)")]
PUBLISH_HZ = 10.0
rng = np.random.default_rng(1)

ap = argparse.ArgumentParser()
ap.add_argument("--dir", default="results_v2")
D = ap.parse_args().dir


# ------------------------------------------------------------ helpers
def pct(v, p):
    return float(np.percentile(v, p))  # linear interpolation


T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
       8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160,
       14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093,
       20: 2.086, 25: 2.060, 30: 2.042}


def t_crit(df):
    if df in T95:
        return T95[df]
    keys = sorted(T95)
    return T95[max(k for k in keys if k <= df)] if df < 30 else 1.96


def mean_ci(v):
    v = np.asarray(v, float)
    m = float(v.mean())
    if len(v) < 2:
        return m, 0.0, m, m
    sd = float(v.std(ddof=1))
    h = t_crit(len(v) - 1) * sd / math.sqrt(len(v))
    return m, sd, m - h, m + h


def cliffs_delta(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return float(((a[:, None] > b[None, :]).sum() - (a[:, None] < b[None, :]).sum())
                 / (len(a) * len(b)))


def mwu_exact_p(a, b):
    """Two-sided Mann-Whitney U p-value. Exact if there are no ties,
    otherwise a normal approximation with tie correction."""
    a, b = list(a), list(b)
    n, m = len(a), len(b)
    allv = a + b
    ranks = np.argsort(np.argsort(allv)).astype(float) + 1
    vals, counts = np.unique(allv, return_counts=True)
    if (counts > 1).any():   # average ranks for ties
        for v, c in zip(vals, counts):
            if c > 1:
                idx = [i for i, x in enumerate(allv) if x == v]
                ranks[idx] = ranks[idx].mean()
    u = ranks[:n].sum() - n * (n + 1) / 2
    if (counts == 1).all() and n <= 30 and m <= 30:
        # exact null distribution of U: c(n, m, u) = c(n-1, m, u-m) + c(n, m-1, u)
        from functools import lru_cache

        @lru_cache(maxsize=None)
        def c(i, j, k):
            if k < 0:
                return 0
            if i == 0 or j == 0:
                return 1 if k == 0 else 0
            return c(i - 1, j, k - j) + c(i, j - 1, k)
        total = math.comb(n + m, n)
        lo = int(round(min(u, n * m - u)))
        p = 2 * sum(c(n, m, k) for k in range(lo + 1)) / total
        return min(1.0, p)
    nt = n + m
    tie = sum(c ** 3 - c for c in counts)
    sd = math.sqrt(n * m / 12 * ((nt + 1) - tie / (nt * (nt - 1))))
    z = (abs(u - n * m / 2) - 0.5) / sd if sd else 0
    return math.erfc(z / math.sqrt(2))


def chi2_sf(x, k):
    """Upper tail of the chi-square distribution with k degrees of freedom."""
    if x <= 0:
        return 1.0
    a, z = k / 2.0, x / 2.0
    # regularised lower incomplete gamma by series
    term = s = 1.0 / a
    n = 1
    while abs(term) > 1e-14 * abs(s) and n < 1000:
        term *= z / (a + n)
        s += term
        n += 1
    lower = s * math.exp(-z + a * math.log(z) - math.lgamma(a))
    return max(0.0, 1.0 - lower)


def kruskal(groups):
    allv = np.concatenate([np.asarray(g, float) for g in groups])
    ranks = np.argsort(np.argsort(allv)).astype(float) + 1
    vals, counts = np.unique(allv, return_counts=True)
    for v, c in zip(vals, counts):
        if c > 1:
            ranks[allv == v] = ranks[allv == v].mean()
    N = len(allv)
    h, start = 0.0, 0
    for g in groups:
        r = ranks[start:start + len(g)]
        h += r.sum() ** 2 / len(g)
        start += len(g)
    h = 12 / (N * (N + 1)) * h - 3 * (N + 1)
    tie = 1 - sum(c ** 3 - c for c in counts) / (N ** 3 - N)
    h = h / tie if tie > 0 else h
    return h, chi2_sf(h, len(groups) - 1)


def holm(pvals):
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    adj, running = [0.0] * len(pvals), 0.0
    for rank, i in enumerate(order):
        running = max(running, (len(pvals) - rank) * pvals[i])
        adj[i] = min(1.0, running)
    return adj


def boot_mean_diff(a, b, n=5000):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (a[rng.integers(0, len(a), (n, len(a)))].mean(1)
         - b[rng.integers(0, len(b), (n, len(b)))].mean(1))
    return np.percentile(d, [2.5, 97.5])


def fmt_p(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


# ------------------------------------------------------------ load runs
runs = []   # one dict per run
for cname, label in LABELS:
    sp = f"{D}/{label}_samples.csv"
    if not os.path.exists(sp):
        continue
    meta = json.load(open(f"{D}/{label}_meta.json"))
    secs = meta["duration_s"] - meta["warmup_s"]
    clients = meta.get("clients", 1)
    lat = defaultdict(list)
    for r in csv.DictReader(open(sp)):
        lat[(r["arch"], r["rep"])].append(float(r["latency_ms"]))
    res = defaultdict(lambda: ([], []))
    rp = f"{D}/{label}_resources.csv"
    if os.path.exists(rp):
        for r in csv.DictReader(open(rp)):
            res[(r["arch"], r["rep"])][0].append(float(r["cpu_percent"]))
            res[(r["arch"], r["rep"])][1].append(float(r["rss_mb"]))
    payload = {}
    fp = f"{D}/{label}_failures.csv"
    if os.path.exists(fp):
        for r in csv.DictReader(open(fp)):
            payload[(r["arch"], r["rep"])] = float(r.get("mean_payload_bytes") or 0)
    for (arch, rep), v in sorted(lat.items()):
        cpu, mem = res[(arch, rep)]
        runs.append({
            "condition": cname, "label": label, "arch": arch, "rep": int(rep),
            "n": len(v), "median_ms": float(np.median(v)),
            "p95_ms": pct(v, 95), "p99_ms": pct(v, 99),
            "updates_per_s": len(v) / secs / clients,
            "delivery_pct": 100 * len(v) / (PUBLISH_HZ * secs * clients),
            "cpu_pct": float(np.mean(cpu)) if cpu else float("nan"),
            "mem_mb": float(np.mean(mem)) if mem else float("nan"),
            "payload_bytes": payload.get((arch, rep), float("nan")),
        })

if not runs:
    raise SystemExit(f"No *_samples.csv files found in {D}/")

keys = list(runs[0].keys())
with open(f"{D}/run_level_runs.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=keys)
    w.writeheader()
    for r in runs:
        w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})

by = defaultdict(lambda: defaultdict(list))
for r in runs:
    for k in ["median_ms", "p95_ms", "p99_ms", "updates_per_s", "delivery_pct",
              "cpu_pct", "mem_mb", "payload_bytes"]:
        by[(r["condition"], r["arch"])][k].append(r[k])

# ------------------------------------------------------------ summary
summ = []
print("\nRUN-LEVEL SUMMARY (mean of run values, 95% CI over runs)\n")
print("| Condition | Architecture | Runs | Median (ms) | p99 (ms) | Updates/s | Delivery (%) | CPU (%) | Memory (MB) | Payload (bytes) |")
print("|---|---|---|---|---|---|---|---|---|---|")
for cname, _ in LABELS:
    for arch in ORDER:
        g = by.get((cname, arch))
        if not g:
            continue
        row = {"condition": cname, "architecture": NAMES[arch], "runs": len(g["median_ms"])}
        cells = []
        for k in ["median_ms", "p99_ms", "updates_per_s", "delivery_pct", "cpu_pct", "mem_mb", "payload_bytes"]:
            vals = [x for x in g[k] if not math.isnan(x)]
            if not vals:
                cells.append("-")
                continue
            m, sd, lo, hi = mean_ci(vals)
            row.update({f"{k}_mean": round(m, 3), f"{k}_sd": round(sd, 3),
                        f"{k}_ci_low": round(lo, 3), f"{k}_ci_high": round(hi, 3)})
            cells.append(f"{m:.2f} [{lo:.2f}, {hi:.2f}]" if k not in ("payload_bytes", "mem_mb")
                         else f"{m:.1f}")
        summ.append(row)
        print(f"| {cname} | {NAMES[arch]} | {row['runs']} | " + " | ".join(cells) + " |")

fields = sorted({k for r in summ for k in r}, key=lambda k: (k not in ("condition", "architecture", "runs"), k))
with open(f"{D}/run_level_summary.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(summ)

# ------------------------------------------------------------ tests
tests = []
print("\nRUN-LEVEL TESTS (each run = one observation)\n")
print("| Condition | Metric | Kruskal-Wallis H | KW p | Pair (A vs B) | Mean diff A-B | 95% bootstrap CI | Cliff's delta | Mann-Whitney p (Holm) |")
print("|---|---|---|---|---|---|---|---|---|")
for cname, _ in LABELS:
    for metric, mname in TESTED:
        groups = {a: [x for x in by[(cname, a)][metric] if not math.isnan(x)]
                  for a in ORDER if by.get((cname, a))}
        groups = {a: v for a, v in groups.items() if len(v) >= 2}
        if len(groups) < 2:
            continue
        h, kp = kruskal(list(groups.values()))
        pairs = list(itertools.combinations([a for a in ORDER if a in groups], 2))
        raw = [mwu_exact_p(groups[A], groups[B]) for A, B in pairs]
        adj = holm(raw)
        for (A, B), p_raw, p_adj in zip(pairs, raw, adj):
            a, b = groups[A], groups[B]
            lo, hi = boot_mean_diff(a, b)
            row = [cname, mname, f"{h:.2f}", fmt_p(kp), f"{NAMES[A]} vs {NAMES[B]}",
                   f"{np.mean(a) - np.mean(b):+.2f}", f"[{lo:+.2f}, {hi:+.2f}]",
                   f"{cliffs_delta(a, b):+.2f}", fmt_p(p_adj)]
            tests.append(row + [fmt_p(p_raw), len(a), len(b)])
            print("| " + " | ".join(row) + " |")

head = ["Condition", "Metric", "Kruskal-Wallis H", "KW p", "Pair (A vs B)",
        "Mean diff A-B", "95% bootstrap CI", "Cliff's delta",
        "Mann-Whitney p (Holm)", "Mann-Whitney p (raw)", "runs A", "runs B"]
with open(f"{D}/run_level_tests.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(head)
    w.writerows(tests)
print(f"\nSaved {D}/run_level_runs.csv, run_level_summary.csv and run_level_tests.csv")
