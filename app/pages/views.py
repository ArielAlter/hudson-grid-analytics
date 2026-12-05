import json
import os
import re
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
from src.risk_scoring import COLORS, band
from src.scenarios import PRESETS, explain, severity

px.defaults.template = "plotly_white"
px.defaults.color_discrete_sequence = [
    "#0072BC",
    "#527B39",
    "#BA7620",
    "#194876",
    "#78538A",
    "#366C69",
    "#8B5C44",
    "#59637E",
]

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
    hero("HudsonGrid Analytics", "Predictive Grid Intelligence & Outage Risk Management")
    built = pd.Timestamp(report["built_utc"]).strftime("%d %b %Y · %H:%M UTC")
    st.caption(
        f"● Snapshot loaded　 |　 Refreshed {built}　 |　 ORNL EAGLE-I · ERA5 via Open-Meteo · NOAA Storm Events"
    )
    a, b = st.columns([1, 1.3])
    dates = pd.to_datetime(risk.date)
    span = a.date_input(
        "Assessment period",
        (pd.Timestamp("2022-12-01").date(), pd.Timestamp("2022-12-23").date()),
        min_value=dates.min().date(),
        max_value=dates.max().date(),
    )
    region = b.selectbox("Geographic region", ["All eight counties", *sorted(risk.county.unique())])
    if len(span) != 2:
        st.info("Select an end date to compare the period.")
        return
    selected = risk.date.between(str(span[0]), str(span[1]))
    observed = hist.date.between(str(span[0]), str(span[1]))
    if region != "All eight counties":
        selected &= risk.county.eq(region)
        observed &= hist.county.eq(region)
    period = risk[selected].copy()
    history = hist[observed].copy()
    snap = period[period.date == str(span[1])].sort_values("probability", ascending=False)
    if snap.empty:
        st.info("No historical estimates cover this selection.")
        return
    winner = metrics.set_index("model").loc[report["winner"]]
    period["severity"] = severity(period)
    cards = [
        ("map", "Counties", str(len(snap)), "Counties in the selected region."),
        (
            "bolt",
            "Mean risk",
            f"{snap.probability.mean():.1%}",
            "Mean county probability on the period end date.",
        ),
        (
            "warning",
            "High risk",
            str((snap.probability >= 0.5).sum()),
            "Counties with a high or critical estimate on the end date.",
        ),
        (
            "event",
            "Threshold days",
            f"{history.hit.sum():,}" if len(history) else "—",
            "Reporting county-days with a recorded peak of at least 100 customers out during the period.",
        ),
        (
            "air",
            "Weather index",
            f"{severity(snap).mean():.0f}/100",
            "Mean prior-day severity index for the snapshot. See the Weather tab for the formula.",
        ),
        (
            "insights",
            "ROC-AUC",
            f"{winner.roc_auc:.3f}",
            "Selected model across the entire October–December holdout.",
        ),
    ]
    for col, (icon, label, value, help_text) in zip(st.columns(6), cards, strict=True):
        col.metric(f":material/{icon}: {label}", value, help=help_text)
    left, right = st.columns([1.55, 1])
    with left.container(border=True):
        st.subheader("Geographic risk")
        st.caption(f"Historical estimates for {span[1]:%B %d, %Y} · county boundaries")
        chart(county_map(snap), 335)
        legend()
    with right.container(border=True):
        st.subheader("Regional risk ranking")
        for row in snap.itertuples():
            st.markdown(
                f'<div class="rank"><b>{row.county}</b><strong>{row.probability:.1%}</strong><progress max="1" value="{row.probability}"></progress><small>{row.band}</small></div>',
                unsafe_allow_html=True,
            )
    exposure, weather, drivers, planning = st.tabs(
        ["Outage exposure", "Weather", "Model drivers", "Maintenance review"]
    )
    with exposure:
        if history.empty:
            st.info("No reported outage observations in this selection.")
        else:
            a, b = st.columns(2)
            with a:
                st.subheader("Daily threshold frequency")
                series = history.groupby("date", as_index=False).hit.mean()
                fig = px.line(
                    series,
                    x="date",
                    y="hit",
                    markers=len(series) < 3,
                    labels={"date": "", "hit": "Reporting county-days"},
                )
                fig.update_yaxes(tickformat=".0%")
                chart(fig, 245)
            with b:
                st.subheader("Regional outage comparison")
                chart(
                    px.bar(
                        history.groupby("county", as_index=False).hit.sum(),
                        x="county",
                        y="hit",
                        labels={"county": "", "hit": "Threshold days"},
                    ),
                    245,
                )
        st.write("**Risk distribution on the end date**")
        st.table(snap.band.value_counts().reindex(COLORS, fill_value=0).rename("Counties").to_frame().T)
    with weather:
        st.subheader("Prior-day weather severity")
        chart(
            px.line(
                period,
                x="date",
                y="severity",
                color="county",
                labels={"date": "Target date", "severity": "Illustrative index (0–100)"},
            )
        )
        st.caption(
            "Equal-weight mean of gust / 80 km/h, total precipitation / 50 mm, and snow / 20 cm. Each ratio is capped at one. This illustrative scale is independent of the trained model."
        )
    with drivers:
        st.subheader("Global model drivers")
        importance = pd.Series(report["importance"]).sort_values()
        chart(
            px.bar(
                x=importance.values,
                y=[NAMES.get(k, k) for k in importance.index],
                orientation="h",
                labels={"x": "Holdout average precision decrease", "y": ""},
            ),
            285,
        )
        st.caption(
            "Permutation importance uses all holdout rows. Storm Simulation Lab explains individual estimates."
        )
    with planning:
        st.subheader("Preventive maintenance priorities")
        st.dataframe(
            snap.sort_values("score", ascending=False)[["county", "score", "action"]].round(1),
            hide_index=True,
            width="stretch",
        )
    st.caption(
        TARGET
        + " A single incident can span several days. County-level data include multiple utilities."
    )


