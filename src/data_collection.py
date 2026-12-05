"""Refresh the bundled 2022 extracts from public archives."""

import argparse
import gzip
import hashlib
import io
import json
import logging
import os
import tempfile
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .config import FIELDS, RAW, REGIONS

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
OUTAGES = "https://ndownloader.figshare.com/files/42547897"
STORMS = "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/StormEvents_details-ftp_v1.0_d2022_c20260625.csv.gz"
DIGEST = "0cd04f23ac90ec4ec20ce3a63dcfa25a"


def client():
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def extract(source, dest):
    ids = {row[0] for row in REGIONS}
    with gzip.open(dest, "wt") as output:
        header = True
        for chunk in pd.read_csv(source, dtype={"fips_code": str}, chunksize=250000):
            subset = chunk.loc[chunk.fips_code.isin(ids)]
            subset.to_csv(output, index=False, header=header)
            header = False


def storm_extract(source):
    columns = [
        "STATE_FIPS",
        "CZ_TYPE",
        "CZ_FIPS",
        "CZ_TIMEZONE",
        "BEGIN_DATE_TIME",
        "EVENT_ID",
        "EVENT_TYPE",
    ]
    records = pd.read_csv(source, compression="gzip", usecols=columns)
    county_codes = [int(r[0][-3:]) for r in REGIONS]
    rows = records.loc[
        (records.STATE_FIPS == 36) & (records.CZ_TYPE == "C") & records.CZ_FIPS.isin(county_codes)
    ].copy()
    if rows.empty or rows[columns].isna().any().any() or not rows.CZ_TIMEZONE.eq("EST-5").all():
        raise ValueError("Unexpected storm event coverage, time zone or missing field")
    times = pd.to_datetime(rows.BEGIN_DATE_TIME, format="%d-%b-%y %H:%M:%S")
    local = times.dt.tz_localize("Etc/GMT+5").dt.tz_convert("America/New_York")
    rows["date"] = local.dt.strftime("%Y-%m-%d")
    rows["fips"] = "36" + rows.CZ_FIPS.astype(str).str.zfill(3)
    result = rows.rename(columns={"EVENT_ID": "event_id", "EVENT_TYPE": "event_type"})
    result = result[["event_id", "fips", "date", "event_type"]].drop_duplicates()
    if result.event_id.duplicated().any():
        raise ValueError("Conflicting storm event IDs")
    return result.sort_values("event_id")


def collect(force=False):
    from .data_cleaning import clean_outages, clean_weather

    timeout = int(os.getenv("HUDSON_HTTP_TIMEOUT", "60"))
    with tempfile.TemporaryDirectory(dir=RAW) as directory, client() as session:
        temp = Path(directory)
        if force or not (RAW / "weather.json").exists():
            params = {
                "latitude": ",".join(str(x[2]) for x in REGIONS),
                "longitude": ",".join(str(x[3]) for x in REGIONS),
                "daily": ",".join(FIELDS),
                "timezone": "America/New_York",
                "models": "era5",
                "start_date": "2021-12-31",
                "end_date": "2022-12-31",
            }
            response = session.get(ARCHIVE, params=params, timeout=timeout)
            response.raise_for_status()
            payload = response.json()
            clean_weather(payload)
            (temp / "weather.json").write_text(json.dumps(payload))
        if force or not (RAW / "outages.csv.gz").exists():
            source = temp / "national.csv"
            with (
                session.get(OUTAGES, stream=True, timeout=timeout) as response,
                source.open("wb") as out,
            ):
                response.raise_for_status()
                for block in response.iter_content(1024 * 1024):
                    out.write(block)
            with source.open("rb") as stream:
                if hashlib.file_digest(stream, "md5").hexdigest() != DIGEST:
                    raise ValueError("Archive differs from the pinned 2022 release")
            extract(source, temp / "outages.csv.gz")
            clean_outages(pd.read_csv(temp / "outages.csv.gz", dtype={"fips_code": str}))
        if force or not (RAW / "storm_events.csv").exists():
            response = session.get(STORMS, timeout=timeout)
            response.raise_for_status()
            storm_extract(io.BytesIO(response.content)).to_csv(temp / "storm_events.csv", index=False)
        for name in ["weather.json", "outages.csv.gz", "storm_events.csv"]:
            if (temp / name).exists():
                (temp / name).replace(RAW / name)
                logging.getLogger(__name__).info('{"source":"%s","status":"refreshed"}', name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    logging.basicConfig(level=logging.INFO)
    collect(parser.parse_args().force)
