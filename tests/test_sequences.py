"""BR-7 (main shocks and aftershocks) on its edges, and the warehouse migration."""
import sqlite3

import pandas as pd
import pytest

from src.load import warehouse as wh
from src.transform.geo import haversine_km
from src.transform.sequences import decluster, sequences, window_days, window_km

T0 = pd.Timestamp("2023-02-06 01:17", tz="UTC")


def ev(rows):
    return pd.DataFrame(rows, columns=["event_id", "event_time_utc", "magnitude", "latitude", "longitude"])


def test_window_sizes_grow_with_magnitude():
    assert window_km(5.0) == pytest.approx(40.0, rel=0.01)          # 10 ** (0.1238 * 5 + 0.983)
    assert window_days(5.0) == pytest.approx(143.7, rel=0.01)       # 10 ** (0.5409 * 5 - 0.547)
    assert window_days(7.8) == pytest.approx(976, rel=0.01)         # the M >= 6.5 formula
    assert window_km(4.0) < window_km(6.0) < window_km(7.8)


def test_aftershock_inside_the_window_is_claimed_outside_is_not():
    near = 38.0 + 20 / 111.0                                         # 20 km north
    far = 38.0 + 60 / 111.0                                          # 60 km north: outside L(5.0) = 40 km
    flags = decluster(ev([
        ["main", T0, 5.0, 38.0, 37.0],
        ["after", T0 + pd.Timedelta(days=10), 4.2, near, 37.0],
        ["too_far", T0 + pd.Timedelta(days=10), 4.2, far, 37.0],
        ["too_late", T0 + pd.Timedelta(days=150), 4.2, near, 37.0],       # after T(5.0) = 144 days
        ["before", T0 - pd.Timedelta(days=1), 4.1, near, 37.0],            # before the main shock
    ])).set_index("event_id")
    assert flags.loc["after", "mainshock_id"] == "main" and not flags.loc["after", "is_mainshock"]
    assert flags.loc["too_far", "is_mainshock"] and flags.loc["too_late", "is_mainshock"]
    assert flags.loc["before", "is_mainshock"]                       # only events after a main shock are claimed
    assert flags.loc["after", "days_after_mainshock"] == pytest.approx(10)
    assert flags.loc["after", "km_from_mainshock"] == pytest.approx(haversine_km(38.0, 37.0, near, 37.0), abs=0.1)


def test_largest_event_is_processed_first_and_row_order_does_not_matter():
    rows = [["foreshock", T0 - pd.Timedelta(hours=9), 4.5, 37.3, 37.1],
            ["big", T0, 7.8, 37.2, 37.0],
            ["a1", T0 + pd.Timedelta(hours=1), 6.7, 37.1, 36.9],
            ["a2", T0 + pd.Timedelta(days=30), 4.4, 37.5, 37.4]]
    one = decluster(ev(rows)).set_index("event_id")["mainshock_id"]
    two = decluster(ev(rows[::-1])).set_index("event_id")["mainshock_id"]
    assert one.to_dict() == two.to_dict()
    assert one["a1"] == "big" and one["a2"] == "big"                  # the 6.7 is an aftershock of the 7.8
    assert one["foreshock"] == "foreshock"                            # earlier events start their own sequence


def test_sequence_table_counts():
    events = ev([["m", T0, 6.0, 38.0, 38.0], ["x", T0 + pd.Timedelta(days=2), 5.1, 38.1, 38.0],
                 ["y", T0 + pd.Timedelta(days=5), 4.3, 38.0, 38.1]])
    flags = decluster(events)
    events["nearest_place"], events["country_code"] = "Malatya", "TR"
    seq = sequences(events, flags).set_index("mainshock_id")
    assert seq.loc["m", "events"] == 3 and seq.loc["m", "aftershocks"] == 2
    assert seq.loc["m", "aftershocks_m5_plus"] == 1 and seq.loc["m", "largest_aftershock"] == 5.1
    assert seq.loc["m", "duration_days"] == pytest.approx(5.0)


def test_old_warehouse_is_migrated(tmp_path):
    db = tmp_path / "old.db"
    with sqlite3.connect(db) as c:
        c.execute("CREATE TABLE fact_earthquake (event_id TEXT PRIMARY KEY, magnitude REAL)")
        c.execute("CREATE TABLE run_log (run_id TEXT PRIMARY KEY, started_at TEXT NOT NULL, status TEXT NOT NULL)")
        c.execute("INSERT INTO run_log VALUES ('r1', '2026-11-26', 'success')")
    conn = wh.connect(db)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(fact_earthquake)")}
    assert "mainshock_id" in cols                                    # rebuilt with the new columns
    assert conn.execute("SELECT COUNT(*) FROM run_log").fetchone() == (1,)    # the run history is kept