def legend():
    labels = ["Low <25%", "Moderate 25–<50%", "High 50–<75%", "Critical ≥75%"]
    st.markdown(
        '<div class="legend">'
        + "".join(
            f'<span><i style="background:{color}"></i>{label}</span>'
            for color, label in zip(COLORS.values(), labels, strict=True)
        )
        + "</div>",
        unsafe_allow_html=True,
    )


def geography():
    hist, risk, *_ = bundle()
    hero("Geographic risk", "Inspect a historical assessment and the weather inputs behind it.")
    snap = day_picker(risk)
    county = st.selectbox("County", sorted(snap.county))
    layer = st.radio(
        "County label overlay",
        ["Risk only", "Prior-day gust (km/h)", "Recorded peak customers out"],
        horizontal=True,
    )
    snap = snap.merge(hist[["fips", "date", "peak"]], on=["fips", "date"], how="left")
    overlay = {
        "Risk only": None,
        "Prior-day gust (km/h)": "gust_kmh",
        "Recorded peak customers out": "peak",
    }[layer]
    a, b = st.columns([1.4, 1])
    with a:
        chart(county_map(snap, county, overlay), 440)
        legend()
        st.caption("Overlay numbers use the selected units. Missing observations have no numeric label.")
    with b:
        st.subheader(county + " County")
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
    hero(
        "Storm Simulation Lab", "Experimental county-day estimates under hypothetical prior-day weather."
    )
    a, b, c = st.columns(3)
    county = a.selectbox("County reference", sorted(risk.county.unique()))
    dates = sorted(risk.date.unique())
    date = b.selectbox("Historical reference date", dates, index=dates.index("2022-12-23"))
    preset = c.selectbox("Scenario", ["Recorded weather", *PRESETS])
    row = risk[(risk.county == county) & (risk.date == date)].iloc[0]
    base = {k: float(row[k]) for k in WEATHER}
    initial = base if preset == "Recorded weather" else dict(zip(WEATHER, PRESETS[preset], strict=True))
    settings = (county, date, preset)
    if st.session_state.get("lab_settings") != settings:
        st.session_state.lab_settings = settings
        for k in WEATHER:
            st.session_state["lab_" + k] = float(initial[k])
    target = st.date_input("Simulation target date", pd.Timestamp(date).date(), key="target_" + date)
    with st.container(border=True):
        st.subheader("Weather inputs")
        cols = st.columns(5)
        vals = {
            k: cols[i].number_input(
                NAMES[k],
                min_value=-60.0 if k == "temp_c" else 0.0,
                max_value=65.0 if k == "temp_c" else 500.0,
                key="lab_" + k,
            )
            for i, k in enumerate(WEATHER)
        }
    baseline, p, changes = explain(model(), target, base, vals)
    a, b, c = st.columns(3)
    a.metric("Estimated threshold probability", f"{p:.1%}", help=TARGET)
    b.metric("Risk classification", band(p))
    c.metric(
        "Change from reference",
        f"{100 * (p - baseline):+.1f} pp",
        help=f"Reference probability {baseline:.1%}, evaluated at the same simulation target date.",
    )
    st.subheader("Why the estimate changed")
    factors = pd.Series(changes).mul(100).sort_values()
    chart(
        px.bar(
            x=factors.values,
            y=[NAMES[k] for k in factors.index],
            orientation="h",
            labels={"x": "Contribution to change (percentage points)", "y": ""},
        ),
        250,
    )
    st.caption(
        "The model evaluates all 32 combinations of reference and scenario weather. Each bar averages one variable’s contribution across possible orders of change. Together they sum to the difference from the reference. These are model responses, not causal effects."
    )
    st.info(
        "Illustrative maintenance review · "
        + (
            "Review storm readiness and planned crew coverage."
            if p >= 0.5
            else "Review scheduled vegetation and infrastructure inspections."
        )
    )
    st.caption(
        "Presets are hypothetical inputs. Weather for the selected county supplies the comparison baseline. The training data cover one year and do not establish individual asset conditions."
    )
    with st.expander("Compare with training weather"):
        st.dataframe(
            hist.loc[hist.date < "2022-10-01", WEATHER]
            .agg(["min", "median", "max"])
            .rename(columns=NAMES)
        )
        st.caption(
            "Same-day weather on reporting days in the January–September archive provides descriptive context."
        )


