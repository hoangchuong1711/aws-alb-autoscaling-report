"""HAWeb: 200 Locust users, one /work task per user per 40 s. Run via run_retest.py."""
import csv
import logging
import os
import random
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

from locust import HttpUser, constant_pacing, events, task
import gevent
import requests

ZONE = timezone(timedelta(hours=7))
OUT = Path(os.environ.get("HAWEB_RUN_DIR", "."))


def stamp():
    return datetime.now(ZONE).isoformat(timespec="milliseconds")


def stop_early(env, reason):
    if not env.abort_reason:
        env.abort_reason = reason
        logging.error("DUNG SOM: %s", reason)
        env.process_exit_code = 2
        gevent.spawn(env.runner.quit)


def monitor(env):
    """Probe the ALB separately. These requests never enter the Locust totals."""
    misses = 0
    while True:
        start = time.monotonic()
        when = stamp()
        try:
            r = requests.get(env.host + "/health", timeout=5, allow_redirects=False)
            result = str(r.status_code)
            if result == "200" and r.text.strip() != "ok":
                result = "invalid_body"
        except requests.RequestException as exc:
            result = type(exc).__name__
        elapsed = time.monotonic() - start
        env.trace.writerow([when, env.runner.user_count, "/health", round(elapsed*1000, 2), result])
        misses = 0 if result == "200" else misses + 1
        if misses >= 3:
            stop_early(env, "3 consecutive client /health failures")
            return
        gevent.sleep(max(0, 5 - elapsed))


@events.test_start.add_listener
def begin(environment, **kwargs):
    # /work failures are measurements. Only access denial or loss of /health aborts the run.
    environment.recent_work = deque(maxlen=50)
    environment.work_warning = False
    logging.info("HAWeb: 5 failures in 50 /work requests triggers a warning only.")
    environment.abort_reason = ""
    environment.trace_file = (OUT / "trace.csv").open("x", encoding="utf-8", newline="", buffering=1)
    environment.trace = csv.writer(environment.trace_file)
    environment.trace.writerow(["time_utc7", "users", "path", "ms", "result"])
    environment.probe = gevent.spawn(monitor, environment)


@events.test_stop.add_listener
def finish(environment, **kwargs):
    environment.probe.kill()
    environment.trace.writerow([stamp(), 0, "stop", "", environment.abort_reason or "stopped"])
    environment.trace_file.close()


class HAWebPaced(HttpUser):
    wait_time = constant_pacing(40)

    @task
    def work(self):
        # Spread each batch of five users across the second, outside the HTTP timing.
        gevent.sleep(random.random())
        env = self.environment
        start = time.monotonic()
        with self.client.get("/work", timeout=10, catch_response=True, allow_redirects=False) as r:
            ms = round(1000 * (time.monotonic() - start), 2)
            if r.error is not None:
                result = type(r.error).__name__
            elif r.status_code != 200:
                result = str(r.status_code)
            else:
                result = "200" if r.text.strip() == "ok" else "invalid_body"
            if result != "200":
                r.failure(result)
        env.trace.writerow([stamp(), env.runner.user_count, "/work", ms, result])
        if result == "403":
            stop_early(env, "HTTP 403: check tester IP and listener rule")
            return

        recent = env.recent_work
        recent.append(result != "200")
        high_errors = len(recent) == recent.maxlen and sum(recent) >= 5
        if high_errors and not env.work_warning:
            logging.warning("%d of the last %d /work requests failed. Continuing test.",
                            sum(recent), len(recent))
        env.work_warning = high_errors
