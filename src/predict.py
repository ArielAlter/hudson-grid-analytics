import numpy as np
import pandas as pd

from .config import FEATURES, WEATHER
from .feature_engineering import season_features


def scenario(model, date, values):
    if set(values) != set(WEATHER) or not np.isfinite(list(values.values())).all():
        raise ValueError("Supply five finite daily weather values")
    if any(values[key] < 0 for key in WEATHER[1:]):
        raise ValueError("Accumulations and wind speeds must be nonnegative")
    frame = season_features(pd.DataFrame([dict(date=date, **values)]))
    return float(model.predict_proba(frame[FEATURES])[0, 1])

