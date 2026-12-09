import csv
import statistics
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

with open("results/control_latency.csv") as f:
    values = [float(row["trial_ms"]) for row in csv.DictReader(f)]

trials = list(range(1, len(values) + 1))
median = statistics.median(values)

print(f"Trials: {len(values)}  Median: {median:.2f} ms  Min: {min(values)} ms  Max: {max(values)} ms")

fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(trials, values, marker="o", color="#1f77b4", linewidth=1.5, label="Trial latency")
ax.axhline(median, color="#d62728", linestyle="--", linewidth=1.5,
           label=f"Median ({median:.2f} ms)")
ax.axhline(100, color="grey", linestyle=":", linewidth=1.5,
           label="0.1 s perception limit (Card et al., 1991)")

ax.set_xlabel("Trial number")
ax.set_ylabel("Command-to-movement latency (ms)")
ax.set_xticks(trials)
ax.set_ylim(0, 110)
ax.grid(axis="y", alpha=0.3)
ax.legend(loc="lower right", frameon=False)

plt.tight_layout()
plt.savefig("results/control_latency.png", dpi=300)
print("Saved results/control_latency.png")
