"""Render an offline Power BI layout study using only exported project data."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
days = pd.read_csv(ROOT / "outage_days.csv").merge(pd.read_csv(ROOT / "geographic_regions.csv"))
days["threshold"] = days.peak >= 100
monthly = days.groupby(days.date.str[:7]).threshold.mean()
counties = days.groupby("county").threshold.agg(["mean", "size"]).sort_values("mean", ascending=False)
monthly_bars = "".join(
    f'<div class="month"><small>{v:.0%}</small><i style="height:{v * 170:.1f}px"></i><small>{m[5:]}</small></div>'
    for m, v in monthly.items()
)
county_bars = "".join(
    f'<div class="county"><span>{name}</span><b><i style="width:{row["mean"] * 100:.1f}%"></i></b><strong>{row["mean"]:.1%}</strong></div>'
    for name, row in counties.iterrows()
)
cards = [
    ("Reporting county-days", f"{len(days):,}"),
    ("Threshold days", f"{days.threshold.sum():,}"),
    ("Threshold frequency", f"{days.threshold.mean():.1%}"),
    ("Peak customers out¹", f"{days.peak.max():,}"),
]
metrics = "".join(f"<article><small>{k}</small><h2>{v}</h2></article>" for k, v in cards)
template = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HudsonGrid | Power BI layout preview</title><style>
*{box-sizing:border-box}body{font:16px system-ui,sans-serif;color:#172B4D;background:#F4F7FA;max-width:1280px;margin:auto;padding:4vw}
header{background:#003B70;border-radius:14px;color:white;padding:30px}header small{color:#D8ECFA}h1{font-size:clamp(30px,4vw,54px);margin:8px 0}
.cards,main{display:grid;gap:12px;margin:18px 0}.cards{grid-template-columns:repeat(4,1fr)}main{grid-template-columns:1fr 1fr}
article,section{background:white;border:1px solid #d3dfe1;padding:20px;border-radius:10px}h2{margin:5px 0}small{color:#49626a}
.months{height:210px;display:flex;gap:5px;align-items:flex-end}.month{flex:1;display:grid;text-align:center;gap:5px}.month i,.county i{background:#0072BC;display:block}
.county{display:grid;grid-template-columns:75px 1fr 50px;align-items:center;gap:10px;margin:8px 0}.county b{background:#eef3f3}.county i{height:9px}
footer{color:#546a73;font-size:14px}@media(max-width:760px){main,.cards{grid-template-columns:1fr 1fr}main{display:block}section{margin:10px 0}}
</style><header><small>HUDSONGRID ANALYTICS &nbsp; / &nbsp; POWER BI LAYOUT PREVIEW</small><h1>Recorded outage exposure</h1>
Eight Hudson Valley counties · January 1–December 30, 2022</header><div class="cards">METRICS</div>
<main><section><h2>Monthly threshold frequency</h2><p>Share of reporting county-days with ≥100 customers out.</p><div class="months">MONTHS</div></section>
<section><h2>County frequency</h2><p>Reporting days crossing the threshold within each county.</p>COUNTIES</section></main>
<footer>¹ Highest concurrent count recorded in one county. Source: ORNL EAGLE-I. Independent portfolio project by Ariel Alter. HTML preview rendered from exported CSVs.</footer></html>"""
(ROOT / "preview.html").write_text(
    template.replace("METRICS", metrics).replace("MONTHS", monthly_bars).replace("COUNTIES", county_bars)
)
