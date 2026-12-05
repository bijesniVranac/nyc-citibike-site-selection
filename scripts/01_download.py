"""
01_download.py - Download raw data for the NYC Citi Bike site-selection project.

Run from the project root:
    python scripts\\01_download.py

Uses only the Python standard library (no pip installs needed).
Already downloaded files are skipped, so the script is safe to re-run.
Every download is logged to data/raw/download_log.csv (file, URL, bytes, UTC time).
"""

import csv
import datetime as dt
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
LOG = RAW / "download_log.csv"

TRIP_MONTH = "202609"  # September 2026: latest complete summer month

SOURCES = [
    # (local relative path, URL, short description)
    (f"citibike/{TRIP_MONTH}-citibike-tripdata.zip",
     f"https://s3.amazonaws.com/tripdata/{TRIP_MONTH}-citibike-tripdata.zip",
     "Citi Bike trip data, one month (~970 MB zip)"),
    ("citibike/station_information.json",
     "https://gbfs.lyft.com/gbfs/2.3/bkn/en/station_information.json",
     "Citi Bike GBFS station information (live snapshot)"),
    ("census/tl_2020_36_tabblock20.zip",
     "https://www2.census.gov/geo/tiger/TIGER2020/TABBLOCK20/tl_2020_36_tabblock20.zip",
     "2020 Census blocks, New York State, with POP20 (~330 MB zip)"),
    ("nyc/borough_boundaries.geojson",
     "https://data.cityofnewyork.us/resource/gthc-hcne.geojson",
     "NYC borough boundaries (DCP, clipped to shoreline)"),
    ("mta/mta_subway_stations.csv",
     "https://data.ny.gov/api/views/39hk-dx4f/rows.csv?accessType=DOWNLOAD",
     "MTA subway stations"),
]

HEADERS = {"User-Agent": "Mozilla/5.0 (GIS portfolio data download script)"}


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:,.1f} {unit}"
        n /= 1024
    return f"{n:,.1f} TB"


def download(url: str, dest: Path) -> int:
    """Stream url to dest via a .part file; return bytes written."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(1, 5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                done, t0, last = 0, time.time(), 0.0
                while chunk := r.read(1024 * 1024):
                    f.write(chunk)
                    done += len(chunk)
                    now = time.time()
                    if now - last > 1:
                        last = now
                        pct = f"{done / total * 100:5.1f}%" if total else ""
                        speed = done / max(now - t0, 1e-6)
                        print(f"\r    {pct} {human(done)} @ {human(speed)}/s   ", end="", flush=True)
            print()
            tmp.replace(dest)
            return dest.stat().st_size
        except Exception as e:  # network hiccup -> retry with backoff
            print(f"\n    attempt {attempt} failed: {e}")
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)
    return 0


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    new_log = not LOG.exists()
    with open(LOG, "a", newline="", encoding="utf-8") as logf:
        log = csv.writer(logf)
        if new_log:
            log.writerow(["file", "url", "bytes", "downloaded_utc"])
        for rel, url, desc in SOURCES:
            dest = RAW / rel
            print(f"\n[{desc}]\n  -> {dest.relative_to(ROOT)}")
            if dest.exists() and dest.stat().st_size > 0:
                print("    already exists, skipped")
                continue
            size = download(url, dest)
            stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            log.writerow([rel, url, size, stamp])
            logf.flush()
            print(f"    done: {human(size)}")
    print("\nAll downloads finished. Log:", LOG.relative_to(ROOT))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nInterrupted - re-run the script to resume missing files.")
