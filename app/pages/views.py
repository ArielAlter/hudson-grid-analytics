import json
import sqlite3
from contextlib import closing

import folium
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

from app.components.ui import bundle, chart, county_map, day_picker, hero, model
from src.config import DB, RAW, WEATHER
from src.predict import scenario
from src.risk_scoring import COLORS, band

px.defaults.template = "plotly_white"
px.defaults.color_discrete_sequence = ["#16757a", "#d48c40", "#476c91"]

NAMES = {
    "temp_c": "Mean temperature (°C)",
    "wind_kmh": "Maximum wind (km/h)",
    "gust_kmh": "Peak gust (km/h)",
    "rain_mm": "Total precipitation (mm)",
    "snow_cm": "Snowfall (cm)",
}
TARGET = "A reporting county-day crosses the threshold when its recorded peak reaches 100 customers without power."


def overview():
    hist, risk, metrics, report, _ = bundle()
    hero("Executive overview", "County-level outage exposure across the Hudson Valley.")
    snapshot = day_picker(risk)
    date = snapshot.date.iloc[0]
    prior = hist[hist.date < date]
    winner = metrics.set_index("model").loc[report["winner"]]
    cols = st.columns(4)
    for c, (label, value) in zip(
        cols,
        [
            ("Counties monitored", len(snapshot)),
            ("High or critical", (snapshot.probability >= 0.5).sum()),
            ("Mean estimated risk", f"{snapshot.probability.mean():.1%}"),
            ("Historical threshold rate", f"{prior.hit.mean():.1%}"),
        ],
        strict=True,
    ):
        c.metric(label, value)
    left, right = st.columns([1.15, 1])
    with left:
        st.subheader("Regional risk")
        chart(county_map(snapshot), 315)
        st.caption("Green · Low　 Yellow · Moderate　 Orange · High　 Red · Critical")
    with right:
        st.subheader("Recorded outage exposure")
        weekly = (
            prior.assign(week=pd.to_datetime(prior.date).dt.to_period("W").dt.start_time)
            .groupby("week", as_index=False)
            .hit.mean()
        )
        fig = px.area(
            weekly, x="week", y="hit", labels={"week": "", "hit": "Share of reporting county-days"}
        )
        fig.update_yaxes(tickformat=".0%", rangemode="tozero")
        chart(fig, 315)
        st.caption("Weekly share crossing the 100-customer threshold before the selected date.")
    st.caption(
        f"Selected model · {report['winner']}　 |　 Holdout ROC-AUC · {winner.roc_auc:.3f}　 |　 Average restoration duration · unavailable"
    )
    st.info(
        TARGET
        + " Probabilities use previous-day weather reanalysis. County totals include multiple utilities."
    )


def geography():
    hist, risk, *_ = bundle()
    hero("Geographic risk", "Inspect a historical assessment and the weather inputs behind it.")
    snap = day_picker(risk)
    a, b = st.columns([1.4, 1])
    with a:
        chart(county_map(snap), 440)
        st.caption("Low <25% · Moderate 25–49% · High 50–74% · Critical ≥75%")
    with b:
        county = st.selectbox("County", sorted(snap.county))
        row = snap[snap.county == county].iloc[0]
        st.metric(row.band + " risk", f"{row.probability:.1%}")
        st.write("**Previous-day ERA5 estimates**")
        st.dataframe(
            pd.DataFrame({"Weather": NAMES.values(), "Value": [row[k] for k in WEATHER]}),
            hide_index=True,
        )
        past = hist[(hist.county == county) & (hist.date < row.date)]
        st.caption(f"{past.hit.sum()} threshold days in {len(past)} earlier reporting days.")
    m = folium.Map(location=[41.95, -74], zoom_start=8, tiles="CartoDB positron")
    geo = json.loads((RAW / "counties.geojson").read_text())
    for f in geo["features"]:
        r = snap[snap.fips == f["id"]].iloc[0]
        folium.GeoJson(
            f,
            style_function=lambda _, color=COLORS[r.band]: {
                "fillColor": color,
                "color": "#293d50",
                "weight": 1,
                "fillOpacity": 0.7,
            },
            tooltip=f"{r.county} · {r.probability:.1%}",
        ).add_to(m)
    st.download_button(
        "Download interactive Folium map", m.get_root().render(), f"hudson-{row.date}.html", "text/html"
    )
    st.caption("The downloaded map uses online basemap tiles. The dashboard map works offline.")


