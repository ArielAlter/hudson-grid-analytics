import numpy as np
import pandas as pd


def season_features(frame):
    frame = frame.copy()
    angle = 2 * np.pi * pd.to_datetime(frame.date).dt.dayofyear / 365.25
    return frame.assign(season_sin=np.sin(angle), season_cos=np.cos(angle))


def weather_inputs(weather, observations):
    # Calendar offset preserves the exact lag even across missing outage days.
    lag = weather.copy()
    lag["date"] = (pd.to_datetime(lag.date) + pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
    result = observations.merge(lag, on=["fips", "date"], validate="one_to_one")
    if len(result) != len(observations):
        raise ValueError("Missing preceding calendar day")
    return season_features(result).sort_values(["date", "fips"])


def design(weather, outages):
    inputs = weather_inputs(weather, outages)
    return inputs.assign(label=(inputs.peak >= 100).astype(int))
