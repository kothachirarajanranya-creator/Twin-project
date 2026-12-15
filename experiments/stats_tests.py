#!/usr/bin/env python3
"""Pairwise statistics between architectures for each test condition.

For every pair (A, B) in every condition it reports:
  * the difference in median latency (A - B) with a 95% bootstrap interval
  * Cliff's delta (effect size: -1 = A always faster, 0 = no difference)
  * a Mann-Whitney U p-value (normal approximation)
  * whether A and B are separated in ALL repeated runs (per-run medians)
"""
import argparse, csv, itertools, math, os
from collections import defaultdict
import numpy as np

CONDITIONS = [("Baseline", "baseline"), ("20 ms delay", "delay20"),
              ("2% loss", "loss2")]
NAMES = {"custom": "Custom", "rosbridge": "rosbridge",
         "mqtt": "MQTT", "http": "HTTP"}
ORDER = ["custom", "rosbridge", "mqtt", "http"]
rng = np.random.default_rng(1)
_ap = argparse.ArgumentParser()
_ap.add_argument("--dir", default="results")
DIR = _ap.parse_args().dir

def load(label):
    path = f"{DIR}/{label}_samples.csv"
    pooled, runs = defaultdict(list), defaultdict(lambda: defaultdict(list))
    if not os.path.exists(path):
        return pooled, runs
    for r in csv.DictReader(open(path)):
        v = float(r["latency_ms"])
        pooled[r["arch"]].append(v)
        runs[r["arch"]][r["rep"]].append(v)
    return pooled, runs

def boot_median_diff(a, b, n=2000):
    a, b = np.asarray(a), np.asarray(b)
    ia = rng.integers(0, len(a), (n, len(a)))
    ib = rng.integers(0, len(b), (n, len(b)))
    d = np.median(a[ia], axis=1) - np.median(b[ib], axis=1)
    return np.percentile(d, [2.5, 97.5])

def cliffs_delta(a, b):
    a, b = np.asarray(a), np.asarray(b)
    gt = lt = 0
    for chunk in np.array_split(a, max(1, len(a) // 200)):
        gt += (chunk[:, None] > b[None, :]).sum()
        lt += (chunk[:, None] < b[None, :]).sum()
    return (gt - lt) / (len(a) * len(b))

def mwu_p(delta, n, m):
    u = n * m * (1 + delta) / 2
    z = (u - n * m / 2) / math.sqrt(n * m * (n + m + 1) / 12)
    return math.erfc(abs(z) / math.sqrt(2))

def fmt_p(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"

rows = []
for cname, label in CONDITIONS:
    pooled, runs = load(label)
    if label == "loss2":                      # use the HTTP re-run for loss
        p2, r2 = load("loss2_http")
        if p2.get("http"):
            pooled["http"], runs["http"] = p2["http"], r2["http"]
    for A, B in itertools.combinations(ORDER, 2):
        if not pooled.get(A) or not pooled.get(B):
            continue
        a, b = pooled[A], pooled[B]
        diff = np.median(a) - np.median(b)
        lo, hi = boot_median_diff(a, b)
        d = cliffs_delta(a, b)
        p = mwu_p(d, len(a), len(b))
        ma = [np.median(v) for v in runs[A].values()]
        mb = [np.median(v) for v in runs[B].values()]
        sep = "yes" if (max(ma) < min(mb) or max(mb) < min(ma)) else "no"
        rows.append([cname, f"{NAMES[A]} vs {NAMES[B]}", f"{diff:+.2f}",
                     f"[{lo:+.2f}, {hi:+.2f}]", f"{d:+.2f}", fmt_p(p), sep])

head = ["Condition", "Pair (A vs B)", "Median diff A-B (ms)",
        "95% bootstrap interval", "Cliff's delta", "Mann-Whitney p",
        "Separated in all runs"]
print("| " + " | ".join(head) + " |")
print("|" + "---|" * len(head))
for r in rows:
    print("| " + " | ".join(r) + " |")
with open(f"{DIR}/stats_summary.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(head); w.writerows(rows)
print(f"\nSaved {DIR}/stats_summary.csv")
