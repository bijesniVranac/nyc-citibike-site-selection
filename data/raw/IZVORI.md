# Data sources

Downloaded with `scripts/01_download.py`. Exact download times and file sizes are in `download_log.csv` in this folder.
Download date: 2026-12-05 (planned; confirmed by the log).

| # | Dataset | Publisher | URL | License / terms | Local file |
|---|---------|-----------|-----|-----------------|------------|
| 1 | Citi Bike trip histories, September 2026 | Lyft / Citi Bike NYC | https://citibikenyc.com/system-data (file: https://s3.amazonaws.com/tripdata/202609-citibike-tripdata.zip) | Citi Bike Data License Agreement (https://citibikenyc.com/data-sharing-policy) | `citibike/202609-citibike-tripdata.zip` |
| 2 | Citi Bike station information (GBFS 2.3 feed, live snapshot) | Lyft / Citi Bike NYC | https://gbfs.lyft.com/gbfs/2.3/bkn/en/station_information.json | Citi Bike Data License Agreement | `citibike/station_information.json` |
| 3 | 2020 Census Blocks with population (TIGER/Line TABBLOCK20, field `POP20`), New York State | U.S. Census Bureau | https://www2.census.gov/geo/tiger/TIGER2020/TABBLOCK20/ | Public domain (U.S. Government work) | `census/tl_2020_36_tabblock20.zip` |
| 4 | Borough Boundaries (clipped to shoreline) | NYC Department of City Planning, via NYC Open Data | https://data.cityofnewyork.us/d/gthc-hcne | NYC Open Data Terms of Use (https://opendata.cityofnewyork.us/overview/#termsofuse) | `nyc/borough_boundaries.geojson` |
| 5 | MTA Subway Stations | Metropolitan Transportation Authority, via data.ny.gov | https://data.ny.gov/d/39hk-dx4f | NY Open Data Terms of Use (https://data.ny.gov/download/77gx-ii52/application/pdf) | `mta/mta_subway_stations.csv` |
| 6 | 2020 Neighborhood Tabulation Areas (NTAs) | NYC Department of City Planning, via NYC Open Data | https://data.cityofnewyork.us/d/9nt8-h7nd (downloaded 2026-12-05) | NYC Open Data Terms of Use | `nyc/nta_2020.geojson` |

## Notes

- **Why TIGER/Line blocks and not the NYC Open Data "2020 Census Blocks" layer?** The NYC Open Data layer has geometry only, without population. TIGER/Line TABBLOCK20 has geometry plus `POP20` (2020 total population) and `ALAND20` (land area, mÂ²) in a single file, so no table join is needed. NYC is filtered from the state file by county FIPS: 005 Bronx, 047 Brooklyn (Kings), 061 Manhattan (New York), 081 Queens, 085 Staten Island (Richmond).
- **Why GBFS for stations?** It is the official list of active stations with fixed coordinates. Coordinates in trip files vary per ride, and stations with no rides in a month are missing.
- **GBFS is a live feed**: station counts reflect the download date, not September 2026.
- **Trip month**: September 2026 is the latest complete summer month (the October 2026 file was noticeably smaller when checked on 2026-12-05).
- **Census vintage**: 2020 Decennial Census (P.L. 94-171). Population may have changed since 2020.

## Processing log (raw â†’ data/processed/nyc_citibike.gpkg), 2026-12-05

All layers reprojected to EPSG:32618 (WGS 84 / UTM 18N, metres).

| Layer | Features | Notes |
|-------|----------|-------|
| `boroughs` | 5 | From borough_boundaries.geojson |
| `census_blocks_2020` | 37,984 | TIGER blocks filtered to NYC counties; total POP20 = 8,804,190 (matches official 2020 NYC count) |
| `census_blocks_2020_land` | 37,867 | Blocks clipped to the borough shoreline (removes water areas); POP20 = 8,804,159 (31 people in 117 offshore/pier blocks dropped) |
| `citibike_stations_gbfs` | 2,520 | All GBFS stations (raw, incl. New Jersey) |
| `citibike_stations_nyc` | 2,411 | Stations inside NYC, with `boroname`. 109 Jersey City/Hoboken stations removed (all â‰¥ 1.1 km from NYC, so they cannot cover NYC within 300 m) |
| `subway_stations` | 496 | MTA stations (GTFS stop level; 445 unique station complexes) |

Quality checks: 0 invalid geometries, 0 empty geometries, 0 duplicate GEOID20, 0 duplicate station_id, 0 duplicate station coordinates, 0 null POP20, 0 null capacity.

## Phase 1 â€“ trip analysis (September 2026), 2026-12-05

