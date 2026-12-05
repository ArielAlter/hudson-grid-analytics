"""Experimental weather scenarios and exact baseline-relative model attributions."""

from itertools import combinations
from math import comb

import pandas as pd

from .config import FEATURES, WEATHER
from .feature_engineering import season_features

PRESETS = {
    "Normal weather": (12, 14, 25, 0, 0),
    "Severe thunderstorm": (25, 48, 92, 45, 0),
    "Winter storm": (-4, 30, 62, 20, 18),
    "High-wind event": (8, 58, 100, 2, 0),
    "Heavy rainfall": (16, 18, 38, 75, 0),
}


def severity(frame):
    # Illustrative screening scale. Each component saturates at its reference intensity.
    ratios = frame[["gust_kmh", "rain_mm", "snow_cm"]].div([80, 50, 20]).clip(0, 1)
    return 100 * ratios.mean(axis=1, skipna=False)


def explain(model, date, baseline, inputs):
    """Exact Shapley differences over five weather features, fixing the target date."""
    masks = list(range(1 << len(WEATHER)))
    cases = [
        {key: inputs[key] if mask & (1 << i) else baseline[key] for i, key in enumerate(WEATHER)}
        for mask in masks
    ]
    frame = season_features(pd.DataFrame(cases).assign(date=date))
    scores = model.predict_proba(frame[FEATURES])[:, 1]
    changes = {}
    for i, key in enumerate(WEATHER):
        others = [j for j in range(len(WEATHER)) if j != i]
        change = 0.0
        for size in range(len(others) + 1):
            for subset in combinations(others, size):
                mask = sum(1 << j for j in subset)
                change += (scores[mask | (1 << i)] - scores[mask]) / (
                    len(WEATHER) * comb(len(others), size)
                )
        changes[key] = change
    return scores[0], scores[-1], changes
