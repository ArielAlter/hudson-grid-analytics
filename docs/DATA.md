# Data register

| Input | Coverage used | Rights and transformation |
|---|---|---|
| Brelsford et al., ORNL EAGLE-I recorded electricity outages | US annual 2022 release, eight NY county FIPS retained. Source is UTC. Complete local calendar days Jan 1–Dec 30 are eligible. | CC BY 4.0. Filtered observations, deduplicated, localized and aggregated here. The national file is 1,187,596,176 bytes, Figshare file 42547897, published MD5 `0cd04f23ac90ec4ec20ce3a63dcfa25a`. |
| NOAA NCEI Storm Events details | 2022 release revised June 25, 2026. 177 county-coded records in eight counties. | US federal public data. Retained event ID, type, FIPS and local start date. Forecast-zone events are excluded. Events continuing into later days are counted only on their start date. Historical context only. [NOAA archive](https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/) |
| ERA5 via Open-Meteo Historical Weather API | Dec 31, 2021–Dec 31, 2022. One representative coordinate per county. API returns local-day gridded estimates. | Open-Meteo CC BY 4.0, free endpoint for noncommercial use. Contains modified Copernicus Climate Change Service information. County-day summaries retain original units. |
| US county outlines distributed by Plotly | Eight NY features extracted from the static national FIPS GeoJSON. Boundary vintage is unspecified in the mirror. | Generalized US Census county geometry. Federal geographic data are public domain. Plotly mirror supplies no separate file-level license. Intended for regional display. |
| Central Hudson Electric Operating Procedures Manual | 2025 service-area description. Lists electric service in parts of eight counties. | Copyright Central Hudson. Used to verify the study geography. No facility, asset or service boundary records copied. |
| Study reference coordinates | Static analysis choices in src/config.py. Each location is a representative sampling point. | Project-authored configuration under MIT. The API response preserves the grid coordinates actually served. |

Original sources and reuse terms are available from [Figshare](https://doi.org/10.6084/m9.figshare.24237376), [the EAGLE-I methods paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC10915145/), [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api), [Open-Meteo terms](https://open-meteo.com/en/terms), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), [the geometry mirror](https://github.com/plotly/datasets/blob/master/geojson-counties-fips.json) and [Central Hudson, page 4](https://www.cenhud.com/globalassets/pdf/esco-portal/electric-opm-2025.pdf#page=4).

## What a row means

EAGLE-I generally publishes nonzero customer counts collected roughly every 15 minutes. The raw eight-county extract also contains 713 explicit zero readings, which are retained wherever they fall in the analysis window. A county-day without a row can represent zero outages or a collection gap. Of 2,912 eligible county-days, 2,814 have at least one observation. Lower snapshot counts increase the chance of missing a peak. We use the maximum actually recorded and keep the observation count. Missing days receive no label. All 728 holdout county-days receive an estimate, including 20 without labels.

A threshold day reaches at least 100 customers out in one observation. Outages can span midnight. Counting threshold days therefore measures exposure and cannot reconstruct incident counts. The sample lacks outage cause, customer identifiers, restoration times and service-territory splits. Peak counts are concurrent customers across reporting utilities. Summing them cannot measure distinct affected customers. The system leaves mean duration blank. It includes no simulated outage records.

ERA5 wind speed and gust are daily maxima in km/h, temperature is a daily mean in °C, snowfall is cm, and precipitation is total liquid-equivalent mm including snow. The internal column `rain_mm` retains that total-precipitation meaning. Reanalysis can arrive after its valid time. A one-day feature lag enforces event chronology but cannot prove publication-time availability. The dashboard contains historical estimates and user-driven scenarios only.

## Refresh and recovery

Run `python -m src.data_collection` to reuse validated local files or fetch missing inputs. Add `--force` to re-download source extracts (about 1.19 GB for the national CSV). The collector checks response codes, retries transient server errors, uses bounded timeouts and stages downloads before replacing cached files. The national archive checksum pins upstream content. The collector fails visibly when the schema, coordinates, units or checksum change.

Run `python -m src.build` then `python -m src.validate`. The build creates a fresh SQLite database and swaps it into place after validation. It exports matching fact tables and a standalone trained pipeline. If export is interrupted, rerun the build and validator before distributing the repository. The app reads its model and metrics together from the committed database in read-only mode.

