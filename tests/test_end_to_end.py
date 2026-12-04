"""The whole pipeline on the sample of real raw files, then the dashboard queries on its warehouse."""
import shutil
import sqlite3
from pathlib import Path

import pytest

import run_pipeline
from dashboard import queries as q

FIXTURES = Path(__file__).parent / "fixtures" / "raw"


@pytest.fixture
def built_warehouse(tmp_config, monkeypatch):
    shutil.copytree(FIXTURES, tmp_config.RAW_DIR)
    monkeypatch.setattr(tmp_config, "LOG_DIR", tmp_config.DATA_DIR / "logs")
    monkeypatch.setattr(tmp_config, "MIN_VALID_EVENTS", 50)
    assert run_pipeline.main(["--skip-extract", "--run-date", "2026-11-14"]) == 0
    return tmp_config.WAREHOUSE_PATH


def test_pipeline_accounts_for_every_row(built_warehouse):
    conn = sqlite3.connect(built_warehouse)
    loaded, quarantined, status = conn.execute(
        "SELECT events_loaded, events_quarantined, status FROM run_log").fetchone()
    assert status == "success"
    assert loaded == conn.execute("SELECT COUNT(*) FROM fact_earthquake").fetchone()[0]
    reasons = dict(conn.execute("SELECT test_id, reason FROM quarantine WHERE source = 'usgs'").fetchall())
    assert reasons["Q7"] == "probable duplicate of us70009ad8"          # found by profiling the real data
    assert reasons["Q5"] == "time outside the period"                   # after the run date passed in
    stops = conn.execute("SELECT COUNT(*) FROM data_test_results WHERE severity = 'stop' AND passed = 0").fetchone()
    assert stops == (0,)


def test_dashboard_queries_and_app(built_warehouse):
    conn = q.connect(built_warehouse)
    ev = q.earthquakes(conn, ["TR", "LB", "CY"], [4.0, 9.0], ("2016-11-14", "2026-11-14"))
    assert len(ev) > 0 and set(ev["country_code"]) <= {"TR", "LB", "CY"}
    towns = q.town_ranking(conn, ["TR"], [4.0, 9.0], ("2016-11-14", "2026-11-14"), 50, min_population=10_000)
    assert len(towns) > 0 and (towns["population"] >= 10_000).all()
    assert towns["earthquakes"].is_monotonic_decreasing
    near = q.events_near_place(conn, towns.iloc[0]["place_key"], [4.0, 9.0], ("2016-11-14", "2026-11-14"))
    assert len(near) == towns.iloc[0]["earthquakes"]            # the table agrees with the bar
    period, mags = ("2016-11-14", "2026-11-14"), [4.0, 9.0]
    mains = q.earthquakes(conn, ["TR", "LB", "CY"], mags, period, only_main=True)
    assert 0 < len(mains) <= len(ev) and (mains["is_mainshock"] == 1).all()
    seq = q.sequences(conn, ["TR", "LB", "CY"], mags, period, top=1000)
    assert seq["events"].sum() == len(ev) and len(seq) == len(mains)      # every earthquake in exactly one sequence
    one = q.sequence_events(conn, seq.iloc[0]["mainshock_id"])
    assert len(one) == seq.iloc[0]["events"] and one["is_mainshock"].sum() == 1
    reach = q.country_reach(conn, ["TR", "LB", "CY"], mags, period)
    assert (reach["from_abroad"] <= reach["reaching"]).all()
    rp = q.return_periods(conn, ["TR", "LB", "CY"], period, 4.0, 0)
    assert (rp["every_years"] > 0).all()

    from dashboard.app import create_app
    app = create_app(built_warehouse)
    assert app.layout is not None
    # run every callback once with the default filters: none may fail on a real warehouse
    callbacks = {k: v["callback"].__wrapped__ for k, v in app.callback_map.items()}
    cb = lambda output: next(f for k, f in callbacks.items() if k.strip(".").startswith(output))  # noqa: E731
    f = (["TR", "LB", "CY"], mags, *period)
    kpis, per_year, town_fig, docs = cb("kpis.")(*f, "main", 50, 10_000)
    assert len(kpis) == 4 and len(per_year.data) > 0
    map_fig, rows, title = cb("map.")(*f, "all", 50, None)                 # default: the most exposed town
    assert len(rows) == towns.iloc[0]["earthquakes"] and "within 50 km" in title
    assert len(cb("seq-bars.")(*f).data) == 2
    detail, seq_title = cb("seq-detail.")(None, *f)
    assert "aftershocks" in seq_title
    reach_fig, returns = cb("reach.")(*f, "all", 0)
    assert len(returns) == len(rp)


def test_alert_baseline_then_one_alert_per_new_earthquake(built_warehouse, tmp_path):
    import json
    from scripts import alert
    out = tmp_path / "alert.md"
    assert alert.main(["--out", str(out), "--db", str(built_warehouse)]) == 0
    assert not out.exists()                                              # first run: baseline only
    ids = json.loads(alert.state_path().read_text())
    assert ids, "the sample has earthquakes that reach a town"
    alert.state_path().write_text(json.dumps(ids[1:]))                   # one earthquake is "new"
    alert.main(["--out", str(out), "--db", str(built_warehouse)])
    assert out.exists() and ids[0] in out.read_text()
    out.unlink()
    alert.main(["--out", str(out), "--db", str(built_warehouse)])
    assert not out.exists()                                              # never alerted twice
