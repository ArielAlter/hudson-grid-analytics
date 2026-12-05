import numpy as np
import pandas as pd


def season_features(frame):
    frame = frame.copy()
    angle = 2 * np.pi * pd.to_datetime(frame.date).dt.dayofyear / 365.25
    return frame.assign(season_sin=np.sin(angle), season_cos=np.cos(angle))


def design(weather, outages):
    # Calendar offset preserves the exact lag even across missing outage days.
    lag = weather.copy()
    lag["date"] = (pd.to_datetime(lag.date) + pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
    result = outages.merge(lag, on=["fips", "date"], validate="one_to_one")
    if len(result) != len(outages):
        raise ValueError("Missing preceding calendar day")
    return season_features(result.assign(label=(result.peak >= 100).astype(int))).sort_values(["date", "fips"])

