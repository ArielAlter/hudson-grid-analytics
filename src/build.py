"""Build the entire offline analysis from versioned regional extracts."""

import io
import json
import logging
import sqlite3
import tempfile
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import joblib
import pandas as pd

from .config import DB, FEATURES, HOLDOUT, LAST, RAW, REGIONS, ROOT
from .data_cleaning import clean_outages, clean_weather
from .feature_engineering import design, weather_inputs
from .risk_scoring import priorities
from .train_model import train_models


def insert(db, table, frame):
    cols = list(frame.columns)
    sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})"
    rows = frame.astype(object).where(frame.notna(), None)
    db.executemany(sql, rows.itertuples(index=False, name=None))


def build():
    weather = clean_weather(json.loads((RAW / "weather.json").read_text()))
    outages = clean_outages(pd.read_csv(RAW / "outages.csv.gz", dtype={"fips_code": str}))
    data = design(weather, outages)
    model, metrics, report = train_models(data)
    # Score every holdout day, even if its outcome was never observed.
    grid = pd.MultiIndex.from_product(
        [[r[0] for r in REGIONS], pd.date_range(HOLDOUT, LAST).strftime("%Y-%m-%d")],
        names=["fips", "date"],
    ).to_frame(index=False)
    inputs = weather_inputs(weather, grid)
    predictions = inputs[["fips", "date"]].assign(
        probability=model.predict_proba(inputs[FEATURES])[:, 1]
    )
    ranking = priorities(predictions, data[data.date < HOLDOUT])
    report["built_utc"] = datetime.now(UTC).isoformat()
    with tempfile.TemporaryDirectory(dir=DB.parent) as staging:
        path = Path(staging) / DB.name
        with closing(sqlite3.connect(path)) as db:
            db.executescript((ROOT / "database/schema.sql").read_text())
            frames = {
                "geographic_regions": pd.DataFrame(
                    REGIONS, columns=["fips", "county", "latitude", "longitude"]
                ),
                "weather_observations": weather,
                "outage_days": outages,
                "storm_events": pd.read_csv(RAW / "storm_events.csv", dtype={"fips": str}),
                "risk_predictions": predictions,
                "maintenance_priorities": ranking.drop(columns="probability"),
                "model_performance": metrics,
            }
            for table, frame in frames.items():
                insert(db, table, frame)
            db.execute("CREATE TABLE build_info(report TEXT NOT NULL, pipeline BLOB NOT NULL)")
            saved = io.BytesIO()
            joblib.dump(model, saved, compress=3)
            db.execute("INSERT INTO build_info VALUES (?,?)", (json.dumps(report), saved.getvalue()))
            if db.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("Referential integrity check failed")
            db.commit()
        path.replace(DB)
    (ROOT / "models/model.joblib").write_bytes(saved.getvalue())
    for table, frame in frames.items():
        frame.to_csv(ROOT / f"powerbi/{table}.csv", index=False)
    print(metrics.round(3).to_string(index=False))
    print(f"Selected {report['winner']}; {len(data)} reporting county-days")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        build()
    except Exception:
        logging.getLogger(__name__).exception('{"stage":"build","status":"failed"}')
        raise
