"""
02_trip_analysis.py - Phase 1: aggregate one month of Citi Bike trips with DuckDB.

Run from the project root (after `python -m pip install duckdb`):
    python scripts\\02_trip_analysis.py

Steps
1. Extract the monthly zip (5 CSV parts) to data/raw/citibike/<month>/ (skipped if done).
2. Load all CSV parts into an in-memory DuckDB table (SQL on a ~5 M row file in seconds).
3. Clean: drop trips with missing station IDs and with implausible durations
   (< 60 s = false starts / re-docks, > 24 h = lost or stolen bikes).
4. Write aggregated tables to data/processed/trips/:
   - summary.csv            one row per metric (totals, cleaning counts, shares)
   - station_activity.csv   starts, ends and total trips per station
   - od_pairs_top.csv       top 100 origin-destination pairs (start != end)
   - trips_by_hour.csv      trips per hour of day, weekday vs weekend
"""

import sys
import time
import zipfile
from pathlib import Path

try:
    import duckdb
except ImportError:
    sys.exit("DuckDB is missing. Install it first:  python -m pip install duckdb")

MONTH = "202609"
ROOT = Path(__file__).resolve().parents[1]
ZIP = ROOT / "data" / "raw" / "citibike" / f"{MONTH}-citibike-tripdata.zip"
CSV_DIR = ROOT / "data" / "raw" / "citibike" / MONTH
OUT = ROOT / "data" / "processed" / "trips"
TOP_OD = 100


def extract() -> None:
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP) as z:
        for info in z.infolist():
            name = Path(info.filename).name
            if not name.endswith(".csv") or name.startswith("._"):
                continue  # skip folders and macOS metadata files
            dest = CSV_DIR / name
            if dest.exists() and dest.stat().st_size == info.file_size:
                print(f"  {name} already extracted")
                continue
            print(f"  extracting {name} ({info.file_size / 1e6:,.0f} MB)")
            with z.open(info) as src, open(dest, "wb") as dst:
                while chunk := src.read(16 * 1024 * 1024):
                    dst.write(chunk)


def copy(con, sql: str, name: str) -> None:
    path = (OUT / name).as_posix()
    con.execute(f"COPY ({sql}) TO '{path}' (HEADER, DELIMITER ',')")
    print(f"  wrote {OUT.relative_to(ROOT) / name}")