def history():
    hist, *_ = bundle()
    hero("Outage history", "Compare recorded peaks, reporting frequency and same-day weather.")
    a, b = st.columns(2)
    dates = pd.to_datetime(hist.date)
    span = a.date_input(
        "Local reporting dates",
        (dates.min().date(), dates.max().date()),
        min_value=dates.min().date(),
        max_value=dates.max().date(),
    )
    counties = b.multiselect(
        "Counties", sorted(hist.county.unique()), default=sorted(hist.county.unique())
    )
    if len(span) != 2:
        st.info("Choose both dates to view the period.")
        return
    data = hist[hist.date.between(str(span[0]), str(span[1])) & hist.county.isin(counties)]
    if data.empty:
        st.info("No reporting county-days match this selection.")
        return
    a, b = st.columns(2)
    with a:
        st.subheader("Threshold days")
        grain = st.radio("Group by", ["month", "season", "county"], horizontal=True)
        count = (
            data.groupby(grain, as_index=False).hit.sum().sort_values("hit", ascending=False)
            if grain == "county"
            else data.groupby(grain, as_index=False).hit.sum()
        )
        chart(px.bar(count, x=grain, y="hit", labels={"hit": "County-days ≥100"}))
    with b:
        st.subheader("Distribution of daily peaks")
        chart(px.histogram(data, x="peak", nbins=45, labels={"peak": "Peak customers out"}, log_y=True))
    st.subheader("Weather associations")
    weather = st.selectbox("Compare with peak customers out", WEATHER, format_func=NAMES.get)
    corr = data[weather].corr(data.peak)
    st.write(
        f"Pearson correlation · {corr:.2f}"
        if pd.notna(corr)
        else "Insufficient variation to estimate correlation."
    )
    st.subheader("NOAA storm event comparison")
    severe = data.assign(
        group=data.storm_starts.gt(0).map(
            {True: "County event recorded", False: "No county event recorded"}
        )
    )
    st.dataframe(
        severe.groupby("group").agg(
            reporting_days=("hit", "size"),
            threshold_rate=("hit", "mean"),
            mean_daily_peak=("peak", "mean"),
        ),
        width="stretch",
    )
    st.caption(
        "Groups use the local start date of county-coded NOAA Storm Events. Zone reports are excluded. Coincidence cannot establish outage cause. Restoration durations are unavailable."
    )


def assess():
    hist, risk, *_ = bundle()
    hero("Risk assessment", "Test how a prior day’s weather changes a county-day risk estimate.")
    row = risk[risk.county == st.selectbox("County reference", sorted(risk.county.unique()))].iloc[-1]
    date = st.date_input("Hypothetical target date", pd.Timestamp(row.date).date())
    st.caption(
        "The county sets reference weather. The model shares weather-response relationships across counties."
    )
    vals = {}
    cols = st.columns(3)
    for i, k in enumerate(WEATHER):
        vals[k] = cols[i % 3].number_input(
            NAMES[k],
            min_value=-60.0 if k == "temp_c" else 0.0,
            max_value=65.0 if k == "temp_c" else 500.0,
            value=float(row[k]),
            key=f"{row.fips}_{k}",
        )
    fitted = model()
    p = scenario(fitted, date, vals)
    st.metric("Estimated threshold probability", f"{p:.1%}", band(p), delta_color="off")
    st.subheader("Sensitivity to weather inputs")
    medians = hist[hist.date < "2022-10-01"][WEATHER].median()
    changes = [100 * (p - scenario(fitted, date, vals | {k: medians[k]})) for k in WEATHER]
    chart(
        px.bar(
            x=changes,
            y=list(NAMES.values()),
            orientation="h",
            labels={"x": "Difference vs. resetting one input to its training median (pp)", "y": ""},
        ),
        250,
    )
    st.info(
        "Illustrative review: "
        + (
            "consider storm preparedness and crew readiness."
            if p >= 0.5
            else "consider routine vegetation and infrastructure inspection."
        )
    )
    st.caption(
        "Scenario only. Sensitivities are model responses, not causal effects. Extreme inputs extend beyond training experience."
    )


def maintenance():
    _, risk, *_ = bundle()
    hero(
        "Maintenance priorities",
        "Compare county-level screening scores for an illustrative maintenance review.",
    )
    snap = day_picker(risk)
    st.write(
        "Score = 60% model probability + 25% historical threshold frequency + 15% percentile rank of historical mean peak."
    )
    st.dataframe(
        snap[["county", "score", "probability", "frequency", "mean_peak", "action"]].round(3),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "Score ranges from 0 to 100. Historical inputs use January–September only. County exposure and customer base affect rank. This demonstration cannot identify specific asset conditions or direct field work."
    )


