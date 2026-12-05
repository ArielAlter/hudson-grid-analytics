import json
import sqlite3
from contextlib import closing

import joblib
import numpy as np
import pandas as pd
import pytest

from src.config import DB, RAW, ROOT, WEATHER
from src.data_cleaning import clean_outages, clean_weather
from src.data_collection import client, collect, extract
from src.feature_engineering import design
from src.predict import scenario
from src.risk_scoring import band
from src.train_model import windows
from src.validate import validate


def records():
    return pd.DataFrame(
        {
            "fips_code": ["36001"] * 3,
            "customers_out": [4, 4, 101],
            "run_start_time": ["2022-01-02 04:45:00", "2022-01-02 04:45:00", "2022-01-02 05:00:00"],
        }
    )


def test_utc_midnight_and_exact_deduplication():
    daily = clean_outages(records())
    assert daily.date.tolist() == ["2022-01-01", "2022-01-02"]
    assert daily.peak.tolist() == [4, 101] and daily.samples.sum() == 2


@pytest.mark.parametrize("value", [-1, 2.5, None])
def test_bad_customer_count(value):
    rows = records().iloc[1:].copy().astype({"customers_out": "float64"})
    rows.loc[1, "customers_out"] = value
    with pytest.raises(ValueError):
        clean_outages(rows)


def test_conflicting_report():
    rows = records()
    rows.loc[0, "customers_out"] = 2
    with pytest.raises(ValueError, match="conflicting"):
        clean_outages(rows)


def test_archive_filter(tmp_path):
    source = tmp_path / "input.csv"
    data = records()
    data.loc[0, "fips_code"] = "01001"
    data.to_csv(source, index=False)
    dest = tmp_path / "region.csv.gz"
    extract(source, dest)
    assert pd.read_csv(dest).fips_code.tolist() == [36001, 36001]


def test_cache_avoids_network(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("Unexpected network request")

    monkeypatch.setattr("requests.Session.get", blocked)
    collect()
    assert client().get_adapter("https://").max_retries.total == 3


def test_failed_refresh_preserves_cache(monkeypatch, tmp_path):
    import requests

    from src import data_collection

    cached = tmp_path / "weather.json"
    cached.write_text("previous")
    monkeypatch.setattr(data_collection, "RAW", tmp_path)

    def fail(*args, **kwargs):
        raise requests.Timeout()

    monkeypatch.setattr("requests.Session.get", fail)
    with pytest.raises(requests.Timeout):
        collect(force=True)
    assert cached.read_text() == "previous"


def test_weather_dates_and_units():
    points = json.loads((RAW / "weather.json").read_text())
    assert len(clean_weather(points)) == 2928
    points[0]["daily"]["wind_gusts_10m_max"][0] = -1
    with pytest.raises(ValueError):
        clean_weather(points)


def test_calendar_lag():
    weather = pd.DataFrame(
        {"fips": ["36001"] * 2, "date": ["2022-01-01", "2022-01-03"], "gust_kmh": [8, 42]}
    )
    outcomes = pd.DataFrame({"fips": ["36001"], "date": ["2022-01-04"], "peak": [100]})
    data = design(weather, outcomes)
    assert data.gust_kmh.item() == 42 and data.label.item() == 1
    with pytest.raises(ValueError):
        design(weather, outcomes.assign(date="2022-01-03"))


def test_fold_dates_do_not_overlap():
    dates = pd.DataFrame({"date": pd.date_range("2022-01-01", periods=100).repeat(8)})
    for train, test in windows(dates):
        assert (test.date.min() - train.date.max()).days >= 2


@pytest.mark.parametrize(
    "p,name", [(0, "Low"), (0.25, "Moderate"), (0.5, "High"), (0.75, "Critical"), (1, "Critical")]
)
def test_bands(p, name):
    assert band(p) == name


@pytest.mark.parametrize("p", [np.nan, -0.1, 1.1])
def test_invalid_probability(p):
    with pytest.raises(ValueError):
        band(p)


def test_prediction_validation():
    fitted = joblib.load(ROOT / "models/model.joblib")
    values = dict(zip(WEATHER, [10, 7, 12, 1, 0], strict=True))
    assert 0 <= scenario(fitted, "2022-12-01", values) <= 1
    for invalid in [{}, values | {"gust_kmh": -1}, values | {"temp_c": np.nan}]:
        with pytest.raises(ValueError):
            scenario(fitted, "2022-12-01", invalid)


def test_foreign_keys_and_queries():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript((ROOT / "database/schema.sql").read_text())
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO outage_days VALUES (?,?,?,?)", ("00000", "2022-10-01", 42, 1))
    with closing(sqlite3.connect(f"file:{DB}?mode=ro", uri=True)) as db:
        db.executescript((ROOT / "database/queries.sql").read_text())


def test_artifacts_agree():
    assert validate() > 7000


def test_storm_county_join_and_daylight_time(tmp_path):
    from src.data_collection import storm_extract

    raw = pd.DataFrame(
        {
            "STATE_FIPS": [36, 36],
            "CZ_TYPE": ["C", "Z"],
            "CZ_FIPS": [1, 1],
            "CZ_TIMEZONE": ["EST-5", "EST-5"],
            "BEGIN_DATE_TIME": ["10-JUL-22 23:40:00"] * 2,
            "EVENT_ID": [42, 43],
            "EVENT_TYPE": ["Flood", "High Wind"],
        }
    )
    path = tmp_path / "events.csv.gz"
    raw.to_csv(path, index=False)
    result = storm_extract(path)
    assert result.to_dict("records") == [
        {"event_id": 42, "fips": "36001", "date": "2022-07-11", "event_type": "Flood"}
    ]
