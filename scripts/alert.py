"""Daily alert: write a message when a newly loaded earthquake reaches one of our towns.

    python scripts/alert.py [--out alert.md]

Rule (BR-9): alert once for every earthquake not alerted before that
  - reaches Lebanon or Cyprus (a settlement within 50 km, business rule BR-8) with M >= 4.0, or
  - reaches Turkey with M >= 5.0.
The ids already alerted are kept in data/state/alerted.json. The first run only records what is
already in the warehouse (a baseline): history is not re-announced. The daily GitHub Actions run
opens an issue with the message when there is one. Exit code 0 in every case.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config  # noqa: E402

THRESHOLDS = {"LB": 4.0, "CY": 4.0, "TR": 5.0}


def state_path():
    return config.STATE_DIR / "alerted.json"


def candidates(conn) -> pd.DataFrame:
    rows = pd.read_sql(
        """SELECT r.event_id, r.reached_country, f.magnitude, f.event_time_utc, f.depth_km,
                  p.place_name AS nearest_place, f.distance_to_place_km, f.is_mainshock, f.mainshock_id
           FROM v_country_reach r JOIN fact_earthquake f USING (event_id)
           JOIN dim_place p ON p.place_key = f.place_key""", conn)
    rows = rows[rows["magnitude"] >= rows["reached_country"].map(THRESHOLDS).fillna(99)]
    towns = pd.read_sql(
        """SELECT x.event_id, pc.country_code AS reached_country, p.place_name, p.population, x.distance_km
           FROM fact_place_exposure x JOIN dim_place p USING (place_key)
           JOIN dim_country pc ON pc.country_key = p.country_key""", conn)
    biggest = (towns.sort_values("population", ascending=False)
               .drop_duplicates(["event_id", "reached_country"])
               .rename(columns={"place_name": "largest_town", "population": "town_population",
                                "distance_km": "town_km"}))
    return rows.merge(biggest, on=["event_id", "reached_country"], how="left", validate="one_to_one")


def message(new: pd.DataFrame) -> str:
    names = config.STUDY_COUNTRIES
    lines = [f"**{len(new)} new earthquake(s) reached our towns** (rule BR-9: M4+ within 50 km of a town in "
             "Lebanon or Cyprus, M5+ within 50 km of a town in Turkey).", "",
             "| Time (UTC) | Mag. | Reaches | Largest town within 50 km | Epicentre near | Main shock? |",
             "|---|---:|---|---|---|---|"]
    for r in new.sort_values("event_time_utc").itertuples():
        kind = "main shock" if r.is_mainshock else f"aftershock of `{r.mainshock_id}`"
        url = f"https://earthquake.usgs.gov/earthquakes/eventpage/{r.event_id}"
        lines.append(f"| [{r.event_time_utc[:16].replace('T', ' ')}]({url}) | {r.magnitude:.1f} | {names[r.reached_country]} | "
                     f"{r.largest_town} ({int(r.town_population):,} people, {r.town_km:.0f} km) | "
                     f"{r.nearest_place} ({r.distance_to_place_km:.0f} km) | {kind} |")
    lines += ["", "_Sent by the SeismicWatch daily pipeline (each time links to the USGS event page)._"]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="alert.md")
    ap.add_argument("--db", default=None)
    args = ap.parse_args(argv)
    conn = sqlite3.connect(args.db or config.WAREHOUSE_PATH)
    cand = candidates(conn)
    path = state_path()
    out = Path(args.out)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(sorted(set(cand["event_id"]))))
        print(f"baseline: {cand['event_id'].nunique()} earthquakes already in the warehouse, no alert")
        out.unlink(missing_ok=True)
        return 0
    seen = set(json.loads(path.read_text()))
    new = cand[~cand["event_id"].isin(seen)]
    if new.empty:
        print("no new earthquake reached our towns")
        out.unlink(missing_ok=True)
        return 0
    out.write_text(message(new), encoding="utf-8")
    path.write_text(json.dumps(sorted(seen | set(new["event_id"]))))
    print(f"alert: {new['event_id'].nunique()} new earthquake(s), message in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
