"""
05_build_webmap.py - Build the standalone web map (output/web/index.html).

The GeoJSON layers in output/web/data/ are exported from the GeoPackage with
ogr2ogr (EPSG:4326, simplified; commands in README). This script inlines them
into scripts/webmap_template.html so the result is ONE self-contained HTML file
(MapLibre GL JS + OpenFreeMap basemap are loaded from the web).

Run from the project root:
    python scripts\\05_build_webmap.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "output" / "web"
LAYERS = {  # key used in the HTML -> GeoJSON file
    "coverage": "coverage_300m",
    "gaps": "gap_blocks_dense",
    "boroughs": "boroughs",
    "stations": "stations",
    "subway": "subway",
    "reach": "sites_top20_300m",
    "sites": "sites_top20",
}

data = {k: json.loads((WEB / "data" / f"{v}.geojson").read_text(encoding="utf-8"))
        for k, v in LAYERS.items()}
for k, v in data.items():
    v.pop("name", None)  # drop GDAL's layer name to save bytes
    print(f"{k:10s} {len(v['features']):>6,} features")

template = (ROOT / "scripts" / "webmap_template.html").read_text(encoding="utf-8")
html = template.replace("__DATA__", json.dumps(data, separators=(",", ":")))
out = WEB / "index.html"
out.write_text(html, encoding="utf-8")
print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size / 1e6:.1f} MB)")
