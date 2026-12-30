# Locust load test: response time under concurrent load

I put this load test together while working on application support at Tata Consultancy Services, where I performed load testing with Locust to measure how the application responded under concurrent load.

The application itself is internal to my employer and can't be published. So the same test plan runs here against a small local test service that stands in for it: a liveness check, a paginated list read, a heavier summary read, and a create. Every number in the results below comes from an actual run of this repository on one machine. None of them are numbers from the internal application.

## What the test does

| Request | Weight | What it exercises |
| --- | --- | --- |
| `GET /api/health` | 6 | Liveness check, no business work behind it |
| `GET /api/items` | 3 | Read the first page of records |
| `GET /api/summary` | 2 | Aggregation over all records |
| `POST /api/items` | 1 | Write path, creates a record |

The weights are the mix of traffic the test generates: mostly cheap reads, fewer list reads, fewer still summary reads, and a small share of writes.

## How the load is applied

- One Locust user class, `AppUser` in `locustfile.py`. Each virtual user waits 0.5 to 1.5 seconds between requests, so the load looks like people using a web app rather than a tight request loop.
- Stages of 1, 5, 10, 25 and 50 concurrent users. Each stage spawns all of its users at the start and runs for 25 seconds.
- Locust writes one CSV set per stage. `run_benchmark.py` reads the aggregated row from each stage and appends it to `results/results.csv`.
- The list read and the create are wrapped in `catch_response`, so a wrong status code or a missing payload counts as a failure instead of passing silently.

## How to run it

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python3 run_benchmark.py     # stages 1 5 10 25 50, 20s each by default
python3 plot_results.py      # writes results/response_time_vs_users.png
```

By hand, with the Locust web UI:

```bash
python3 target_app.py --port 8099
locust -f locustfile.py --host http://127.0.0.1:8099   # UI on http://localhost:8089
```

Run with Python 3.10 and Locust 2.46.0.

## Results

Run on 30 December 2026 in a single Linux container, with the load generator and the test service on the same CPU.

| Concurrent users | Requests | Failures | Average (ms) | p95 (ms) | p99 (ms) | Max (ms) | Throughput (req/s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 26 | 0 | 22.0 | 42 | 83 | 83 | 1.1 |
| 5 | 121 | 0 | 23.4 | 42 | 86 | 86 | 5.1 |
| 10 | 253 | 0 | 21.4 | 42 | 87 | 87 | 10.5 |
| 25 | 608 | 0 | 33.6 | 43 | 1000 | 1040 | 25.3 |
| 50 | 1243 | 0 | 31.3 | 42 | 97 | 1243 | 51.9 |

2,251 requests in total and no failures.

![Response time and throughput against concurrent users](results/response_time_vs_users.png)

What the numbers say:

- Response time did not degrade as load went up. The 95th percentile stayed at 42 to 43 ms from 1 user to 50 users, and the average stayed between 21 and 34 ms. The test service spends 40 ms of simulated work on each request, so the p95 line is that work plus a couple of milliseconds of overhead.
- Throughput scaled close to linearly, 1.1 to 51.9 requests per second between 1 and 50 users, with no failures and no queue building up.
- The p99 spike to about 1 second at 25 users comes from the health check: its median is 1 ms and its p99 is 1000 ms, meaning a handful of requests took about a second while the rest were immediate. That looks like a connection being re-established on the client side rather than the service being slow, so p95 is the line to read here.
- Nothing saturated, so this run does not show where the service would break. Finding that point would need more users than one container running both the load generator and the target can produce.

Per request at 50 users:

| Request | Requests | Median (ms) | p95 (ms) | Max (ms) |
| --- | --- | --- | --- | --- |
| `GET /api/health` | 667 | 1 | 37 | 1243 |
| `GET /api/items` | 313 | 41 | 83 | 96 |
| `POST /api/items` | 94 | 41 | 42 | 98 |
| `GET /api/summary` | 169 | 41 | 86 | 97 |

## What this is not

- It is not a capacity test of the internal application. The target is a small local service with synthetic work, and the real system's endpoints, data volumes and infrastructure are not reproduced.
- The load generator and the target shared one CPU, so these numbers describe this container, not a production environment.
- 25-second stages are short. They are enough to show a trend, not enough to catch a slow memory or connection leak.

## Files

- `target_app.py`: the local test service, Python standard library only. It sleeps 40 ms per request apart from the health check, standing in for database and business logic time. Set `SIMULATED_WORK_MS=0` to remove that.
- `locustfile.py`: the Locust user class and the request mix.
- `run_benchmark.py`: starts the service, runs the staged headless Locust runs, and writes `results/results.csv`. Per-stage raw output goes to `results/raw/`, which is not committed.
- `plot_results.py`: builds the chart from `results/results.csv`.
- `results/results.csv`: the summary numbers in the table above.
