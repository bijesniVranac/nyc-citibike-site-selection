# Where should New York add Citi Bike stations?

**20 new stations could bring Citi Bike to 175,000 more New Yorkers, most of them in the Bronx and southern Brooklyn.**

![Final map](output/nyc_citibike_gaps_web.png)

Print version: [`output/nyc_citibike_gaps_A3.pdf`](output/nyc_citibike_gaps_A3.pdf) (A3 landscape, 300 dpi).

**Interactive web map: https://bijesnivranac.github.io/nyc-citibike-site-selection/output/web/** (source: [`output/web/index.html`](output/web/index.html), one self-contained HTML file: MapLibre GL JS with an OpenFreeMap basemap and popups).

## 1. Problem

Citi Bike is New York City's bike-share system, with 2,411 stations inside the city. The project asks:

> Which densely populated areas of NYC have no Citi Bike station within 300 m (about a 4-minute walk), and where would new stations bring the most benefit?

Hypothesis at the start: the largest gaps are in the dense parts of the Bronx, Queens and eastern Brooklyn.

## 2. Data

| Dataset | Publisher | Used for |
|---|---|---|
| Citi Bike trip histories, September 2026 (4.98 M trips) | Lyft / Citi Bike NYC | Busiest stations and routes |
| Citi Bike GBFS `station_information` (live feed, 5 Dec 2026) | Lyft / Citi Bike NYC | Official station locations |
| 2020 Census blocks with population (TIGER/Line TABBLOCK20, `POP20`) | U.S. Census Bureau | Residents per block |
| Borough boundaries and 2020 Neighborhood Tabulation Areas (NTAs) | NYC Department of City Planning (NYC Open Data) | Shoreline, borough and neighborhood names |
| MTA Subway Stations (includes Staten Island Railway) | MTA (data.ny.gov) | Proximity-to-subway criterion |
| U.S. states, 1:20M cartographic boundaries | U.S. Census Bureau | Locator map |

Licences, URLs, download dates and a processing log are in [`data/raw/IZVORI.md`](data/raw/IZVORI.md). All layers are stored in a single GeoPackage, `data/processed/nyc_citibike.gpkg`. The analysis CRS is WGS 84 / UTM zone 18N (EPSG:32618, metres). The print map uses NAD83 / New York Long Island (EPSG:2263).

## 3. Methods

| Phase | What | Tools |
|---|---|---|
| 0. Preparation | Filter 37,984 NYC blocks from the state file. The total is 8,804,190 residents, which matches the official 2020 count. Clip blocks to the shoreline. Remove 109 New Jersey stations. Quality checks found 0 invalid geometries, 0 duplicates and 0 nulls. | Python (`scripts/01_download.py`), QGIS |
| 1. Trip analysis | Aggregate 4.98 M trips with DuckDB. Cleaning removes trips with no station and trips longer than 24 h, leaving 4,965,672. Join trips to GBFS stations. The trip files drop trailing zeros from station IDs (`5712.1` vs `5712.10`), so those IDs are repaired before the join, which then matches 99.6% of trips. Build straight origin–destination lines for the top 100 routes. | `scripts/02_trip_analysis.py`, QGIS |
| 2. Coverage | 300 m buffer around every station, dissolved and clipped to land. Population covered is estimated by **areal weighting**: if 40% of a block's area is covered, 40% of its residents are counted as covered. | Buffer, Dissolve, Clip, Intersection |
| 3. Gaps | Keep blocks denser than the citywide average of 11,261 residents/km². Subtract the coverage (Difference), merge the remaining parts into contiguous gap zones and name them by NTA. | Extract by Expression, Difference, Dissolve, Multipart to Singleparts |
| 4. Site selection (MCDA) | Build a 250 m hexagon grid. Candidates are the 10,365 hexagon centres outside the current coverage. Score = **0.6 × uncovered residents within 300 m (normalised) + 0.4 × subway proximity** (1 at the station, 0 at 800 m or more). A **greedy maximal-coverage** selection picks 20 sites at least 300 m apart: after each pick it removes the residents that site covers and re-scores the rest. | Create Grid, Join by Nearest, `scripts/04_mcda_site_selection.py` |
| 5. Outputs | A3 print map (PDF at 300 dpi and PNG) and a standalone web map. | QGIS Print Layout, `scripts/05_build_webmap.py` |

## 4. Results

**Trips (September 2026).** Of all trips, 61% start in Manhattan, 28% in Brooklyn, 7% in Queens and 3% in the Bronx. 81% of riders are members, 73% of trips are on e-bikes, and the median trip lasts 9.5 minutes. The busiest routes are short, about 780 m. For **17 of the top 20 routes, one end is within 200 m of a subway station** (for example Vernon Blvd–Jackson Av and Bedford Av). Citi Bike is used for the first and last mile to the subway, which is why subway proximity is one of the site criteria.

**Coverage.** 4,985,806 residents (**56.6%**) live within 300 m of a station.

| Borough | Residents | Covered | Not covered | Not covered and in a dense block |
|---|---:|---:|---:|---:|
| Brooklyn | 2,736,074 | 57.5% | 1,163,774 | **1,040,800** |
| Queens | 2,405,464 | 36.4% | **1,530,879** | 899,180 |
| Bronx | 1,472,654 | 57.9% | 619,310 | 518,801 |
| Staten Island | 495,747 | 0% | 495,747 | 99,180 |
| Manhattan | 1,694,220 | 99.5% | 8,643 | 6,813 |
| **NYC** | **8,804,159** | **56.6%** | **3,818,353** | **2,564,774** |

