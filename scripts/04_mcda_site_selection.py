"""
04_mcda_site_selection.py - Phase 4: rank candidate Citi Bike station sites.

Inputs (written from QGIS, see data/raw/IZVORI.md, Phase 4):
  data/processed/hex_uncov_pop.json  uncovered 2020 population per 250 m hexagon
  data/processed/mcda_inputs.json    candidate hex centroids (outside current 300 m
                                     coverage, on land) with nearest subway + NTA
Outputs:
  data/processed/mcda/candidate_scores.csv   every candidate, first-round score
  data/processed/mcda/top20_sites.csv        greedy top 20 sites

Method (simple multi-criteria decision analysis, MCDA)
  pop_300m   uncovered residents within 300 m of the candidate. A 300 m circle
             (0.283 km²) is approximated by the candidate hexagon (weight 1) plus its
             6 neighbours (weight w = (circle area - hex area) / (6 * hex area)).
  subway     linear decay with distance to the nearest subway station:
             1 at 0 m, 0 at >= 800 m (about a 10-minute walk).
  score      0.6 * pop_300m / max(pop_300m) + 0.4 * subway

Greedy maximal-coverage selection: pick the best site, remove the population it
now covers, drop candidates within 300 m of it, re-score, repeat 20 times. This
avoids picking 20 neighbouring hexagons in the same dense block.
"""

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = PROC / "mcda"

W_POP, W_SUBWAY = 0.6, 0.4
SUBWAY_MAX_M = 800
RADIUS_M = 300
HEX_AREA_M2 = 54_127          # hexagon 250 m across (flat to flat)
HEX_SPACING_M = 250
N_SITES = 20


def main() -> None:
    pop = {int(k): v for k, v in json.loads((PROC / "hex_uncov_pop.json").read_text()).items()}
    data = json.loads((PROC / "mcda_inputs.json").read_text())
    cand = {int(k): v for k, v in data["cand"].items()}   # x, y, subway, dist, boro, nta
    cent = {int(k): v for k, v in data["centroids"].items()}

    w_n = (math.pi * RADIUS_M ** 2 - HEX_AREA_M2) / (6 * HEX_AREA_M2)
    print(f"neighbour weight w = {w_n:.3f}")

    # neighbours: centroids exactly one hex spacing apart (grid cells, 5 m tolerance)
    cell = {}
    for hid, (x, y) in cent.items():
        cell.setdefault((int(x // 300), int(y // 300)), []).append(hid)
    def neighbours(hid):
        x, y = cent[hid]
        cx, cy = int(x // 300), int(y // 300)
        res = [(hid, 1.0)]
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for o in cell.get((cx + i, cy + j), []):
                    if o != hid and abs(math.dist(cent[o], (x, y)) - HEX_SPACING_M) < 5:
                        res.append((o, w_n))
        return res
    nb = {hid: neighbours(hid) for hid in cand}

    remaining = dict(pop)
    catch = lambda h: sum(remaining.get(o, 0) * w for o, w in nb[h])
    subway = lambda h: max(0.0, 1 - cand[h][3] / SUBWAY_MAX_M)

    pop0 = {h: catch(h) for h in cand}
    max_pop = max(pop0.values())
    score = lambda h, p: W_POP * p / max_pop + W_SUBWAY * subway(h)
    print(f"candidates {len(cand):,}; max uncovered pop within 300 m = {max_pop:,.0f}")

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "candidate_scores.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["hex_id", "x", "y", "pop_300m", "subway_dist_m", "subway_score", "score"])
        for h in cand:
            wr.writerow([h, round(cand[h][0], 1), round(cand[h][1], 1), round(pop0[h], 1),
                         round(cand[h][3], 1), round(subway(h), 4), round(score(h, pop0[h]), 4)])

    available = set(cand)
    picks, cum = [], 0.0
    for rank in range(1, N_SITES + 1):
        best = max(available, key=lambda h: score(h, catch(h)))
        p = catch(best)
        s = score(best, p)
        cum += p
        x, y, sub, dist, boro, nta = cand[best]
        picks.append([rank, best, round(x, 1), round(y, 1), boro, nta, round(p),
                      sub, round(dist), round(subway(best), 3), round(s, 3), round(cum)])
        for o, w in nb[best]:                       # population now covered
            remaining[o] = remaining.get(o, 0) * (1 - w)
        available = {h for h in available if math.dist(cand[h][:2], (x, y)) > RADIUS_M}

    with open(OUT / "top20_sites.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["rank", "hex_id", "x", "y", "boroname", "neighborhood", "new_pop_300m",
                     "nearest_subway", "subway_dist_m", "subway_score", "score", "cum_new_pop"])
        wr.writerows(picks)

    print("\nrank  new pop  subway (m)  score  neighbourhood")
    for r in picks:
        print(f"{r[0]:>4} {r[6]:>8,} {r[8]:>6} {r[7][:22]:22s} {r[10]:.3f}  {r[5]} ({r[4]})")
    print(f"\nTop {N_SITES} sites would bring {cum:,.0f} more residents within 300 m.")


if __name__ == "__main__":
    main()
