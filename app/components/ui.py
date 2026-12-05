import io
import json
import sqlite3
from contextlib import closing
from html import escape

import joblib
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import DB, RAW, REGIONS, ROOT
from src.risk_scoring import COLORS, band


def style():
    css = (ROOT / "app/assets/style.css").read_text()
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def hero(title, subtitle):
    st.markdown(
        f'<header class="hero"><div class="eyebrow">HUDSON VALLEY &nbsp; / &nbsp; 2022 ARCHIVE</div>'
        f"<h1>{escape(title)}</h1><p>{escape(subtitle)}</p></header>",
        unsafe_allow_html=True,
    )


@st.cache_data
def load(version):
    with closing(sqlite3.connect(f"file:{DB}?mode=ro", uri=True)) as con:

        def read(q):
            return pd.read_sql_query(q, con)

        hist = read(
            """SELECT o.*,g.county,w.temp_c,w.wind_kmh,w.gust_kmh,w.rain_mm,w.snow_cm,
                 (SELECT count(*) FROM storm_events s WHERE s.fips=o.fips AND s.date=o.date) AS storm_starts
                 FROM outage_days o JOIN geographic_regions g USING(fips) JOIN weather_observations w USING(fips,date)"""
        )
        risk = read("""SELECT r.*,g.county,m.score,m.frequency,m.mean_peak,m.action,w.temp_c,w.gust_kmh,w.wind_kmh,
            w.rain_mm,w.snow_cm FROM risk_predictions r JOIN geographic_regions g USING(fips)
            JOIN maintenance_priorities m USING(fips,date) JOIN weather_observations w
            ON w.fips=r.fips AND w.date=date(r.date,'-1 day') ORDER BY r.date,r.fips""")
        report, blob = con.execute("SELECT report,pipeline FROM build_info").fetchone()
        stats = read("SELECT * FROM model_performance")
    hist["hit"] = hist.peak >= 100
    hist["month"] = hist.date.str[:7]
    hist["season"] = (
        hist.date.str[5:7]
        .astype(int)
        .map(lambda m: ["Winter", "Spring", "Summer", "Autumn"][m % 12 // 3])
    )
    risk["band"] = risk.probability.map(band)
    return hist, risk, stats, json.loads(report), blob


def bundle():
    return load(DB.stat().st_mtime_ns)


@st.cache_resource(show_spinner="Loading trained model")
def _model(version):
    return joblib.load(io.BytesIO(load(version)[4]))


def model():
    return _model(DB.stat().st_mtime_ns)


def day_picker(risk):
    dates = sorted(risk.date.unique())
    date = st.select_slider("Historical assessment date", dates, value="2022-12-23")
    return risk[risk.date == date].sort_values("score", ascending=False)


def chart(fig, height=320):
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    fig.update_layout(
        height=height,
        margin={"l": 5, "r": 10, "t": 12, "b": 8}
        if fig.layout.xaxis.visible is False
        else {"l": 55, "r": 18, "t": 15, "b": 45},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#284354"},
        colorway=["#0072BC", "#517C38", "#D58B23"],
    )
    st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False})


def county_map(snapshot, selected=None, overlay=None):
    geo = json.loads((RAW / "counties.geojson").read_text())
    fig = go.Figure()
    for f in geo["features"]:
        subset = snapshot[snapshot.fips == f["id"]]
        if subset.empty:
            continue
        row = subset.iloc[0]
        geometry = f["geometry"]
        polygons = (
            [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
        )
        for polygon in polygons:
            x, y = zip(*polygon[0], strict=True)
            fig.add_trace(
                go.Scatter(
                    x=x,
                    y=y,
                    fill="toself",
                    mode="lines",
                    fillcolor=COLORS[row.band],
                    line={
                        "color": "#003b70" if row.county == selected else "white",
                        "width": 2.5 if row.county == selected else 1.5,
                    },
                    name=row.county,
                    hoveron="fills",
                    text=f"{row.county} · {row.band} · {row.probability:.0%}",
                    hoverinfo="text",
                )
            )
    for fips, county, lat, lon in REGIONS:
        if fips not in set(snapshot.fips):
            continue
        fig.add_annotation(
            x=lon,
            y=lat,
            text=county
            + (
                f"<br>{snapshot.loc[snapshot.fips == fips, overlay].iloc[0]:.0f}"
                if overlay and pd.notna(snapshot.loc[snapshot.fips == fips, overlay].iloc[0])
                else ""
            ),
            showarrow=False,
            font={"size": 10, "color": "#142e3c"},
            bgcolor="rgba(255,255,255,.83)",
        )
    fig.update_xaxes(visible=False, range=[-75.18, -73.30])
    fig.update_yaxes(visible=False, range=[41.08, 42.88], scaleanchor="x", scaleratio=1.34)
    fig.update_layout(showlegend=False, dragmode="pan")
    return fig