def performance():
    _, _, table, report, _ = bundle()
    hero("Model performance", "Chronological evaluation on previously unseen county-days.")
    st.write(
        f"**{report['winner']}** selected before testing · {report['train_rows']:,} training rows · {report['test_rows']:,} holdout rows"
    )
    st.dataframe(table.round(3), hide_index=True, width="stretch")
    name = st.selectbox("Inspect model", table.model, index=list(table.model).index(report["winner"]))
    d = report["curves"][name]
    a, b = st.columns(2)
    with a:
        st.subheader("ROC curve")
        chart(
            px.line(
                x=d["fpr"], y=d["tpr"], labels={"x": "False positive rate", "y": "True positive rate"}
            ),
            245,
        )
        st.subheader("Confusion matrix")
        chart(
            px.imshow(
                d["matrix"],
                text_auto=True,
                x=["Below", "Threshold"],
                y=["Below", "Threshold"],
                labels={"x": "Predicted", "y": "Recorded"},
                color_continuous_scale="Teal",
            ),
            240,
        )
    with b:
        st.subheader("Precision–recall")
        chart(px.line(x=d["recall"], y=d["precision"], labels={"x": "Recall", "y": "Precision"}), 245)
        st.subheader("Calibration by probability bin")
        fig = px.line(
            x=d["estimated"],
            y=d["observed"],
            markers=True,
            labels={"x": "Estimated", "y": "Observed fraction"},
        )
        fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Ideal", line={"dash": "dot"}))
        chart(fig, 240)
    st.subheader("Selected model · permutation importance")
    chart(
        px.bar(
            x=list(report["importance"].values()),
            y=list(report["importance"]),
            orientation="h",
            labels={"x": "Holdout average precision decrease", "y": ""},
        ),
        275,
    )
    st.caption(
        "Three expanding folds, one-day gap, county rows grouped by date. Validation cost counts a miss twice as heavily as a false alert. October–December is held out. Single-year weather associations cannot establish cause or validate deployment."
    )


def health():
    hist, _risk, _, report, _ = bundle()
    hero("System health", "Inspect the bundled database, weather completeness and archive coverage.")
    with closing(sqlite3.connect(f"file:{DB}?mode=ro", uri=True)) as con:
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        fk = con.execute("PRAGMA foreign_key_check").fetchall()
        tables = [
            "geographic_regions",
            "weather_observations",
            "outage_days",
            "storm_events",
            "risk_predictions",
            "maintenance_priorities",
            "model_performance",
        ]
        counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables}
        missing = pd.read_sql_query("SELECT * FROM weather_observations", con)[WEATHER].isna().sum()
    a, b, c = st.columns(3)
    a.metric("SQLite integrity", integrity.upper())
    b.metric("Foreign key violations", len(fk))
    c.metric("Missing weather values", int(missing.sum()))
    st.write("**Last successful database refresh (UTC)**", report["built_utc"])
    status_path = DB.parent / "pipeline_status.json"
    if status_path.exists():
        state = json.loads(status_path.read_text())
        st.write(
            "**Last pipeline execution**",
            state["status"],
            "·",
            state["stage"],
            "·",
            state["timestamp_utc"],
        )
    if st.button("Check public source availability"):
        endpoints = {
            "Open-Meteo archive": "https://archive-api.open-meteo.com/v1/archive?latitude=42&longitude=-74&start_date=2022-01-01&end_date=2022-01-01&daily=temperature_2m_mean",
            "Figshare catalog": "https://api.figshare.com/v2/articles/24237376",
        }
        for source, url in endpoints.items():
            try:
                response = requests.get(url, timeout=6)
                response.raise_for_status()
                st.success(f"{source} responded with HTTP {response.status_code}.")
            except requests.RequestException:
                st.warning(f"{source} could not be reached from this server.")
    else:
        st.caption("Live source availability has not been checked in this view.")
    st.dataframe(pd.Series(counts, name="Records").rename_axis("Table"), width="stretch")
    st.subheader("Coverage by county")
    coverage = hist.groupby("county").agg(
        reporting_days=("date", "size"), timestamp_samples=("samples", "sum")
    )
    coverage["days_without_records"] = 364 - coverage.reporting_days
    st.dataframe(coverage, width="stretch")
    st.caption(
        "Missing intervals can represent either no customers out or a collection gap. Days without records are excluded from evaluation."
    )
