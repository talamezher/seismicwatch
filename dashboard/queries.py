"""SQL the dashboard runs against the warehouse. Kept apart from the layout so it can be tested."""
import sqlite3
from pathlib import Path

import pandas as pd

from src import config


def connect(db_path=None):
    path = Path(db_path or config.WAREHOUSE_PATH)
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run `python run_pipeline.py` first")
    return sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)   # the dashboard only reads


def _in(values):
    return ",".join("?" * len(values))


def _where(mag_range, date_range, alias="", only_main=False):
    a = f"{alias}." if alias else ""
    clauses = [f"{a}magnitude BETWEEN ? AND ?", f"substr({a}event_time_utc, 1, 10) BETWEEN ? AND ?"]
    if only_main:
        clauses.append(f"{a}is_mainshock = 1")
    return clauses, [mag_range[0], mag_range[1], date_range[0], date_range[1]]


def earthquakes(conn, countries, mag_range, date_range, only_main=False):
    clauses, params = _where(mag_range, date_range, only_main=only_main)
    clauses.append(f"country_code IN ({_in(countries)})")
    sql = f"SELECT * FROM v_earthquakes WHERE {' AND '.join(clauses)} ORDER BY event_time_utc"
    df = pd.read_sql(sql, conn, params=params + list(countries))
    df["event_time_utc"] = pd.to_datetime(df["event_time_utc"])
    return df


def town_ranking(conn, countries, mag_range, date_range, radius_km=50, top=15, min_population=0, only_main=False):
    """Settlements of the selected countries ranked by the number of M4+ earthquakes within the radius."""
    clauses, params = _where(mag_range, date_range, only_main=only_main)
    clauses += [f"place_country IN ({_in(countries)})", "population >= ?"]
    params += list(countries) + [int(min_population)]
    if radius_km == 25:
        clauses.append("within_25km = 1")
    sql = f"""
        SELECT place_key, place_name, place_country, population, place_lat, place_lon,
               COUNT(*) AS earthquakes, MAX(magnitude) AS max_magnitude, MIN(distance_km) AS closest_km,
               SUM(magnitude >= 5) AS m5_plus
        FROM v_place_exposure
        WHERE {' AND '.join(clauses)}
        GROUP BY place_key
        ORDER BY earthquakes DESC, population DESC
        LIMIT ?"""
    return pd.read_sql(sql, conn, params=params + [top])


def events_near_place(conn, place_key, mag_range, date_range, radius_km=50, only_main=False):
    clauses, params = _where(mag_range, date_range, alias="f", only_main=only_main)
    clauses.append("x.place_key = ?")
    params.append(int(place_key))
    if radius_km == 25:
        clauses.append("x.within_25km = 1")
    sql = f"""
        SELECT f.event_id, replace(substr(f.event_time_utc, 1, 16), 'T', ' ') AS time_utc, f.magnitude,
               round(f.depth_km, 1) AS depth_km, round(x.distance_km, 1) AS distance_km,
               p.place_name AS epicentre_town,
               CASE f.is_mainshock WHEN 1 THEN 'main shock' ELSE 'aftershock' END AS kind,
               f.is_documented, f.wiki_deaths
        FROM fact_place_exposure x JOIN fact_earthquake f USING (event_id)
        JOIN dim_place p ON p.place_key = f.place_key
        WHERE {' AND '.join(clauses)}
        ORDER BY f.magnitude DESC, f.event_time_utc"""
    return pd.read_sql(sql, conn, params=params)


def documented(conn, countries, mag_range, date_range):
    """Earthquakes matched to the Wikipedia list (business rule BR-4)."""
    clauses, params = _where(mag_range, date_range)
    clauses += ["is_documented = 1", f"country_code IN ({_in(countries)})"]
    sql = f"""SELECT full_date AS date_utc, magnitude, nearest_place, country_code, wiki_place, wiki_deaths
              FROM v_earthquakes WHERE {' AND '.join(clauses)} ORDER BY event_time_utc"""
    return pd.read_sql(sql, conn, params=params + list(countries))


