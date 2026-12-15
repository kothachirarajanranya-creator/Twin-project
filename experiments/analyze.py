#!/usr/bin/env python3
"""Summarise results/<label>_*.csv into a table and charts."""
import argparse, csv, statistics
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ORDER = ["custom", "rosbridge", "mqtt", "http"]
NAMES = {"custom": "Custom (WebSocket)", "rosbridge": "rosbridge",
         "mqtt": "MQTT", "http": "HTTP polling"}

def pct(sorted_vals, p):
    k = (len(sorted_vals) - 1) * p / 100
    f = int(k); c = min(f + 1, len(sorted_vals) - 1)
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)

ap = argparse.ArgumentParser()
ap.add_argument("--label", default="baseline")
ap.add_argument("--dir", default="results")
a = ap.parse_args()

lat, per_run = defaultdict(list), defaultdict(lambda: defaultdict(list))
with open(f"{a.dir}/{a.label}_samples.csv") as f:
    for r in csv.DictReader(f):
        v = float(r["latency_ms"])
        lat[r["arch"]].append(v)
        per_run[r["arch"]][r["rep"]].append(v)

cpu, mem = defaultdict(list), defaultdict(list)
try:
    with open(f"{a.dir}/{a.label}_resources.csv") as f:
        for r in csv.DictReader(f):
            cpu[r["arch"]].append(float(r["cpu_percent"]))
            mem[r["arch"]].append(float(r["rss_mb"]))
except FileNotFoundError:
    pass

archs = [x for x in ORDER if x in lat]
if not archs:
    raise SystemExit("No samples found. Did run_experiments.py print any errors?")
import json
try:
    meta = json.load(open(f"{a.dir}/{a.label}_meta.json"))
    secs = meta["repeats"] * (meta["duration_s"] - meta["warmup_s"]) * meta.get("clients", 1)
except Exception:
    secs = None
rows = []
for x in archs:
    s = sorted(lat[x])
    meds = [statistics.median(v) for v in per_run[x].values()]
    rows.append({
        "Architecture": NAMES[x], "n": len(s),
        "updates_per_s": round(len(s) / secs, 1) if secs else "",
        "mean_ms": round(statistics.mean(s), 2),
        "median_ms": round(statistics.median(s), 2),
        "p95_ms": round(pct(s, 95), 2), "p99_ms": round(pct(s, 99), 2),
        "min_ms": round(s[0], 2), "max_ms": round(s[-1], 2),
        "std_ms": round(statistics.pstdev(s), 2),
        "median_range_across_runs": f"{min(meds):.2f}-{max(meds):.2f}",
        "cpu_mean_%": round(statistics.mean(cpu[x]), 1) if cpu[x] else "",
        "mem_mean_MB": round(statistics.mean(mem[x]), 1) if mem[x] else "",
    })

out_csv = f"{a.dir}/{a.label}_summary.csv"
with open(out_csv, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)

print("\n| " + " | ".join(rows[0].keys()) + " |")
print("|" + "---|" * len(rows[0]))
for r in rows:
    print("| " + " | ".join(str(v) for v in r.values()) + " |")
print("\nSaved", out_csv)

# chart 1: latency distribution (log scale because HTTP is far slower)
fig, ax = plt.subplots(figsize=(7, 4.5))
ax.boxplot([lat[x] for x in archs], showfliers=False, whis=(5, 95))
ax.set_xticks(range(1, len(archs) + 1),
              [NAMES[x] for x in archs], rotation=15)
ax.set_yscale("log")
ax.set_ylabel("Latency (ms, log scale)")
ax.set_title(f"Latency by architecture ({a.label}); box = IQR, whiskers = 5th-95th pct")
ax.grid(axis="y", alpha=0.3)
fig.tight_layout(); fig.savefig(f"{a.dir}/{a.label}_latency_box.png", dpi=160)

# chart 2: CPU and memory
if cpu:
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 4))
    a1.bar([NAMES[x] for x in archs],
           [statistics.mean(cpu[x]) if cpu[x] else 0 for x in archs])
    a1.set_ylabel("Server CPU (% of one core)"); a1.tick_params(axis="x", rotation=20)
    a2.bar([NAMES[x] for x in archs],
           [statistics.mean(mem[x]) if mem[x] else 0 for x in archs])
    a2.set_ylabel("Server memory (MB)"); a2.tick_params(axis="x", rotation=20)
    fig.suptitle(f"Resource use ({a.label})")
    fig.tight_layout(); fig.savefig(f"{a.dir}/{a.label}_resources.png", dpi=160)
print(f"Charts saved in {a.dir}/")
