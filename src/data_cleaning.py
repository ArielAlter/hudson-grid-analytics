import numpy as np
import pandas as pd

from .config import FIELDS, FIRST, LAST, REGIONS, WEATHER


def clean_weather(payload):
    frames = []
    expected = pd.date_range("2021-12-31", "2022-12-31").strftime("%Y-%m-%d")
    for region, point in zip(REGIONS, payload, strict=True):
        units = dict(zip(FIELDS, ["°C", "km/h", "km/h", "mm", "cm"], strict=True))
        if any(point["daily_units"].get(k) != v for k, v in units.items()):
            raise ValueError("Unexpected weather units")
        if abs(region[2] - point["latitude"]) > 0.3 or abs(region[3] - point["longitude"]) > 0.3:
            raise ValueError("Unexpected ERA5 grid point")
        frame = pd.DataFrame(point["daily"]).rename(columns=FIELDS | {"time": "date"})
        frame = frame[["date"] + WEATHER].drop_duplicates()
        if sorted(frame.date) != list(expected):
            raise ValueError("Incomplete or conflicting weather dates")
        frame[WEATHER] = frame[WEATHER].apply(pd.to_numeric)
        if np.isinf(frame[WEATHER]).any().any() or (frame[WEATHER[1:]] < 0).any().any():
            raise ValueError("Invalid weather observation")
        frames.append(frame.assign(fips=region[0]))
    return pd.concat(frames, ignore_index=True)


def clean_outages(frame):
    rows = frame[["fips_code", "run_start_time", "customers_out"]].drop_duplicates().copy()
    if rows.isna().any().any() or rows.duplicated(["fips_code", "run_start_time"]).any():
        raise ValueError("Missing or conflicting outage snapshot")
    count = pd.to_numeric(rows.customers_out)
    if (
        (count < 0).any()
        or (count % 1 != 0).any()
        or not rows.fips_code.isin([r[0] for r in REGIONS]).all()
    ):
        raise ValueError("Invalid count or unknown county")
    rows["customers_out"] = count
    local = pd.to_datetime(rows.run_start_time, utc=True).dt.tz_convert("America/New_York")
    rows["date"] = local.dt.strftime("%Y-%m-%d")
    rows = rows.loc[rows.date.between(FIRST, LAST)]
    return (
        rows.groupby(["fips_code", "date"])
        .customers_out.agg(peak="max", samples="size")
        .reset_index()
        .rename(columns={"fips_code": "fips"})
    )