def about():
    hero("About HudsonGrid", "County-level outage and weather analysis developed by Ariel Alter.")
    st.subheader("What decision does it support?")
    st.write(
        "Compare historical county exposure, inspect storm scenarios and discuss where a preparedness review might be useful. The outputs support planning conversations at county scale."
    )
    st.subheader("From public records to an estimate")
    st.markdown(
        "**Public archives → validated county-days → SQLite → trained scikit-learn pipeline → Streamlit and Power BI exports.**"
    )
    st.write(
        "Pandas aligns local dates and deduplicates snapshots. Logistic regression, random forest and gradient boosting compete against a prevalence baseline. Three expanding training folds keep all counties from each date together. October through December is held out."
    )
    st.write(
        "The selected random forest caught 142 of 300 threshold days and produced 136 false alerts. With misses weighted twice as heavily, its holdout alert cost was 452 versus 408 for the baseline. The dashboard demonstrates an analytical method with limited predictive skill."
    )
    st.subheader("Coverage and provenance")
    st.markdown(
        "Outages come from [ORNL EAGLE-I](https://doi.org/10.6084/m9.figshare.24237376), weather from [ERA5 via Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api), and reported storms from [NOAA](https://www.ncei.noaa.gov/access/storm-events-database/). Generalized county boundaries come from the Plotly Census geometry mirror."
    )
    st.write(
        "The eight counties overlap Central Hudson’s territory. The data include other utilities and contain gaps. They cannot identify outage causes, restoration duration or individual grid assets."
    )
    st.subheader("Reproducing an assessment")
    st.write(
        "The dashboard reads a versioned SQLite snapshot that includes the fitted model. The repository contains the source extracts, training pipeline and validation checks needed to reproduce a county-day estimate."
    )
    repo = os.environ.get("GITHUB_REPOSITORY", "ArielAlter/hudson-grid-analytics")
    if re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        st.link_button("GitHub repository", f"https://github.com/{repo}")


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
