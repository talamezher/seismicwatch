"""SeismicWatch dashboard (Dash). Reads only the warehouse.

    python dashboard/app.py          then open http://127.0.0.1:8050

Three tabs: "Where and how often", "Sequences" (main shocks and their aftershocks, BR-7) and
"Who feels it" (earthquakes reaching each country's towns, BR-8, and return periods).
Callbacks:
  1. filters + count mode   -> headline numbers, yearly chart, documented earthquakes, town ranking
  2. filters + clicked town -> map with the town's circle, and the town's earthquakes
  3. filters                -> largest sequences
  4. clicked sequence       -> that sequence's aftershocks over time
  5. filters + count mode   -> country reach and town return periods
The map outlines are served from dashboard/assets/topojson, so the app needs no CDN.
"""
import math
import sys
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dash import Dash, Input, Output, dash_table, dcc, html, no_update
from dash.dash_table.Format import Format, Group

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dashboard import queries as q      # noqa: E402
from src import config                  # noqa: E402

COUNTRY_COLORS = {"TR": "#c2410c", "LB": "#0f766e", "CY": "#ca8a04"}
AFTERSHOCK_COLORS = {"TR": "#f6b896", "LB": "#8fd3c8", "CY": "#ecd27f"}   # same hues, lighter
COUNTRY_NAMES = config.STUDY_COUNTRIES
GRAPH_CONFIG = {"displaylogo": False, "topojsonURL": "/assets/topojson/"}
MAP_RANGE = {"lat": [32.3, 42.7], "lon": [25.3, 45.2]}
FONT = "Segoe UI, Helvetica, Arial, sans-serif"
TABLE_CELL = {"fontFamily": FONT, "fontSize": 12.5, "padding": "4px", "maxWidth": 230, "overflow": "hidden",
              "textOverflow": "ellipsis"}
SEISMOGRAM = ("M0 20 L60 20 L70 17 L78 24 L86 12 L94 30 L100 6 L108 36 L116 2 L124 38 L132 9 L140 31 "
              "L148 14 L156 26 L164 18 L172 22 L180 19 L240 20 L250 18 L258 23 L266 16 L274 21 L282 20 L400 20")


def circle(lat, lon, radius_km, n=72):
    """Points of a circle on the map (equirectangular approximation, fine at 50 km)."""
    t = np.linspace(0, 2 * math.pi, n)
    dlat = radius_km / 111.0 * np.sin(t)
    dlon = radius_km / (111.0 * math.cos(math.radians(lat))) * np.cos(t)
    return lat + dlat, lon + dlon


def kpi(label, value, note=""):
    return html.Div(className="kpi", children=[html.Div(value, className="kpi-value"),
                                               html.Div(label, className="kpi-label"),
                                               html.Div(note, className="kpi-note")])


def empty_figure(text, height=360):
    fig = go.Figure()
    fig.add_annotation(text=text, showarrow=False, font={"size": 14, "color": "#666"})
    fig.update_layout(xaxis_visible=False, yaxis_visible=False, template="plotly_white", height=height)
    return fig


NUMERIC = {"population", "wiki_deaths", "mainshocks"}


def table(id_, columns, page_size=10):
    cols = [{"name": n, "id": i, "type": "numeric", "format": Format().group(Group.yes)} if i in NUMERIC
            else {"name": n, "id": i} for i, n in columns]
    return dash_table.DataTable(id=id_, columns=cols, page_size=page_size,
                                sort_action="native", style_table={"overflowX": "auto"}, style_cell=TABLE_CELL,
                                style_header={"fontWeight": 600, "backgroundColor": "#f1f3f5"})


