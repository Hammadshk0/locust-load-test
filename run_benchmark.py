"""Run the Locust test plan at several concurrency levels and record the results.

Starts the local test service, runs one headless Locust run per user count,
and appends the aggregated numbers to results/results.csv. The raw Locust CSV
files and console output for each stage are kept in results/raw/ so any number
in the summary can be traced back to a run.

    python3 run_benchmark.py                # stages 1, 5, 10, 25, 50 users
    python3 run_benchmark.py --users 1 5    # a subset
    python3 run_benchmark.py --run-time 60  # longer stages

Nothing here talks to the internet; the only target is 127.0.0.1.
"""

import argparse
import csv
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results")
RAW = os.path.join(RESULTS, "raw")
SUMMARY = os.path.join(RESULTS, "results.csv")
PORT = 8099
HOST = f"http://127.0.0.1:{PORT}"

FIELDS = ["concurrent_users", "requests", "failures", "avg_ms", "p50_ms", "p95_ms", "p99_ms", "max_ms", "rps"]


def wait_for_target(timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{HOST}/api/health", timeout=1) as response:
                if response.status == 200:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def read_aggregated(stage_prefix):
    """Return the 'Aggregated' row from Locust's stats CSV as a dict."""
    stats_file = f"{stage_prefix}_stats.csv"
    with open(stats_file, newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("Name") == "Aggregated":
                return row
    raise RuntimeError(f"no Aggregated row in {stats_file}")


def run_stage(users, run_time, spawn_rate):
    prefix = os.path.join(RAW, f"stage_{users}u")
    cmd = [
        sys.executable, "-m", "locust",
        "-f", os.path.join(HERE, "locustfile.py"),
        "--headless",
        "--users", str(users),
        "--spawn-rate", str(spawn_rate),
        "--run-time", f"{run_time}s",
        "--host", HOST,
        "--csv", prefix,
        "--only-summary",
        "--loglevel", "WARNING",
    ]
    print(f"\n=== {users} concurrent users, {run_time}s ===", flush=True)
    completed = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    with open(f"{prefix}_console.txt", "w") as handle:
        handle.write(completed.stdout + completed.stderr)
    if completed.returncode != 0:
        raise RuntimeError(f"locust exited {completed.returncode}:\n{completed.stderr[-2000:]}")

    row = read_aggregated(prefix)
    return {
        "concurrent_users": users,
        "requests": int(row["Request Count"]),
        "failures": int(row["Failure Count"]),
        "avg_ms": float(row["Average Response Time"]),
        "p50_ms": float(row["50%"]),
        "p95_ms": float(row["95%"]),
        "p99_ms": float(row["99%"]),
        "max_ms": float(row["Max Response Time"]),
        "rps": round(float(row["Requests/s"]), 2),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--users", type=int, nargs="+", default=[1, 5, 10, 25, 50])
    parser.add_argument("--run-time", type=int, default=20, help="seconds per stage")
    parser.add_argument("--spawn-rate", type=int, default=0, help="users per second (0 = all at once)")
    args = parser.parse_args()

    os.makedirs(RAW, exist_ok=True)
    spawn_rate = args.spawn_rate or max(args.users)

    target = subprocess.Popen([sys.executable, os.path.join(HERE, "target_app.py"), "--port", str(PORT)])
    try:
        if not wait_for_target():
            raise RuntimeError("test service did not come up")
        new_file = not os.path.exists(SUMMARY)
        with open(SUMMARY, "a", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            if new_file:
                writer.writeheader()
            for users in args.users:
                writer.writerow(run_stage(users, args.run_time, spawn_rate))
                handle.flush()
                print(f"  recorded {users} users", flush=True)
    finally:
        target.terminate()
        target.wait(timeout=10)
    print(f"\nresults written to {SUMMARY}")


if __name__ == "__main__":
    main()