`scripts/02_trip_analysis.py` (DuckDB) â†’ `data/processed/trips/*.csv`: 4,982,855 raw trips â†’ 4,965,672 clean (dropped: 2,917 missing start station, 14,576 missing end station, 1,070 longer than 24 h; 0 shorter than 60 s, 0 duplicate ride_id).

Joining trip station IDs to GBFS `short_name` (2,393 stations with trips): 2,360 exact match; 15 matched after restoring a trailing zero that the trip files drop (e.g. `5712.1` â†’ `5712.10`); 3 matched by station name; 15 not in the current GBFS feed (â‰ˆ37 k trip ends, 0.4 %), placed at the median of their trip coordinates (`match_method = trip_median`).

| Layer | Features | Notes |
|-------|----------|-------|
| `station_activity_202609` | 2,393 | starts, ends, total_trips, rank, match_method |
| `od_top100_routes_202609` | 100 | Straight originâ€“destination lines (start â‰  end), trips, median_min, length_m |

## Phase 2 â€“ coverage, 2026-12-05

| Layer | Features | Notes |
|-------|----------|-------|
| `coverage_300m` | 1 | Buffer 300 m (16 segments) around the 2,411 NYC GBFS stations, dissolved, clipped to land. 221.8 kmÂ² |
| `blocks_coverage` | 37,867 | Land-clipped blocks with `cov_share` (share of block area inside coverage), `pop_covered = pop20 Ã— cov_share` (areal weighting, assumes even population spread within a block), `pop_uncovered`, `density_km2` |

Population within 300 m: 4,985,806 of 8,804,159 (56.6 %). Uncovered: Queens 1,530,879; Brooklyn 1,163,774; Bronx 619,310; Staten Island 495,747; Manhattan 8,643.

## Phase 3 – coverage gaps, 2026-12-05

"Densely populated" = block land density ≥ 11,261 persons/km² (the citywide 2020 average on land). Half of all uncovered residents live in blocks denser than 15,700/km².

| Layer | Features | Notes |
|-------|----------|-------|
| `nta_2020` | 262 | NTA boundaries, used to name gap areas |
| `gap_blocks_dense` | 7,896 | Parts of dense blocks outside `coverage_300m` (Difference); `gap_pop = pop20 × gap_area / block_area` |
| `gap_zones` | 843 | Contiguous gap areas (Dissolve + Multipart to Singleparts), ranked by `gap_pop`, named by the NTA holding most of their gap population |

Residents of dense blocks outside 300 m: 2,564,774 (Brooklyn 1,040,800; Queens 899,180; Bronx 518,801; Staten Island 99,180; Manhattan 6,813). 165 zones with ≥ 1,000 residents hold 93.4 % of them. Gap population by NTA: `data/processed/gap_pop_by_nta.json`.

## Phase 4 – site selection (MCDA), 2026-12-05

1. `hex_grid_250m` (15,892): hexagons 250 m across (54,127 m²), Create Grid over the borough extent, kept where they intersect land; `hex_id` = row number.
2. Uncovered population per hexagon = (land − `coverage_300m`) ∩ hexagon ∩ blocks, areal weighting → `data/processed/hex_uncov_pop.json` (total 3,818,343, matches Phase 2).
3. Candidates: hexagon centroids on land and outside current coverage (10,365); nearest subway (Join by Nearest, straight-line distance) and NTA → `data/processed/mcda_inputs.json`.
4. `scripts/04_mcda_site_selection.py`: score = 0.6 × pop_300m / max + 0.4 × max(0, 1 − subway_dist / 800 m); greedy maximal-coverage selection of 20 sites ≥ 300 m apart → `data/processed/mcda/`.

| Layer | Features | Notes |
|-------|----------|-------|
| `hex_candidate_scores` | 10,365 | First-round score per candidate hexagon |
| `candidate_sites_top20` | 20 | Ranked sites, new_pop_300m, nearest subway, cum_new_pop |
| `candidate_sites_top20_300m` | 20 | 300 m catchments of the proposed sites |

Result: the 20 sites add 174,779 residents within 300 m (Brooklyn 9, Bronx 7, Queens 4).
Weight sensitivity (same script, other weights; identical hexagons out of 20 vs. base): 0.8/0.2 → 10/20, 201,133 residents; 0.5/0.5 → 16/20, 155,215; 1.0/0.0 → 3/20, 206,405. The borough mix stays similar (Brooklyn 8–11, Bronx 6–8, Queens 3–5).
Note: the MTA dataset includes Staten Island Railway stations, so the SIR corridor scores high on the subway criterion.
