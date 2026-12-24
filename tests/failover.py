"""Theo dõi HAWeb qua ALB. Python 3.9+, chỉ dùng thư viện chuẩn.
Chạy: python failover.py     Dừng và xem thống kê: Ctrl+C
Không gọi API quản trị AWS. Chỉ gửi GET / và GET /health mỗi giây.
"""
import csv
import re
import time
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from http.client import HTTPConnection
from pathlib import Path

HOST = "HAWeb-ALB-189326026.us-east-1.elb.amazonaws.com"
VN = timezone(timedelta(hours=7))
PATHS = ("/health", "/")
LIMIT = 15 * 60  # Tự dừng sau 15 phút nếu quên bấm Ctrl+C.

def now():
    return datetime.now(VN)

def probe(path):
    stamp = now().isoformat(timespec="milliseconds")
    start = time.monotonic()
    status, iid, az, error = "", "", "", ""
    conn = HTTPConnection(HOST, timeout=3)
    try:
        conn.request("GET", path, headers={"Connection": "close"})
        response = conn.getresponse()
        status = response.status
        body = response.read(65536).decode("utf-8", errors="replace")
        if status != 200:
            error = "HTTP_" + str(status)
        elif path == "/health":
            if body.strip() != "ok":
                error = "unexpected_health_body"
        else:
            instance = re.search(r"\bi-[0-9a-f]{8,17}\b", body)
            zone = re.search(r"\bus-east-1[a-z]\b", body)
            iid = instance.group() if instance else ""
            az = zone.group() if zone else ""
            if not iid or not az:
                error = "missing_instance_or_az"
    except Exception as exc:
        error = type(exc).__name__
    finally:
        conn.close()
    ms = round((time.monotonic() - start) * 1000, 1)
    return stamp, path, status, ms, iid, az, error

def main():
    folder = Path(__file__).resolve().parents[1] / "docs" / "data" / "tuan3" / "failover"
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / ("failover_" + now().strftime("%Y%m%d_%H%M%S") + ".csv")
    counts = {path: Counter() for path in PATHS}
    lock = threading.Lock()
    print("ALB:", HOST, "\nCSV:", file)
    print("UTC+7 | Ctrl+C de dung. Cho 60 giay va kiem tra ca hai AZ truoc khi thu.")
    with file.open("x", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f)
        out.writerow(["timestamp_utc7","path","http","latency_ms","instance_id","az","error"])
        def record(path):
            row = probe(path)
            stamp, _, http, ms, iid, az, error = row
            with lock:
                out.writerow(row)
                f.flush()
                counts[path]["total"] += 1
                counts[path]["http_errors"] += int(http != 200)
                counts[path]["invalid_body"] += int(http == 200 and bool(error))
                print(f"{stamp[11:23]} {path:7} {http or 'ERR'} {ms:7.1f}ms {iid} {az} {error}", flush=True)
        with ThreadPoolExecutor(max_workers=8) as pool:
            start = time.monotonic()
            try:
                for tick in range(LIMIT):
                    time.sleep(max(0, start + tick - time.monotonic()))
                    if time.monotonic() - start - tick > 1:
                        continue  # Không gửi dồn nếu máy tính vừa thoát chế độ ngủ.
                    for path in PATHS:
                        pool.submit(record, path)
            except KeyboardInterrupt:
                print("\nDang cho cac yeu cau con lai...")
    for path, c in counts.items():
        print(f"{path}: total={c['total']}, HTTP_non_200_or_timeout={c['http_errors']}, "
              f"invalid_body_200={c['invalid_body']}")
    print("CSV:", file)

if __name__ == "__main__":
    main()
