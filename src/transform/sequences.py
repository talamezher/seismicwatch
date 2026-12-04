"""BR-7. Main shocks and aftershocks: how often, counted as independent earthquakes.

One large earthquake is followed by hundreds of smaller ones on the same fault. Counting
every row of the catalogue answers "how many tremors", not "how many earthquakes": the
Kahramanmaraş sequence of February 2023 alone gives Turkey more M4+ rows than four ordinary
years. Seismologists separate the two with "declustering"; we use the classic method of
Gardner and Knopoff (1974), with the window formulas fitted by van Stiphout, Zhuang and
Marsan (2012, CORSSA):

    distance window  L(M) = 10 ** (0.1238 * M + 0.983)            km
    time window      T(M) = 10 ** (0.032 * M + 2.7389)            days, if M >= 6.5
                     T(M) = 10 ** (0.5409 * M - 0.547)            days, otherwise

Rule: take the earthquakes from the largest magnitude down (ties: earliest first, then
smallest id, so the result never depends on row order). An earthquake that no earlier main
shock has claimed becomes a main shock; it then claims every unclaimed earthquake that
happens after it, within T(M) days and L(M) km. A claimed earthquake is an aftershock of the
main shock that claimed it. Like every rule here, it does not read the clock.
"""
import numpy as np
import pandas as pd

from src.transform.geo import haversine_km


def window_km(magnitude):
    return 10 ** (0.1238 * np.asarray(magnitude, float) + 0.983)


def window_days(magnitude):
    m = np.asarray(magnitude, float)
    return np.where(m >= 6.5, 10 ** (0.032 * m + 2.7389), 10 ** (0.5409 * m - 0.547))


def decluster(events: pd.DataFrame) -> pd.DataFrame:
    """events: event_id, event_time_utc, magnitude, latitude, longitude.
    Returns one row per event: event_id, mainshock_id, is_mainshock, days_after_mainshock,
    km_from_mainshock."""
    e = events[["event_id", "event_time_utc", "magnitude", "latitude", "longitude"]].copy()
    e["event_id"] = e["event_id"].astype(str)
    order = e.sort_values(["magnitude", "event_time_utc", "event_id"],
                          ascending=[False, True, True]).index
    t = e["event_time_utc"].astype("int64").to_numpy() / 86_400e9          # days
    lat, lon = e["latitude"].to_numpy(float), e["longitude"].to_numpy(float)
    mag = e["magnitude"].to_numpy(float)
    ids = e["event_id"].to_numpy()
    pos = {idx: k for k, idx in enumerate(e.index)}
    main = np.full(len(e), None, dtype=object)
    for idx in order:
        i = pos[idx]
        if main[i] is not None:
            continue                                 # already an aftershock of a larger event
        main[i] = ids[i]
        free = main == None                          # noqa: E711 (element-wise on an object array)
        dt = t - t[i]
        cand = free & (dt >= 0) & (dt <= window_days(mag[i]))
        if cand.any():
            d = haversine_km(lat[i], lon[i], lat[cand], lon[cand])
            hit = np.flatnonzero(cand)[d <= window_km(mag[i])]
            main[hit] = ids[i]
    out = pd.DataFrame({"event_id": ids, "mainshock_id": main}, index=e.index)
    out["is_mainshock"] = out["event_id"] == out["mainshock_id"]
    ms = e.set_index("event_id")
    m_time = out["mainshock_id"].map(ms["event_time_utc"])
    out["days_after_mainshock"] = ((e["event_time_utc"] - m_time).dt.total_seconds() / 86_400).round(3)
    out["km_from_mainshock"] = haversine_km(out["mainshock_id"].map(ms["latitude"]),
                                            out["mainshock_id"].map(ms["longitude"]),
                                            e["latitude"], e["longitude"]).round(1)
    return out.reset_index(drop=True)


def sequences(events: pd.DataFrame, flags: pd.DataFrame) -> pd.DataFrame:
    """One row per sequence (a main shock and its aftershocks), for dim_sequence."""
    e = events.merge(flags[["event_id", "mainshock_id", "is_mainshock"]], on="event_id", how="left",
                     validate="one_to_one")
    g = e.groupby("mainshock_id")
    main = e[e["is_mainshock"]].set_index("event_id")
    seq = pd.DataFrame({
        "events": g.size(),
        "aftershocks": g.size() - 1,
        "aftershocks_m5_plus": g.apply(lambda d: int(((d["magnitude"] >= 5) & ~d["is_mainshock"]).sum()),
                                       include_groups=False),
        "largest_aftershock": g.apply(lambda d: d.loc[~d["is_mainshock"], "magnitude"].max(), include_groups=False),
        "last_event_utc": g["event_time_utc"].max(),
    })
    seq = seq.join(main[["event_time_utc", "magnitude", "nearest_place", "country_code"]], how="left")
    seq["duration_days"] = ((seq["last_event_utc"] - seq["event_time_utc"]).dt.total_seconds() / 86_400).round(1)
    seq["window_days"] = window_days(seq["magnitude"]).round(1)
    seq["window_km"] = window_km(seq["magnitude"]).round(1)
    return seq.reset_index(names="mainshock_id")
