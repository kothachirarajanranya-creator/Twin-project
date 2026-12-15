#!/usr/bin/env python3
"""Compare baseline, delay and loss runs in one table and one chart."""
import argparse, csv, json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

CONDITIONS = [("Baseline", "baseline"), ("20 ms delay", "delay20"),
              ("2% loss", "loss2")]
ORDER = ["Custom (WebSocket)", "rosbridge", "MQTT", "HTTP polling"]

_ap = argparse.ArgumentParser()
_ap.add_argument("--dir", default="results")
DIR = _ap.parse_args().dir

def load(label):
    path = f"{DIR}/{label}_summary.csv"
    if not os.path.exists(path):
        return {}
    meta = json.load(open(f"{DIR}/{label}_meta.json"))
    secs = meta["repeats"] * (meta["duration_s"] - meta["warmup_s"])
    out = {}
    for r in csv.DictReader(open(path)):
        r["rate"] = float(r["n"]) / secs
        out[r["Architecture"]] = r
    return out

data = {}
for name, label in CONDITIONS:
    data[name] = load(label)
# the first HTTP loss run stopped early; use the re-run instead
rerun = load("loss2_http")
if rerun and "HTTP polling" in rerun:
    data["2% loss"]["HTTP polling"] = rerun["HTTP polling"]

cols = ["median_ms", "p95_ms", "p99_ms", "max_ms"]
print("| Architecture | Condition | Median (ms) | 95th (ms) | 99th (ms) | Max (ms) | Updates/s |")
print("|---|---|---|---|---|---|---|")
for arch in ORDER:
    for cname, _ in CONDITIONS:
        r = data[cname].get(arch)
        if r:
            print(f"| {arch} | {cname} | " +
                  " | ".join(r[c] for c in cols) + f" | {r['rate']:.1f} |")

fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
width = 0.26
for ax, col, title in [(axes[0], "median_ms", "Median latency"),
                       (axes[1], "p99_ms", "99th percentile latency")]:
    for i, (cname, _) in enumerate(CONDITIONS):
        vals = [float(data[cname][a][col]) if a in data[cname] else 0
                for a in ORDER]
        ax.bar([x + (i - 1) * width for x in range(len(ORDER))], vals,
               width, label=cname)
    ax.set_yscale("log")
    ax.set_xticks(range(len(ORDER)), ORDER, rotation=15)
    ax.set_ylabel("ms (log scale)")
    ax.set_title(title)
    ax.grid(axis="y", alpha=0.3)
axes[0].legend()
fig.tight_layout()
fig.savefig(f"{DIR}/comparison.png", dpi=160)
print(f"\nSaved {DIR}/comparison.png")
