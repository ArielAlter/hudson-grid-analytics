import numpy as np

BANDS = ["Low", "Moderate", "High", "Critical"]
COLORS = dict(zip(BANDS, ["#26876a", "#dbb333", "#df843b", "#c34b46"], strict=True))


def band(probability):
    if not 0 <= probability <= 1:
        raise ValueError("Expected a probability from zero through one")
    return BANDS[sum(probability >= level for level in (0.25, 0.50, 0.75))]


def priorities(predictions, training):
    history = training.groupby("fips").agg(frequency=("label", "mean"), mean_peak=("peak", "mean"))
    history["impact_rank"] = history.mean_peak.rank(pct=True)
    out = predictions.merge(history, on="fips", validate="many_to_one")
    out["score"] = 100 * (0.6 * out.probability + 0.25 * out.frequency + 0.15 * out.impact_rank)
    out["action"] = np.where(out.score >= 50, "Review storm preparedness", "Review inspection backlog")
    return out
