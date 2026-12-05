from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
DB = ROOT / "data/processed/hudson.sqlite"
REGIONS = [
    ("36001", "Albany", 42.60, -73.97),
    ("36021", "Columbia", 42.25, -73.63),
    ("36027", "Dutchess", 41.77, -73.75),
    ("36039", "Greene", 42.28, -74.12),
    ("36071", "Orange", 41.40, -74.31),
    ("36079", "Putnam", 41.43, -73.75),
    ("36105", "Sullivan", 41.72, -74.77),
    ("36111", "Ulster", 41.89, -74.26),
]
FIELDS = {
    "temperature_2m_mean": "temp_c",
    "wind_speed_10m_max": "wind_kmh",
    "wind_gusts_10m_max": "gust_kmh",
    "precipitation_sum": "rain_mm",
    "snowfall_sum": "snow_cm",
}
WEATHER = list(FIELDS.values())
FEATURES = WEATHER + ["season_sin", "season_cos"]
FIRST, LAST = "2022-01-01", "2022-12-30"
HOLDOUT = "2022-10-01"
