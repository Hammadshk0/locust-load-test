"""Chart response time and throughput against concurrent users.

Reads results/results.csv (written by run_benchmark.py) and saves
results/response_time_vs_users.png.
"""

import csv
import os

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
SUMMARY = os.path.join(HERE, "results", "results.csv")
OUT = os.path.join(HERE, "results", "response_time_vs_users.png")


def load():
    with open(SUMMARY, newline="") as handle:
        rows = list(csv.DictReader(handle))
    users = [int(r["concurrent_users"]) for r in rows]
    return users, rows


def main():
    users, rows = load()
    avg = [float(r["avg_ms"]) for r in rows]
    p95 = [float(r["p95_ms"]) for r in rows]
    p99 = [float(r["p99_ms"]) for r in rows]
    rps = [float(r["rps"]) for r in rows]

    fig, (ax_time, ax_rate) = plt.subplots(1, 2, figsize=(11, 4.6), dpi=150)

    ax_time.plot(users, avg, label="Average", color="#1f77b4", marker="o", linewidth=1.8, markersize=5)
    ax_time.plot(users, p95, label="95th percentile", color="#ff7f0e", marker="^", linewidth=1.8, markersize=5)
    ax_time.plot(users, p99, label="99th percentile", color="#d62728", marker="v", linewidth=1.4,
                 linestyle="--", markersize=4, alpha=0.85)
    for x, y in zip(users, p95):
        ax_time.annotate(f"{y:.0f}", (x, y), textcoords="offset points", xytext=(0, 8),
                         ha="center", fontsize=8, color="#ff7f0e")
    ax_time.set_title("Response time vs concurrent users", fontsize=11)
    ax_time.set_xlabel("Concurrent users")
    ax_time.set_ylabel("Response time (ms)")
    ax_time.set_xticks(users)
    ax_time.set_yscale("log")
    ax_time.set_ylim(1, 2000)
    ax_time.set_yticks([1, 10, 100, 1000])
    ax_time.get_yaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax_time.axhline(40, color="#777777", linestyle=":", linewidth=1.2)
    ax_time.text(1, 1.5, "dotted line: the 40 ms of simulated work in the test service",
                 ha="left", va="bottom", fontsize=8, color="#555555")
    ax_time.grid(True, linestyle=":", alpha=0.6)
    ax_time.legend(frameon=False, fontsize=9)

    ax_rate.plot(users, rps, label="Throughput", color="#2ca02c", marker="s", linewidth=1.8, markersize=5)
    for x, y in zip(users, rps):
        ax_rate.annotate(f"{y:.0f}", (x, y), textcoords="offset points", xytext=(0, 8),
                         ha="center", fontsize=8, color="#2ca02c")
    ax_rate.set_title("Throughput vs concurrent users", fontsize=11)
    ax_rate.set_xlabel("Concurrent users")
    ax_rate.set_ylabel("Requests per second")
    ax_rate.set_xticks(users)
    ax_rate.set_ylim(bottom=0)
    ax_rate.grid(True, linestyle=":", alpha=0.6)
    ax_rate.legend(frameon=False, fontsize=9)

    fig.suptitle("Locust load test against the local test service", fontsize=12)
    fig.tight_layout()
    fig.savefig(OUT)
    print(f"wrote {OUT}")

    total_requests = sum(int(r["requests"]) for r in rows)
    total_failures = sum(int(r["failures"]) for r in rows)
    print(f"{total_requests} requests, {total_failures} failures across {len(rows)} stages")


if __name__ == "__main__":
    main()