def sequences(conn, countries, mag_range, date_range, top=12):
    """Largest sequences (BR-7) whose main shock is in the selected countries and filters."""
    sql = f"""SELECT mainshock_id, substr(mainshock_time_utc, 1, 10) AS date_utc, mainshock_magnitude,
                     nearest_place, country_code, events, aftershocks, aftershocks_m5_plus,
                     largest_aftershock, duration_days
              FROM v_sequences
              WHERE country_code IN ({_in(countries)}) AND mainshock_magnitude BETWEEN ? AND ?
                AND substr(mainshock_time_utc, 1, 10) BETWEEN ? AND ?
              ORDER BY events DESC, mainshock_magnitude DESC LIMIT ?"""
    return pd.read_sql(sql, conn, params=list(countries) + [mag_range[0], mag_range[1], date_range[0],
                                                             date_range[1], top])


def sequence_events(conn, mainshock_id):
    return pd.read_sql("""SELECT event_id, event_time_utc, magnitude, days_after_mainshock, km_from_mainshock,
                                 is_mainshock, nearest_place, country_code
                          FROM v_earthquakes WHERE mainshock_id = ? ORDER BY event_time_utc""",
                       conn, params=[mainshock_id])


def country_reach(conn, countries, mag_range, date_range, only_main=False):
    """BR-8: per country, earthquakes centred in it (BR-1) versus earthquakes reaching its towns."""
    clauses, params = _where(mag_range, date_range, only_main=only_main)
    clauses.append(f"country_code IN ({_in(countries)})")
    centred = pd.read_sql(f"SELECT country_code, COUNT(*) AS centred FROM v_earthquakes "
                          f"WHERE {' AND '.join(clauses)} GROUP BY country_code", conn,
                          params=params + list(countries))
    clauses, params = _where(mag_range, date_range, alias="f", only_main=only_main)
    clauses.append(f"r.reached_country IN ({_in(countries)})")
    reach = pd.read_sql(f"""SELECT r.reached_country AS country_code, COUNT(*) AS reaching,
                                   SUM(r.epicentre_country != r.reached_country) AS from_abroad
                            FROM v_country_reach r JOIN fact_earthquake f USING (event_id)
                            WHERE {' AND '.join(clauses)} GROUP BY r.reached_country""", conn,
                        params=params + list(countries))
    out = pd.DataFrame({"country_code": list(countries)})
    return out.merge(centred, how="left").merge(reach, how="left").fillna(0)


def return_periods(conn, countries, date_range, min_magnitude=5.0, min_population=10_000, top=15):
    """Towns ranked by how often an independent earthquake of at least min_magnitude strikes within 50 km."""
    years = (pd.Timestamp(date_range[1]) - pd.Timestamp(date_range[0])).days / 365.25
    sql = f"""SELECT place_name, place_country, population, COUNT(*) AS mainshocks, MAX(magnitude) AS strongest,
                     MIN(distance_km) AS closest_km
              FROM v_place_exposure
              WHERE is_mainshock = 1 AND magnitude >= ? AND substr(event_time_utc, 1, 10) BETWEEN ? AND ?
                AND place_country IN ({_in(countries)}) AND population >= ?
              GROUP BY place_key ORDER BY mainshocks DESC, population DESC LIMIT ?"""
    df = pd.read_sql(sql, conn, params=[min_magnitude, date_range[0], date_range[1], *countries,
                                        int(min_population), top])
    df["every_years"] = (years / df["mainshocks"]).round(1)
    return df


def last_run(conn):
    row = pd.read_sql("SELECT run_id, finished_at, mode, status, events_loaded, events_quarantined "
                      "FROM run_log WHERE status = 'success' ORDER BY run_id DESC LIMIT 1", conn)
    return row.iloc[0].to_dict() if len(row) else None


def run_count(conn):
    return int(conn.execute("SELECT COUNT(*) FROM run_log WHERE status = 'success'").fetchone()[0])


def bounds(conn):
    r = conn.execute("SELECT MIN(magnitude), MAX(magnitude), MIN(substr(event_time_utc,1,10)), "
                     "MAX(substr(event_time_utc,1,10)) FROM fact_earthquake").fetchone()
    return {"mag_min": r[0], "mag_max": r[1], "date_min": r[2], "date_max": r[3]}