def create_app(db_path=None):
    with closing(q.connect(db_path)) as conn:
        b = q.bounds(conn)
        run = q.last_run(conn)
        runs = q.run_count(conn)
    mag_max = math.ceil((b["mag_max"] or 8) * 10) / 10
    default_end = min(b["date_max"], config.STUDY_END) if b["date_max"] else config.STUDY_END

    def read(fn, *args, **kw):
        with closing(q.connect(db_path)) as conn:
            return fn(conn, *args, **kw)

    app = Dash(__name__, title="SeismicWatch")
    controls = html.Div(className="controls", children=[
        html.Div([html.Label("Countries"),
                  dcc.Checklist(id="countries", value=list(COUNTRY_NAMES), inline=True,
                                options=[{"label": f" {n}", "value": c} for c, n in COUNTRY_NAMES.items()])]),
        html.Div([html.Label("Magnitude"),
                  dcc.RangeSlider(id="magnitude", min=4.0, max=mag_max, step=0.1, value=[4.0, mag_max],
                                  marks={m: f"{m:.0f}" for m in range(4, int(mag_max) + 1)},
                                  tooltip={"placement": "bottom"})], className="grow"),
        html.Div([html.Label("Period (UTC)"),
                  dcc.DatePickerRange(id="period", min_date_allowed=config.STUDY_START, max_date_allowed=b["date_max"],
                                      start_date=config.STUDY_START, end_date=default_end,
                                      display_format="D MMM YYYY")]),
        html.Div([html.Label("Count"),
                  dcc.RadioItems(id="count-mode", value="all", inline=True,
                                 options=[{"label": " every earthquake", "value": "all"},
                                          {"label": " main shocks only", "value": "main"}])]),
        html.Div([html.Label("Town radius"),
                  dcc.RadioItems(id="radius", value=50, inline=True,
                                 options=[{"label": " 25 km", "value": 25}, {"label": " 50 km", "value": 50}])]),
        html.Div([html.Label("Towns ranked"),
                  dcc.RadioItems(id="min-pop", value=10_000, inline=True,
                                 options=[{"label": " all", "value": 0}, {"label": " 10k+", "value": 10_000},
                                          {"label": " 100k+", "value": 100_000}])]),
    ])
    tab_overview = html.Div([
        html.Div(id="kpis", className="kpis"),
        html.Div(className="row", children=[
            html.Div(className="card wide", children=[
                html.H3("Where the earthquakes struck"),
                html.P("Each dot is one earthquake, sized and coloured by magnitude. The circle is the town picked in the ranking below (the most exposed one until another is clicked).", className="hint"),
                dcc.Graph(id="map", config=GRAPH_CONFIG)]),
            html.Div(className="card", children=[
                html.H3("Earthquakes per year"),
                html.P("Dark: main shocks. Light: aftershocks (BR-7).", className="hint"),
                dcc.Graph(id="per-year", config=GRAPH_CONFIG),
                html.H3("Documented major earthquakes", style={"marginTop": "6px"}),
                html.P("USGS events matched to Wikipedia's list (same day +/- 1, magnitude +/- 0.3).",
                       className="hint"),
                table("documented", [("date_utc", "Date (UTC)"), ("magnitude", "Mag."),
                                     ("nearest_place", "Nearest town"), ("wiki_place", "Wikipedia"),
                                     ("wiki_deaths", "Deaths")], 6)]),
        ]),
        html.Div(className="row two", children=[
            html.Div(className="card", children=[
                html.H3("Most exposed towns"),
                html.P("Settlements with the most M4+ earthquakes within the radius (GeoNames population). "
                       "Click a bar to see the town on the map.", className="hint"),
                dcc.Graph(id="towns", config=GRAPH_CONFIG)]),
            html.Div(className="card", children=[
                html.H3(id="town-title", children="Earthquakes near the selected town"),
                table("town-events", [("time_utc", "Time (UTC)"), ("magnitude", "Mag."), ("depth_km", "Depth (km)"),
                                      ("distance_km", "Distance (km)"), ("kind", "Main shock?"),
                                      ("epicentre_town", "Nearest town to the epicentre"),
                                      ("is_documented", "On Wikipedia"), ("wiki_deaths", "Deaths")])]),
        ]),
    ])
    tab_sequences = html.Div(className="row two", children=[
        html.Div(className="card", children=[
            html.H3("Largest sequences"),
            html.P("A main shock and the aftershocks it claims within its Gardner-Knopoff window (BR-7). "
                   "Click a bar to see the sequence unfold.", className="hint"),
            dcc.Graph(id="seq-bars", config=GRAPH_CONFIG)]),
        html.Div(className="card", children=[
            html.H3(id="seq-title", children="A sequence over time"),
            html.P("Each dot is an earthquake of the sequence; the line counts them. Aftershocks crowd the first "
                   "days and thin out (Omori's law).", className="hint"),
            dcc.Graph(id="seq-detail", config=GRAPH_CONFIG)]),
    ])
    tab_reach = html.Div(className="row two", children=[
        html.Div(className="card", children=[
            html.H3("Centred in the country, or reaching its towns"),
            html.P("Centred: the nearest town is in the country (BR-1). Reaching: at least one of its towns is "
                   "within 50 km (BR-8), wherever the epicentre is.", className="hint"),
            dcc.Graph(id="reach", config=GRAPH_CONFIG)]),
        html.Div(className="card", children=[
            html.H3("How often a strong earthquake strikes near a town"),
            html.P("Independent M5+ earthquakes (main shocks) within 50 km over the period, and the average "
                   "time between two of them.", className="hint"),
            table("returns", [("place_name", "Town"), ("place_country", "Country"), ("population", "Population"),
                              ("mainshocks", "M5+ main shocks"), ("every_years", "One every (years)"),
                              ("strongest", "Strongest"), ("closest_km", "Closest (km)")], 12)]),
    ])
    app.layout = html.Div(className="page", children=[
        html.Header(className="hero", children=[
            html.Div(className="hero-text", children=[
                html.H1("SeismicWatch"),
                html.P("Earthquakes of magnitude 4.0 or more around Lebanon, Turkey and Cyprus since 14 November 2016: "
                       "how often, where, and which towns are closest.", className="question"),
                html.P(f"Warehouse loaded by run {run['run_id']} ({run['mode']}, {run['finished_at']} UTC): "
                       f"{run['events_loaded']:,} earthquakes, {run['events_quarantined']:,} set aside; "
                       f"{runs} successful runs so far." if run else "No successful run yet.",
                       className="freshness")]),
            html.Div(className="hero-wave", children=[html.Img(src=app.get_asset_url("seismogram.svg"))]),
        ]),
        controls,
        dcc.Tabs(id="tabs", value="overview", className="tabs", children=[
            dcc.Tab(label="Where and how often", value="overview", children=tab_overview),
            dcc.Tab(label="Sequences: main shocks and aftershocks", value="sequences", children=tab_sequences),
            dcc.Tab(label="Who feels it: countries and towns", value="reach", children=tab_reach),
        ]),
        dcc.Store(id="selected-town"),
        dcc.Store(id="selected-seq"),
        html.Footer(["Sources: USGS Earthquake Catalog (public domain), GeoNames (CC BY 4.0), Wikipedia "
                     "'List of earthquakes in Turkey' (CC BY-SA 4.0). DSC 620, Tala Mezher and Sireen Hammoud."]),
    ])

    filters = [Input("countries", "value"), Input("magnitude", "value"), Input("period", "start_date"),
               Input("period", "end_date")]

    # ---- callback 1: filters -> headline numbers, yearly chart, documented earthquakes, town ranking ------
    @app.callback(Output("kpis", "children"), Output("per-year", "figure"), Output("towns", "figure"),
                  Output("documented", "data"),
                  *filters, Input("count-mode", "value"), Input("radius", "value"), Input("min-pop", "value"))
    def update_summary(countries, mags, start, end, mode, radius, min_pop):
        if not countries:
            msg = empty_figure("Pick at least one country")
            return [kpi("Earthquakes", "0")], msg, msg, []
        period, main_only = (start[:10], end[:10]), mode == "main"
        ev = read(q.earthquakes, countries, mags, period)
        towns = read(q.town_ranking, countries, mags, period, radius, min_population=min_pop, only_main=main_only)
        docs = read(q.documented, countries, mags, period)
        if ev.empty:
            msg = empty_figure("No earthquake matches these filters")
            return [kpi("Earthquakes", "0")], msg, msg, []
        mains = ev[ev["is_mainshock"] == 1]
        shown = mains if main_only else ev
        strongest = ev.loc[ev["magnitude"].idxmax()]
        years = (pd.Timestamp(end[:10]) - pd.Timestamp(start[:10])).days / 365.25
        m5_main = int((mains["magnitude"] >= 5).sum())
        kpis = [
            kpi("M4+ earthquakes" if not main_only else "Independent M4+ earthquakes", f"{len(shown):,}",
                f"{len(mains):,} main shocks + {len(ev) - len(mains):,} aftershocks"),
            kpi("Independent M5+", f"{m5_main:,}",
                f"one every {years * 365.25 / m5_main:.0f} days" if m5_main else "none in this period"),
            kpi("Strongest", f"M{strongest['magnitude']:.1f}",
                f"{strongest['event_time_utc']:%d %b %Y}, near {strongest['nearest_place']}"),
            kpi("Most exposed town", towns.iloc[0]["place_name"] if len(towns) else "-",
                f"{int(towns.iloc[0]['earthquakes'])} {'main shocks' if main_only else 'earthquakes'} "
                f"within {radius} km" if len(towns) else ""),
        ]
        # every year and every selected country, zeros included: a quiet year is an answer too
        yrs = range(int(start[:4]), int(end[:4]) + 1)
        grid = pd.MultiIndex.from_product([yrs, countries, [1, 0]], names=["year", "country_code", "is_mainshock"])
        per_year = (ev.groupby(["year", "country_code", "is_mainshock"]).size().reindex(grid, fill_value=0)
                    .reset_index(name="earthquakes"))
        if main_only:
            per_year = per_year[per_year["is_mainshock"] == 1]
        fig_year = go.Figure()
        for c in countries:
            for flag, colors, kind in [(1, COUNTRY_COLORS, "main shocks"), (0, AFTERSHOCK_COLORS, "aftershocks")]:
                d = per_year[(per_year["country_code"] == c) & (per_year["is_mainshock"] == flag)]
                if d.empty:
                    continue
                fig_year.add_bar(x=d["year"].astype(str), y=d["earthquakes"], marker_color=colors[c],
                                 name=f"{COUNTRY_NAMES[c]}, {kind}")
        fig_year.update_layout(barmode="stack", template="plotly_white", height=330, legend_font_size=10,
                               legend={"traceorder": "normal"},
                               margin={"t": 10, "l": 45, "r": 10, "b": 30}, xaxis={"type": "category"},
                               yaxis_title="M4+ earthquakes")
        towns = towns.sort_values("earthquakes")
        towns["label"] = towns["place_name"] + " (" + towns["place_country"] + ")"
        fig_towns = px.bar(towns, x="earthquakes", y="label", orientation="h", template="plotly_white",
                           custom_data=["place_key", "population", "max_magnitude", "closest_km", "m5_plus"],
                           color="place_country", color_discrete_map=COUNTRY_COLORS,
                           labels={"earthquakes": f"{'main shocks' if main_only else 'M4+ earthquakes'} within "
                                                  f"{radius} km", "label": ""})
        fig_towns.update_traces(hovertemplate="%{y}<br>%{x} earthquakes<br>population %{customdata[1]:,}"
                                              "<br>strongest M%{customdata[2]:.1f}, closest %{customdata[3]:.1f} km"
                                              "<br>M5+: %{customdata[4]}<extra></extra>")
        fig_towns.update_layout(height=420, showlegend=False, margin={"t": 10, "l": 10, "r": 10, "b": 40})
        return kpis, fig_year, fig_towns, docs.to_dict("records")

    @app.callback(Output("selected-town", "data"), Input("towns", "clickData"), prevent_initial_call=True)
    def select_town(click):
        return int(click["points"][0]["customdata"][0]) if click else no_update

    # ---- callback 2: filters + selected town -> map and event list --------------------------------------------
    @app.callback(Output("map", "figure"), Output("town-events", "data"), Output("town-title", "children"),
                  *filters, Input("count-mode", "value"), Input("radius", "value"), Input("selected-town", "data"))
    def update_map(countries, mags, start, end, mode, radius, town):
        countries, period, main_only = countries or [], (start[:10], end[:10]), mode == "main"
        ev = read(q.earthquakes, countries, mags, period, only_main=main_only) if countries else pd.DataFrame()
        fig = go.Figure()
        if not ev.empty:
            fig.add_trace(go.Scattergeo(
                lat=ev["latitude"], lon=ev["longitude"], mode="markers",
                marker={"size": 4 + (ev["magnitude"] - 4.0) ** 1.6 * 5, "color": ev["magnitude"],
                        "colorscale": "YlOrRd", "cmin": 3.6, "cmax": max(6.5, ev["magnitude"].max()),
                        "line": {"width": 0.4, "color": "#555"}, "opacity": 0.8,
                        "colorbar": {"title": "Mag.", "thickness": 12, "len": 0.6}},
                text=("M" + ev["magnitude"].map("{:.1f}".format) + " | " + ev["event_time_utc"].dt.strftime("%d %b %Y")
                      + " | " + np.where(ev["is_mainshock"] == 1, "main shock", "aftershock")
                      + "<br>nearest town: " + ev["nearest_place"]
                      + " (" + ev["distance_to_place_km"].map("{:.0f}".format) + " km)"),
                hoverinfo="text", name="earthquakes"))
        title, rows = "Earthquakes near the selected town", []
        if not town and countries:
            top = read(q.town_ranking, countries, mags, period, radius, top=1, min_population=10_000,
                       only_main=main_only)
            town = int(top.iloc[0]["place_key"]) if len(top) else None
        if town:
            with closing(q.connect(db_path)) as conn:
                t = pd.read_sql("SELECT place_name, latitude, longitude, population FROM dim_place WHERE place_key = ?",
                                conn, params=[town]).iloc[0]
                near = q.events_near_place(conn, town, mags, period, radius, only_main=main_only)
            clat, clon = circle(t["latitude"], t["longitude"], radius)
            fig.add_trace(go.Scattergeo(lat=clat, lon=clon, mode="lines", line={"color": "#0f766e", "width": 2},
                                        hoverinfo="skip"))
            fig.add_trace(go.Scattergeo(lat=[t["latitude"]], lon=[t["longitude"]], mode="markers+text",
                                        marker={"symbol": "star", "size": 14, "color": "#0f766e"},
                                        text=[t["place_name"]], textposition="top center"))
            title = (f"{t['place_name']}: {len(near)} {'main shocks' if main_only else 'earthquakes'} within "
                     f"{radius} km (population {t['population']:,})")
            rows = near.assign(is_documented=near["is_documented"].map({1: "yes", 0: ""})).to_dict("records")
        fig.update_geos(projection_type="mercator", resolution=50, showcountries=True, countrycolor="#999",
                        showcoastlines=True, coastlinecolor="#777", showland=True, landcolor="#f4f1ea",
                        showocean=True, oceancolor="#e6f0f5", lataxis_range=MAP_RANGE["lat"],
                        lonaxis_range=MAP_RANGE["lon"])
        fig.update_layout(height=600, margin={"t": 0, "l": 0, "r": 0, "b": 0}, showlegend=False)
        return fig, rows, title

    # ---- callback 3: filters -> largest sequences ---------------------------------------------------------------
    @app.callback(Output("seq-bars", "figure"), *filters)
    def update_sequences(countries, mags, start, end):
        if not countries:
            return empty_figure("Pick at least one country", 460)
        seq = read(q.sequences, countries, mags, (start[:10], end[:10])).iloc[::-1]
        if seq.empty:
            return empty_figure("No sequence matches these filters", 460)
        seq["label"] = ("M" + seq["mainshock_magnitude"].map("{:.1f}".format) + " " + seq["nearest_place"]
                        + ", " + seq["date_utc"])
        fig = go.Figure()
        fig.add_bar(y=seq["label"], x=[1] * len(seq), orientation="h", name="main shock", marker_color="#7f1d1d",
                    customdata=seq["mainshock_id"])
        fig.add_bar(y=seq["label"], x=seq["aftershocks"], orientation="h", name="aftershocks",
                    marker_color=[COUNTRY_COLORS.get(c, "#888") for c in seq["country_code"]],
                    customdata=seq["mainshock_id"],
                    hovertemplate="%{x} aftershocks<extra></extra>")
        fig.update_layout(barmode="stack", template="plotly_white", height=460, showlegend=False,
                          margin={"t": 10, "l": 10, "r": 10, "b": 40}, xaxis_title="M4+ earthquakes in the sequence")
        return fig

    @app.callback(Output("selected-seq", "data"), Input("seq-bars", "clickData"), prevent_initial_call=True)
    def select_seq(click):
        return click["points"][0]["customdata"] if click else no_update

    # ---- callback 4: selected sequence -> its earthquakes over time -----------------------------------------------
    @app.callback(Output("seq-detail", "figure"), Output("seq-title", "children"), Input("selected-seq", "data"),
                  *filters)
    def update_sequence_detail(mainshock_id, countries, mags, start, end):
        if not mainshock_id:
            seq = read(q.sequences, countries or list(COUNTRY_NAMES), [4.0, 10], (start[:10], end[:10]), top=1)
            if seq.empty:
                return empty_figure("Click a sequence", 460), "A sequence over time"
            mainshock_id = seq.iloc[0]["mainshock_id"]
        d = read(q.sequence_events, mainshock_id)
        main = d[d["is_mainshock"] == 1].iloc[0]
        d["day"] = d["days_after_mainshock"].clip(lower=0) + 0.01
        fig = go.Figure()
        fig.add_scatter(x=d["day"], y=d["magnitude"], mode="markers", name="earthquakes",
                        marker={"size": 5 + (d["magnitude"] - 4) * 5, "color": d["magnitude"], "colorscale": "YlOrRd",
                                "cmin": 3.6, "cmax": 7.8, "line": {"width": 0.4, "color": "#555"}},
                        text=d["nearest_place"], hovertemplate="day %{x:.1f}: M%{y:.1f} near %{text}<extra></extra>")
        fig.add_scatter(x=d["day"], y=np.arange(1, len(d) + 1), mode="lines", name="cumulative count",
                        line={"color": "#334155", "width": 2}, yaxis="y2")
        fig.update_layout(template="plotly_white", height=460, margin={"t": 10, "l": 50, "r": 50, "b": 45},
                          xaxis={"type": "log", "title": "days after the main shock (log scale)"},
                          yaxis={"title": "magnitude"},
                          yaxis2={"title": "earthquakes so far", "overlaying": "y", "side": "right",
                                  "rangemode": "tozero", "showgrid": False},
                          legend={"orientation": "h", "y": 1.08})
        title = (f"M{main['magnitude']:.1f} near {main['nearest_place']}, {main['event_time_utc'][:10]}: "
                 f"{len(d) - 1} aftershocks")
        return fig, title

    # ---- callback 5: filters -> country reach and return periods ------------------------------------------------
    @app.callback(Output("reach", "figure"), Output("returns", "data"), *filters, Input("count-mode", "value"),
                  Input("min-pop", "value"))
    def update_reach(countries, mags, start, end, mode, min_pop):
        if not countries:
            return empty_figure("Pick at least one country"), []
        period = (start[:10], end[:10])
        r = read(q.country_reach, countries, mags, period, only_main=mode == "main")
        # one panel per country with its own scale: Lebanon's handful and Turkey's thousand both stay readable
        fig = make_subplots(rows=1, cols=len(r), subplot_titles=[COUNTRY_NAMES[c] for c in r["country_code"]])
        for i, row in enumerate(r.itertuples(), start=1):
            inside = row.reaching - row.from_abroad
            fig.add_bar(x=["centred"], y=[row.centred], marker_color="#94a3b8", name="centred in the country (BR-1)",
                        text=[f"{int(row.centred):,}"], textposition="outside", showlegend=i == 1, row=1, col=i,
                        legendgroup="c")
            fig.add_bar(x=["reaching"], y=[inside], marker_color=COUNTRY_COLORS.get(row.country_code),
                        name="reaching its towns, centred inside", showlegend=i == 1, row=1, col=i, legendgroup="i")
            fig.add_bar(x=["reaching"], y=[row.from_abroad], marker_color="#fdba74",
                        name="reaching its towns, centred abroad", showlegend=i == 1, row=1, col=i, legendgroup="a",
                        text=[f"{int(row.reaching):,}<br>({int(row.from_abroad)} from abroad)"],
                        textposition="outside")
            fig.update_yaxes(range=[0, max(row.centred, row.reaching, 1) * 1.3], row=1, col=i)
        fig.update_layout(template="plotly_white", height=430, barmode="stack", uniformtext_minsize=9,
                          legend={"orientation": "h", "y": -0.12}, margin={"t": 30, "l": 40, "r": 10, "b": 40})
        rp = read(q.return_periods, countries, period, max(5.0, mags[0]), min_pop)
        return fig, rp.to_dict("records")

    return app


app = None
if __name__ == "__main__":
    app = create_app()
    app.run(debug=False, host="127.0.0.1", port=8050)
