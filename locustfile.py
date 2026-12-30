"""Locust test plan for the application load test.

Workload mix mirrors the traffic I generated against the internal application:
mostly cheap reads, some list reads, a few writes, and the occasional heavier
summary read. Wait time between tasks is 1-3 seconds, so each virtual user
behaves like a person clicking through the app rather than a tight loop.

Run with the web UI:
    locust -f locustfile.py --host http://127.0.0.1:8099

Run headless (what run_benchmark.py does):
    locust -f locustfile.py --headless -u 25 -r 25 -t 20s \
        --host http://127.0.0.1:8099 --csv results/stage_25 --only-summary
"""

import random

from locust import HttpUser, between, task


class AppUser(HttpUser):
    """A single simulated user of the application."""

    # think time between requests: 0.5-1.5 s, like a person using a web app
    wait_time = between(0.5, 1.5)

    def on_start(self):
        """Hit the health endpoint once so a slow first connection is not
        counted as a response-time spike in the first task."""
        self.client.get("/api/health", name="/api/health")

    @task(6)
    def health(self):
        """Liveness check - the most frequent call."""
        self.client.get("/api/health", name="/api/health")

    @task(3)
    def list_items(self):
        """Read the first page of records."""
        with self.client.get("/api/items", name="/api/items", catch_response=True) as response:
            if response.status_code == 200 and "items" in response.json():
                response.success()
            else:
                response.failure(f"unexpected response: {response.status_code}")

    @task(2)
    def summary(self):
        """Heavier read: aggregation over all records."""
        self.client.get("/api/summary", name="/api/summary")

    @task(1)
    def create_item(self):
        """Write path: create a record."""
        payload = {"name": f"load-test-{random.randint(1000, 9999)}"}
        with self.client.post("/api/items", json=payload, name="/api/items [POST]", catch_response=True) as response:
            if response.status_code == 201:
                response.success()
            else:
                response.failure(f"create failed: {response.status_code}")
