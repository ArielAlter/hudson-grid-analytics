import joblib
import numpy as np
import pandas as pd
import pytest

from src.config import ROOT, WEATHER
from src.predict import scenario
from src.scenarios import PRESETS, explain, severity


@pytest.mark.parametrize("preset", list(PRESETS))
def test_explanation_reconciles_to_prediction(preset):
    model = joblib.load(ROOT / "models/model.joblib")
    base = dict(zip(WEATHER, PRESETS["Normal weather"], strict=True))
    values = dict(zip(WEATHER, PRESETS[preset], strict=True))
    start, end, parts = explain(model, "2022-12-23", base, values)
    assert start == pytest.approx(scenario(model, "2022-12-23", base))
    assert end == pytest.approx(scenario(model, "2022-12-23", values))
    assert sum(parts.values()) == pytest.approx(end - start)
    assert all(abs(parts[k]) < 1e-10 for k in WEATHER if base[k] == values[k])


def test_weather_index_bounds_and_missing():
    frame = pd.DataFrame(
        {"gust_kmh": [0, 80, 100, np.nan], "rain_mm": [0, 50, 90, 0], "snow_cm": [0, 20, 22, 0]}
    )
    assert severity(frame).iloc[:3].tolist() == [0.0, 100.0, 100.0]
    assert pd.isna(severity(frame).iloc[3])


def test_overview_date_and_county_filters():
    from datetime import date

    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(ROOT / "app/Home.py")).run(timeout=30)
    assert not app.exception
    app.selectbox[0].select("Dutchess")
    app.date_input[0].set_value((date(2022, 12, 23), date(2022, 12, 23)))
    app.run(timeout=30)
    assert not app.exception
    assert [m.value for m in app.metric[:4]] == ["1", "57.5%", "1", "1"]
    app.date_input[0].set_value((date(2022, 12, 23),)).run(timeout=30)
    assert not app.exception and app.info
