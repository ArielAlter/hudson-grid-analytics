"""Fail CI when the shipped database, exports or saved model disagree."""

import io
import json
import sqlite3
from contextlib import closing

import joblib
import numpy as np
import pandas as pd

from .config import DB, FEATURES, ROOT
from .feature_engineering import weather_inputs


def validate():
    with closing(sqlite3.connect(f"file:{DB}?mode=ro", uri=True)) as con:
        assert con.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not con.execute("PRAGMA foreign_key_check").fetchall()
        tables = {}
        for name in (
            "geographic_regions",
            "weather_observations",
            "outage_days",
            "storm_events",
            "risk_predictions",
            "maintenance_priorities",
            "model_performance",
        ):
            tables[name] = pd.read_sql_query(f"SELECT * FROM {name}", con)
            exported = pd.read_csv(ROOT / f"powerbi/{name}.csv", dtype={"fips": str})
            pd.testing.assert_frame_equal(
                tables[name], exported[tables[name].columns], check_dtype=False
            )
        report, blob = con.execute("SELECT report,pipeline FROM build_info").fetchone()
    assert len(tables["geographic_regions"]) == 8
    assert len(tables["risk_predictions"]) == 8 * 91
    assert tables["maintenance_priorities"].score.between(0, 100).all()
    grid = tables["risk_predictions"]
    inputs = weather_inputs(tables["weather_observations"], grid)
    for model in [joblib.load(io.BytesIO(blob)), joblib.load(ROOT / "models/model.joblib")]:
        np.testing.assert_allclose(model.predict_proba(inputs[FEATURES])[:, 1], inputs.probability)
    assert json.loads(report)["winner"] in tables["model_performance"].model.tolist()
    return sum(len(t) for t in tables.values())


if __name__ == "__main__":
    print(f"Validated {validate():,} analytical records, seven exports and both model copies.")
