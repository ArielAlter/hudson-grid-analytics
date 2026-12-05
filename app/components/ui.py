import io
import json
import sqlite3
from contextlib import closing
from html import escape

import joblib
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import DB, RAW, REGIONS
from src.risk_scoring import COLORS, band


def style():
    st.markdown(
        """<style>
    .block-container{padding-top:2.7rem;max-width:1470px}
    [data-testid=stSidebar]{background:#eaf0f3;border-right:1px solid #cedce2}
    .brand{font-size:27px;font-weight:760;color:#153547;letter-spacing:-1.4px}
    .subbrand,.eyebrow{font-size:11px;letter-spacing:2px;font-weight:710}
    .subbrand{color:#45737e;padding-left:38px}
    .hero{position:relative;overflow:hidden;background:linear-gradient(110deg,#102d43,#154351 73%,#225e67);
    border-radius:15px;padding:29px 34px;margin:7px 0 18px;color:white}
    .hero:after{content:"";position:absolute;right:-82px;top:-150px;width:42%;height:470px;opacity:.32;
    transform:rotate(-21deg);background:repeating-radial-gradient(ellipse at 83% 12%,transparent 0 10px,#8cc5c0 11px,transparent 12px 18px);pointer-events:none}
    .hero h1{position:relative;z-index:1;color:white;font-size:clamp(30px,3.6vw,55px);letter-spacing:-2px;margin:6px 0;padding:0}
    .hero p{max-width:75%;margin:0;color:#d1e4e6;font-size:15px}.eyebrow{color:#9dd8cb}
    [data-testid=stMetric]{background:white;border:1px solid #d6e1e6;border-radius:10px;padding:12px 16px;height:100%}
    h2,h3{letter-spacing:-.6px}
    </style>""",
        unsafe_allow_html=True,
    )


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


def model():
    return joblib.load(io.BytesIO(bundle()[4]))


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
        colorway=["#16757a", "#e09748", "#657ea3"],
    )
    st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False})


def county_map(snapshot):
    geo = json.loads((RAW / "counties.geojson").read_text())
    fig = go.Figure()
    for f in geo["features"]:
        row = snapshot[snapshot.fips == f["id"]].iloc[0]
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
                    line={"color": "white", "width": 1.5},
                    name=row.county,
                    hoveron="fills",
                    text=f"{row.county} · {row.band} · {row.probability:.0%}",
                    hoverinfo="text",
                )
            )
    for fips, county, lat, lon in REGIONS:
        fig.add_annotation(
            x=lon,
            y=lat,
            text=county,
            showarrow=False,
            font={"size": 10, "color": "#142e3c"},
            bgcolor="rgba(255,255,255,.83)",
        )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, scaleanchor="x", scaleratio=1.34)
    fig.update_layout(showlegend=False, dragmode="pan")
    return fig
