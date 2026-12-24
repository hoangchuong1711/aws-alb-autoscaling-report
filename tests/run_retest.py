r"""Usage from repo root: .\.venv\Scripts\python.exe tests\run_retest.py 15"""
import argparse
import csv
import math
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

HOST = "http://HAWeb-ALB-189326026.us-east-1.elb.amazonaws.com"
ZONE = timezone(timedelta(hours=7))
ROOT = Path(__file__).resolve().parents[1]


def check_host():
    for endpoint in ("/health", "/work"):
        try:
            r = requests.get(HOST + endpoint, timeout=10, allow_redirects=False)
        except requests.RequestException as exc:
            raise SystemExit(f"Preflight {endpoint}: {type(exc).__name__}. No load started.")
        if r.status_code != 200 or r.text.strip() != "ok":
            raise SystemExit(f"Preflight {endpoint}: HTTP {r.status_code}, expected 200 + ok. Check ALB and source IP.")
        print("OK", endpoint, flush=True)


def summarize(folder):
    # First continuous 600 s at 200 users, independently verified via Locust history.
    with (folder / "locust_stats_history.csv").open(encoding="utf-8-sig") as stream:
        samples = [(int(r["Timestamp"]), int(r["User Count"])) for r in csv.DictReader(stream)
                   if r["Name"] == "Aggregated"]
    times = []
    for sec, users in samples:
        if users != 200 or (times and sec - times[-1] > 3):
            times.clear()
        if users == 200:
            times.append(sec)
            if sec - times[0] >= 600:
                break
    with (folder / "trace.csv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    lines = [f"Run: {folder.name}", "200 users, 5 users/s, /work once per 40 s per user, timeout 10 s"]
    if rows and rows[-1]["path"] == "stop":
        lines.append("Stop: " + rows[-1]["result"])
    else:
        lines.append("Missing stop record: check interruptions.")
    if not times or times[-1] - times[0] < 600:
        lines.append("INCOMPLETE: no verified continuous 600 s at 200 users.")
    else:
        start = times[0]
        window = [r for r in rows if start <= datetime.fromisoformat(r["time_utc7"]).timestamp() < start+600]
        work = [r for r in window if r["path"] == "/work"]
        ok = [r for r in work if r["result"] == "200"]
        health = [r for r in window if r["path"] == "/health"]
        lines.append(f"First 600 s at 200 users, completions from {datetime.fromtimestamp(start, ZONE).isoformat()}")
        lines.append(f"Client /health failures: {sum(r['result'] != '200' for r in health)}/{len(health)}")
        if work:
            lines.append(f"/work: {len(work)} total, {len(work)-len(ok)} failed, "
                         f"{100*(1-len(ok)/len(work)):.3f}% errors, {len(ok)/600:.3f} successes/s")
        for label, group in [("All", work), ("Successful", ok)]:
            values = sorted(float(r["ms"]) for r in group)
            if values:
                lines.append(label + " (nearest rank): " + ", ".join(
                    f"p{q}={values[math.ceil(q*len(values)/100)-1]:.2f} ms" for q in (50, 95, 99)))
    report = "\n".join(lines) + "\n"
    (folder / "summary.txt").write_text(report, encoding="utf-8")
    print(report)


def main():
    parser = argparse.ArgumentParser(description="Label only. Set the target on AWS before running.")
    parser.add_argument("target", choices=["15", "80"])
    args = parser.parse_args()
    print(f"Target label {args.target}%. Verify HAWeb-CPU-Tracking in AWS. No AWS configuration changes.", flush=True)
    check_host()
    folder = ROOT / "docs" / "data" / "tuan3" / ("paced" + args.target + datetime.now(ZONE).strftime("_%Y%m%d_%H%M%S"))
    folder.mkdir(parents=True, exist_ok=False)
    print("Results:", folder, flush=True)
    cmd = [sys.executable, "-m", "locust", "-f", str(Path(__file__).with_name("locust_retest.py")),
           "--headless", "--host", HOST, "-u", "200", "-r", "5", "-t", "12m",
           "--csv", str(folder / "locust"), "--csv-full-history", "--html", str(folder / "report.html")]
    run = subprocess.run(cmd, cwd=ROOT, env=dict(os.environ, HAWEB_RUN_DIR=str(folder)))
    if (folder / "locust_stats_history.csv").exists() and (folder / "trace.csv").exists():
        summarize(folder)
    return run.returncode


if __name__ == "__main__":
    sys.exit(main())