def main() -> None:
    t0 = time.time()
    print("1) Extracting CSV files")
    extract()
    OUT.mkdir(parents=True, exist_ok=True)

    print("2) Loading CSVs into DuckDB")
    con = duckdb.connect()
    pattern = (CSV_DIR / "*.csv").as_posix()
    # Station IDs look like numbers (6289.06) but are codes: read them as text,
    # otherwise 5043.10 would become 5043.1 and stop matching the GBFS short_name.
    con.execute(f"""
        CREATE TABLE raw AS
        SELECT *, epoch(ended_at - started_at) AS dur_s
        FROM read_csv('{pattern}', header = true, union_by_name = true,
                      types = {{'ride_id': 'VARCHAR',
                               'start_station_id': 'VARCHAR',
                               'end_station_id': 'VARCHAR'}})
    """)
    n_raw = con.execute("SELECT count(*) FROM raw").fetchone()[0]
    print(f"   {n_raw:,} rows loaded")

    print("3) Cleaning")
    con.execute("""
        CREATE TABLE trips AS
        SELECT * FROM raw
        WHERE start_station_id IS NOT NULL AND end_station_id IS NOT NULL
          AND dur_s BETWEEN 60 AND 86400
    """)
    q = lambda sql: con.execute(sql).fetchone()[0]
    metrics = {
        "month": MONTH,
        "rows_raw": n_raw,
        "duplicate_ride_id": q("SELECT count(*) - count(DISTINCT ride_id) FROM raw"),
        "missing_start_station": q("SELECT count(*) FROM raw WHERE start_station_id IS NULL"),
        "missing_end_station": q("SELECT count(*) FROM raw WHERE end_station_id IS NULL"),
        "duration_under_60s": q("SELECT count(*) FROM raw WHERE dur_s < 60"),
        "duration_over_24h": q("SELECT count(*) FROM raw WHERE dur_s > 86400"),
        "trips_clean": q("SELECT count(*) FROM trips"),
        "share_member_pct": q("SELECT round(100 * avg((member_casual = 'member')::INT), 1) FROM trips"),
        "share_ebike_pct": q("SELECT round(100 * avg((rideable_type = 'electric_bike')::INT), 1) FROM trips"),
        "median_duration_min": q("SELECT round(median(dur_s) / 60, 1) FROM trips"),
        "round_trips_same_station": q("SELECT count(*) FROM trips WHERE start_station_id = end_station_id"),
        "stations_used": q("SELECT count(DISTINCT start_station_id) FROM trips"),
    }
    for k, v in metrics.items():
        print(f"   {k:28s} {v:>12,}" if isinstance(v, (int, float)) else f"   {k:28s} {v:>12}")

    print("4) Writing aggregated tables")
    con.execute("CREATE TABLE summary (metric VARCHAR, value VARCHAR)")
    con.executemany("INSERT INTO summary VALUES (?, ?)", [(k, str(v)) for k, v in metrics.items()])
    copy(con, "SELECT * FROM summary", "summary.csv")

    # Per-station activity. Coordinates = median of trip coordinates (fallback only;
    # in QGIS the official GBFS location is used via the short_name join).
    copy(con, """
        WITH s AS (
            SELECT start_station_id AS station_id, any_value(start_station_name) AS station_name,
                   count(*) AS starts, median(start_lat) AS lat, median(start_lng) AS lon
            FROM trips GROUP BY 1),
        e AS (
            SELECT end_station_id AS station_id, count(*) AS ends
            FROM trips GROUP BY 1)
        SELECT s.station_id, s.station_name, s.starts, coalesce(e.ends, 0) AS ends,
               s.starts + coalesce(e.ends, 0) AS total_trips,
               round(s.lat, 6) AS lat, round(s.lon, 6) AS lon
        FROM s LEFT JOIN e USING (station_id)
        ORDER BY total_trips DESC
    """, "station_activity.csv")

    copy(con, f"""
        SELECT start_station_id, any_value(start_station_name) AS start_name,
               end_station_id, any_value(end_station_name) AS end_name,
               count(*) AS trips,
               round(median(dur_s) / 60, 1) AS median_min,
               round(median(start_lat), 6) AS start_lat, round(median(start_lng), 6) AS start_lon,
               round(median(end_lat), 6) AS end_lat, round(median(end_lng), 6) AS end_lon
        FROM trips
        WHERE start_station_id <> end_station_id
        GROUP BY start_station_id, end_station_id
        ORDER BY trips DESC
        LIMIT {TOP_OD}
    """, "od_pairs_top.csv")

    copy(con, """
        SELECT hour(started_at) AS hour,
               CASE WHEN dayofweek(started_at) IN (0, 6) THEN 'weekend' ELSE 'weekday' END AS day_type,
               count(*) AS trips
        FROM trips GROUP BY ALL ORDER BY day_type, hour
    """, "trips_by_hour.csv")

    print("\nTop 10 stations (starts + ends):")
    for row in con.execute(f"SELECT station_name, total_trips FROM read_csv('{(OUT / 'station_activity.csv').as_posix()}') LIMIT 10").fetchall():
        print(f"   {row[1]:>8,}  {row[0]}")
    print("\nTop 10 routes (A -> B):")
    for row in con.execute(f"SELECT start_name, end_name, trips FROM read_csv('{(OUT / 'od_pairs_top.csv').as_posix()}') LIMIT 10").fetchall():
        print(f"   {row[2]:>6,}  {row[0]}  ->  {row[1]}")

    print(f"\nDone in {time.time() - t0:,.0f} s")


if __name__ == "__main__":
    main()