The hypothesis was only partly right. Queens has the most residents without a station. In dense neighborhoods, **Brooklyn** has the largest gap. The neighborhoods with the most residents in dense blocks without a station are Bensonhurst (103,188), Canarsie (80,982), Borough Park (80,100), Soundview–Bruckner (72,877) and Flushing (67,726).

**Proposed sites.** Together, the 20 sites bring **174,779** more residents within 300 m: 9 sites are in Brooklyn, 7 in the Bronx and 4 in Queens. The Bronx takes the top three places, because large housing complexes in Soundview and Parkchester put many residents within 300 m of a single site.

| # | Neighborhood | Borough | New residents within 300 m | Nearest subway |
|---:|---|---|---:|---|
| 1 | Soundview-Bruckner-Bronx River | Bronx | 13,976 | Elder Av (164 m) |
| 2 | Parkchester | Bronx | 14,675 | Parkchester (465 m) |
| 3 | Pelham Parkway-Van Nest | Bronx | 8,801 | Pelham Pkwy (76 m) |
| 4 | Brighton Beach | Brooklyn | 8,591 | Brighton Beach (63 m) |
| 5 | Allerton | Bronx | 7,801 | Allerton Av (25 m) |
| 6 | Borough Park | Brooklyn | 8,906 | 50 St (116 m) |
| 7 | Jamaica | Queens | 8,993 | 169 St (132 m) |
| 8 | Soundview-Bruckner-Bronx River | Bronx | 7,454 | St Lawrence Av (32 m) |
| 9 | Bensonhurst | Brooklyn | 7,999 | Bay Pkwy (94 m) |
| 10 | Flushing-Willets Point | Queens | 14,091 | Flushing-Main St (567 m) |

The full list is in `data/processed/mcda/top20_sites.csv`.

**Sensitivity to the weights.** The same 20 hexagons are not chosen every time. With weights of 0.5/0.5, 16 of the 20 hexagons stay the same. With 0.8/0.2, 10 stay the same, and with population only (1.0/0.0), 3 stay the same. The split between boroughs hardly changes (Brooklyn 8–11, Bronx 6–8, Queens 3–5). The gaps are a robust result, but the exact sites depend on how much weight the subway gets.

## 5. Limitations

- **Straight-line distance.** The 300 m buffers and subway distances ignore the street network, highways, rivers and rail yards. A network service area (for example with OSM streets) would be more realistic.
- **Population.** The data are from the 2020 Census and count residents only, not jobs or visitors. Areal weighting assumes people are spread evenly within each block.
- **Station snapshot.** Stations come from the GBFS feed on 5 December 2026. Trips are from September 2026 only, so seasonality is not captured.
- **Simple MCDA.** There are two criteria and their weights are a judgement call (see the sensitivity results). Street width, sidewalk space, curb regulations, demand, equity indicators and Citi Bike's own expansion plans are not modelled.
- **Staten Island Railway** stations are included as "subway", which raises scores along that corridor.
- **Neighbour approximation.** The population within 300 m of a candidate is approximated by its hexagon plus 70.4% of each of its 6 neighbours, which equals the area of a 300 m circle.

## 6. How it was made

The project was made in QGIS 3.44 LTR on Windows. **Claude** (Anthropic) worked as a mentor through the **QGIS MCP** connection: it ran analysis and styling steps live in my QGIS, wrote the Python scripts, explained the GIS concept behind every step, and checked the results.

What I did myself:
- Ran the download and analysis scripts (`01`, `02`) and checked their output.
- Repeated key steps by hand in QGIS after each phase:
  - counted stations per borough with *Count Points in Polygon*;
  - built OD lines with *Geometry by Expression*;
  - found subway stations without a nearby Citi Bike station with *Select by Location* (131 stations);
  - summed gap residents by neighborhood with *Point on Surface* and *Join Attributes by Location (Summary)*, avoiding double counting at boundaries;
  - re-weighted the MCDA in the *Field Calculator* to test sensitivity;
  - moved a borough label off the proposed sites with the *Move Label* tool before the final export.
- Reviewed and approved the plan and the final map against a cartographic checklist.

### Reproduce

```text
python scripts/01_download.py            # ~1.3 GB raw data
python -m pip install duckdb
python scripts/02_trip_analysis.py       # trip aggregates, ~5 s
# Phases 0, 2, 3 and the hexagon/candidate inputs of Phase 4: QGIS (see data/raw/IZVORI.md)
python scripts/04_mcda_site_selection.py # top 20 sites
python scripts/05_build_webmap.py        # output/web/index.html
```

The raw downloads (~1.3 GB) are not in this repository because they exceed GitHub's file limits. `scripts/01_download.py` downloads them again, and `data/raw/IZVORI.md` lists every source. All processed layers are included in `data/processed/nyc_citibike.gpkg`, so `nyc_citibike.qgz` opens without the raw files.

The GeoJSON files for the web map were exported from the GeoPackage with `ogr2ogr` (EPSG:4326, simplified by 2–10 m).

```text
nyc_citibike/
├── data/raw/            original downloads + IZVORI.md (sources, licences, processing log)
├── data/processed/      nyc_citibike.gpkg, trip aggregates, MCDA tables
├── scripts/             01–05 Python scripts, web map template
├── output/              A3 map (PDF, PNG), phase screenshots, web/index.html
└── nyc_citibike.qgz     QGIS project
```
